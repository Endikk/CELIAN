#!/usr/bin/env bash
# control: S41
# carries: FR-001, FR-004, FR-006, FR-019; ADR-013; ADR-014; spec 001, T154 (guided tour)
#
# task access (local/scripts/access.sh) prints the addresses of the started
# environment and, in the standard profile, the local credentials of Mailpit
# (mail-ui-auth) and of the Keycloak console (idp-admin), read from the
# Secrets of the cluster. This control plays it without a cluster, on a
# stand-in kubectl that answers from the environment, and proves:
# - standard: the addresses (front, API, readiness of the API, Mailpit, console
#   of Keycloak, account page of the realm app) and the two credentials are
#   printed, on the standard output, from the port that the task gives;
# - lite: the front, the API and its readiness are printed, and nothing of
#   Mailpit or Keycloak, no credential;
# - no cluster, or no kubeconfig: a sentence on the standard error that says to
#   run task up, a non-zero exit, nothing on the standard output, and no call
#   of kubectl when the kubeconfig of the project is missing;
# - a Secret that is missing: the same, and not one credential printed (the
#   output is built whole before it is written);
# - every call of kubectl names the kubeconfig and the context of the project;
# - no file holds a credential: nothing is created under HOME nor in the
#   folder where the task runs, and the script has no trace, no tee and no
#   redirection to a file;
# - the wiring: the public task is silent and delegates to the local layer,
#   which runs the script with the host port of the gateway; the README lists
#   the command.
# The stand-in, the variables of a case and the expected lines are written
# here, apart from the script, so that a change of name or of wording breaks
# the control instead of moving along with the script.
set -uo pipefail

root="$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../../.." && pwd)"
CDPATH='' cd -- "$root" || exit 2

script="local/scripts/access.sh"
taskfile="Taskfile.yml"
local_tasks="local/tasks/local.yml"
readme="README.md"
problems=0

report() {
  problems=$((problems + 1))
  printf '%s\n' "$1"
}

if [ ! -f "$script" ]; then
  echo "$script is missing: task access prints the addresses and the local credentials of the started environment (spec 001, T154)." >&2
  exit 1
fi

work="$(mktemp -d)" || exit 2
trap 'rm -rf "${work:?}"' EXIT
mkdir -p "$work/bin" "$work/home/.kube" "$work/cwd"

# The stand-in kubectl. It refuses any call that does not name the kubeconfig
# and the context of the project (exit 98), answers "get namespace" as a live
# or a dead cluster, "get deployment mailpit" and "get statefulset keycloak"
# as the profile, and "get secret" from the variables FAKE_*; every call is
# logged. Anything else is a call that task access must not make.
cat >"$work/bin/kubectl" <<'EOF'
#!/usr/bin/env bash
printf 'kubectl %s\n' "$*" >>"$FAKE_LOG"
kubeconfig=""
context=""
namespace=""
args=()
while [ "$#" -gt 0 ]; do
  case "$1" in
    --kubeconfig) kubeconfig="$2"; shift 2 ;;
    --context) context="$2"; shift 2 ;;
    --namespace) namespace="$2"; shift 2 ;;
    --request-timeout=*) shift ;;
    *) args+=("$1"); shift ;;
  esac
done
if [ "$kubeconfig" != "$HOME/.kube/kind-saas-b2b" ] || [ "$context" != "kind-saas-b2b" ]; then
  echo "fake kubectl: the call does not name the kubeconfig and the context of the project" >&2
  exit 98
fi
case "${args[0]:-} ${args[1]:-} ${args[2]:-}" in
  "get namespace saas-b2b")
    [ "$FAKE_CLUSTER" = up ] || { echo "Unable to connect to the server: dial tcp 127.0.0.1:1: connect: connection refused" >&2; exit 1; }
    echo "namespace/saas-b2b"
    ;;
  "get deployment mailpit")
    [ "$namespace" = saas-b2b ] || exit 97
    [ "$FAKE_PROFILE" = standard ] && echo "deployment.apps/mailpit"
    exit 0
    ;;
  "get statefulset keycloak")
    [ "$namespace" = saas-b2b ] || exit 97
    [ "$FAKE_PROFILE" = standard ] && echo "statefulset.apps/keycloak"
    exit 0
    ;;
  "get secret "*)
    [ "$namespace" = saas-b2b ] || exit 97
    name="${args[2]}"
    template=""
    for arg in "${args[@]}"; do
      case "$arg" in go-template=*) template="$arg" ;; esac
    done
    key="${template#*index .data \"}"
    key="${key%%\"*}"
    if [ "$FAKE_MISSING" = "$name" ]; then
      echo "Error from server (NotFound): secrets \"$name\" not found" >&2
      exit 1
    fi
    case "$name/$key" in
      mail-ui-auth/mp-ui-auth) printf '%s' "$FAKE_MAIL" ;;
      idp-admin/username) printf '%s' "$FAKE_IDP_USER" ;;
      idp-admin/password) printf '%s' "$FAKE_IDP_PASSWORD" ;;
      *) echo "fake kubectl: unexpected secret $name/$key" >&2; exit 99 ;;
    esac
    ;;
  *)
    echo "fake kubectl: unexpected call: kubectl $*" >&2
    exit 99
    ;;
esac
EOF
chmod +x "$work/bin/kubectl"

mail_user="mailpit"
# Stand-in values of this run, made from the process number and a random
# number: the file holds no credential, and a value that leaked to a file or to
# the wrong stream could not match by chance.
mail_word="stand-in-mail-$$-$RANDOM"
idp_user="stand-in-admin"
idp_word="stand-in-idp-$$-$RANDOM"

out="$work/out"
err="$work/err"
log="$work/log"
status=0

# run_access CLUSTER PROFILE MISSING PORT_ARG...: runs the script in an empty
# folder, with an empty environment, a temporary HOME and the stand-in kubectl
# alone before the system tools. Sets status; the output is in $out and $err.
run_access() {
  local cluster="$1" profile="$2" missing="$3"
  shift 3
  : >"$log"
  status=0
  (
    CDPATH='' cd -- "$work/cwd" || exit 2
    env -i HOME="$work/home" PATH="$work/bin:/usr/bin:/bin" \
      FAKE_LOG="$log" FAKE_CLUSTER="$cluster" FAKE_PROFILE="$profile" FAKE_MISSING="$missing" \
      FAKE_MAIL="$mail_user:$mail_word" FAKE_IDP_USER="$idp_user" FAKE_IDP_PASSWORD="$idp_word" \
      bash "$root/$script" "$@"
  ) >"$out" 2>"$err" || status=$?
}

has_line() {
  grep -q -F -x -- "$1" "$out"
}

expect_line() {
  has_line "$2" || report "$1: the output lacks the line \"$2\""
}

expect_absent() {
  if grep -q -F -- "$2" "$out" "$err"; then
    report "$1: the output holds \"$2\", which it must not"
  fi
}

expect_failure() {
  local case_name="$1" fragment="$2"
  [ "$status" -ne 0 ] || report "$case_name: exit status 0, a failure expected"
  [ ! -s "$out" ] || report "$case_name: something on the standard output: $(cat -- "$out")"
  if ! grep -q -F -- "$fragment" "$err"; then
    report "$case_name: the standard error lacks \"$fragment\": $(cat -- "$err")"
  fi
  [ "$(wc -l <"$err" | tr -d ' ')" = 1 ] || report "$case_name: the error is not one sentence on one line: $(cat -- "$err")"
  expect_absent "$case_name" "$mail_word"
  expect_absent "$case_name" "$idp_word"
}

printf 'stub\n' >"$work/home/.kube/kind-saas-b2b"

# --- standard ----------------------------------------------------------------

run_access up standard none 18080
[ "$status" -eq 0 ] || report "standard: exit status $status: $(cat -- "$err")"
expect_line standard "Front: http://localhost:18080/"
expect_line standard "API: http://localhost:18080/api/"
expect_line standard "API readiness: http://localhost:18080/api/readyz"
expect_line standard "Mailpit: http://localhost:18080/mail/"
expect_line standard "  user: $mail_user"
expect_line standard "  password: $mail_word"
expect_line standard "Keycloak console: http://localhost:18080/admin/"
expect_line standard "  user: $idp_user"
expect_line standard "  password: $idp_word"
expect_line standard "Account page of the realm app: http://localhost:18080/realms/app/account"
[ ! -s "$err" ] || report "standard: something on the standard error: $(cat -- "$err")"
if grep -q -v -E '^kubectl --kubeconfig '"$work"'/home/\.kube/kind-saas-b2b --context kind-saas-b2b ' "$log"; then
  report "standard: a call of kubectl does not start with the kubeconfig and the context of the project: $(cat -- "$log")"
fi
files="$(find "$work/home" "$work/cwd" -type f | LC_ALL=C sort)"
if [ "$files" != "$work/home/.kube/kind-saas-b2b" ]; then
  report "standard: files were created, only the kubeconfig stub may exist: $files"
fi
if grep -r -q -F -e "$mail_word" -e "$idp_word" "$work/home" "$work/cwd"; then
  report "standard: a credential reached a file"
fi

run_access up standard none 19090
expect_line "standard on another port" "Front: http://localhost:19090/"
expect_line "standard on another port" "Account page of the realm app: http://localhost:19090/realms/app/account"
expect_absent "standard on another port" "18080"

# --- lite ----------------------------------------------------------------------

run_access up lite none 18080
[ "$status" -eq 0 ] || report "lite: exit status $status: $(cat -- "$err")"
expect_line lite "Front: http://localhost:18080/"
expect_line lite "API: http://localhost:18080/api/"
expect_line lite "API readiness: http://localhost:18080/api/readyz"
for word in Mailpit mailpit Keycloak keycloak password user: /mail/ /admin/ /realms/; do
  expect_absent lite "$word"
done
if grep -q -F -e "mail-ui-auth" -e "idp-admin" "$log"; then
  report "lite: it read a Secret of a component that the profile does not run: $(cat -- "$log")"
fi

# --- no cluster ----------------------------------------------------------------

run_access down standard none 18080
expect_failure "cluster that does not answer" "task up"

rm -f "$work/home/.kube/kind-saas-b2b"
run_access up standard none 18080
expect_failure "no kubeconfig" "task up"
if [ -s "$log" ]; then
  report "no kubeconfig: kubectl was called: $(cat -- "$log")"
fi
printf 'stub\n' >"$work/home/.kube/kind-saas-b2b"

# --- a Secret that is missing -----------------------------------------------------

run_access up standard idp-admin 18080
expect_failure "missing idp-admin" "idp-admin"
run_access up standard mail-ui-auth 18080
expect_failure "missing mail-ui-auth" "mail-ui-auth"

# --- the argument -------------------------------------------------------------------

run_access up standard none
expect_failure "no port" "usage"
run_access up standard none "not-a-port"
expect_failure "port that is not a number" "usage"
if [ -s "$log" ]; then
  report "bad port: kubectl was called: $(cat -- "$log")"
fi

# --- the text of the script ---------------------------------------------------------

lines="$(awk '/^[[:space:]]*#/ { next } { print }' "$script")"
case "$lines" in
  *"set -euo pipefail"*) ;;
  *) report "$script does not set -euo pipefail" ;;
esac
case "$lines" in
  *"lib/local-env.sh"*) ;;
  *) report "$script does not source lib/local-env.sh: the kubeconfig and the context of the project come from there (S19)" ;;
esac
if printf '%s\n' "$lines" | grep -q -E 'set -[a-z]*x|set -o xtrace|bash -x|(^|[ ;|&(])tee( |$)|<<'; then
  report "$script has a trace, a tee or a heredoc: a credential could reach a log or a file"
fi
stripped="$(printf '%s\n' "$lines" | sed -e 's#>/dev/null##g' -e 's#2>&1##g' -e 's#>&[0-9]##g')"
case "$stripped" in
  *">"*) report "$script has a redirection to something other than /dev/null or a descriptor: a credential could reach a file" ;;
esac
if printf '%s\n' "$lines" | grep -q -E 'kubectl |--password'; then
  report "$script calls kubectl directly or passes a password: it goes through kube of lib/local-env.sh"
fi

# --- the wiring -------------------------------------------------------------------------

block_of() {
  awk -v name="$2" '
    $0 == "  " name ":" { found = 1; next }
    found && /^  [A-Za-z0-9_:.-]+:[[:space:]]*$/ { exit }
    found && /^[^[:space:]]/ { exit }
    found { print }
  ' "$1"
}

public="$(block_of "$taskfile" access)"
case "$public" in
  *"desc:"*) ;;
  *) report "$taskfile has no task access with a desc" ;;
esac
case "$public" in
  *"silent: true"*) ;;
  *) report "the task access of $taskfile is not silent: Task would print its commands" ;;
esac
case "$public" in
  *"task: local:access"*) ;;
  *) report "the task access of $taskfile does not delegate to local:access" ;;
esac
helper="$(block_of "$local_tasks" access)"
case "$helper" in
  *"silent: true"*) ;;
  *) report "the task access of $local_tasks is not silent" ;;
esac
case "$helper" in
  *"bash local/scripts/access.sh '{{.GATEWAY_HTTP_PORT}}'"*) ;;
  *) report "the task access of $local_tasks does not run $script with the host port of the gateway" ;;
esac
# shellcheck disable=SC2016 # the backticks are part of the Markdown to find
if ! grep -q -F '| `task access` |' "$readme"; then
  report "$readme does not list task access in its table of commands"
fi

if [ "$problems" -ne 0 ]; then
  exit 1
fi
echo "task access prints the addresses and the local credentials from the Secrets, fails in one sentence without a cluster, and writes no file."
