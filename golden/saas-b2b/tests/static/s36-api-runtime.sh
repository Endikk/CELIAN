#!/usr/bin/env bash
# control: S36
# carries: FR-008; ADR-018, conditions 1 and 3
#
# The API runs on the chiseled image of ADR-018, which has no shell, no ICU and
# no tzdata. The control reads src/Api/Dockerfile and the sources of the API:
# - the `runtime` stage starts from mcr.microsoft.com/dotnet/aspnet, in the
#   noble-chiseled variant alone (not -extra, not -composite, not a bare
#   tag), by tag and digest;
# - that stage has no RUN, no SHELL and no HEALTHCHECK, and its ENTRYPOINT and
#   CMD are in exec form: there is no shell to run a command line;
# - src/Directory.Build.props sets InvariantGlobalization to true, and no
#   project, props, targets or runtimeconfig file under src/ sets it to anything
#   else;
# - no C# file under src/ names TimeZoneInfo.
# Moving to -extra, or giving the API a culture or a time zone, takes an ADR.
#
# Usage: s36-api-runtime.sh [root]. Without an argument the root is the golden
# repo, and the failing cases built below run first, each in a temporary copy
# that breaks one rule and must be refused with its message. With a root,
# only that root is checked.
set -euo pipefail

here="$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
self="${BASH_SOURCE[0]}"

if [ "$#" -gt 1 ]; then
  echo "usage: s36-api-runtime.sh [root]" >&2
  exit 2
fi

# check_root ROOT: one line per problem on stdout, status 1 when there is one.
check_root() {
  local root="$1" dockerfile props stage first line word file
  local problems=0
  dockerfile="$root/src/Api/Dockerfile"
  props="$root/src/Directory.Build.props"

  report() {
    problems=$((problems + 1))
    printf '%s\n' "$1"
  }

  if [ ! -f "$dockerfile" ] || [ ! -f "$props" ]; then
    echo "$dockerfile or $props is missing: S36 reads the runtime stage and the globalization setting of the API." >&2
    return 2
  fi

  # The runtime stage, continuation lines joined, comments left out.
  stage="$(awk '
    /^[[:space:]]*#/ { next }
    {
      line = $0
      while (line ~ /\\[[:space:]]*$/ && (getline nxt) > 0) {
        sub(/\\[[:space:]]*$/, "", line)
        line = line " " nxt
      }
    }
    toupper(substr(line, 1, 5)) == "FROM " {
      name = ""
      n = split(line, w, /[[:space:]]+/)
      if (n >= 3 && toupper(w[n - 1]) == "AS") { name = tolower(w[n]) }
      in_runtime = (name == "runtime")
      if (in_runtime) { print line }
      next
    }
    in_runtime && line ~ /[^[:space:]]/ { print line }
  ' "$dockerfile")"

  if [ -z "$stage" ]; then
    report "src/Api/Dockerfile: no stage named runtime"
  else
    first="$(printf '%s\n' "$stage" | head -n 1)"
    local from_pattern='^FROM mcr\.microsoft\.com/dotnet/aspnet:[0-9]+\.[0-9]+\.[0-9]+-noble-chiseled@sha256:[0-9a-f]{64} AS runtime$'
    local exec_pattern='^[A-Za-z]+[[:space:]]+\['
    if ! [[ "$first" =~ $from_pattern ]]; then
      report "src/Api/Dockerfile: the runtime stage must start from mcr.microsoft.com/dotnet/aspnet:<version>-noble-chiseled@sha256:<digest> (ADR-018), found: $first"
    fi
    while IFS= read -r line; do
      word="$(printf '%s' "$line" | awk '{ print toupper($1) }')"
      case "$word" in
        FROM) ;;
        RUN | SHELL | HEALTHCHECK)
          report "src/Api/Dockerfile: the chiseled runtime stage has no shell, so $word cannot run: $line"
          ;;
        ENTRYPOINT | CMD)
          if ! [[ "$line" =~ $exec_pattern ]]; then
            report "src/Api/Dockerfile: $word of the runtime stage must be in exec form, a JSON array, since the image has no shell: $line"
          fi
          ;;
        *) ;;
      esac
    done <<<"$stage"
  fi

  if ! grep -q '<InvariantGlobalization>true</InvariantGlobalization>' "$props"; then
    report "src/Directory.Build.props: InvariantGlobalization must be set to true, the chiseled image has no ICU (ADR-018, condition 1)"
  fi
  while IFS= read -r file; do
    if grep -i 'InvariantGlobalization>' "$file" | grep -v -i '>true<' >/dev/null; then
      report "${file#"$root"/}: InvariantGlobalization is set to something other than true, the chiseled image has no ICU (ADR-018, condition 1)"
    fi
    if grep -i '"System.Globalization.Invariant"' "$file" | grep -v -i 'true' >/dev/null; then
      report "${file#"$root"/}: System.Globalization.Invariant is set to something other than true, the chiseled image has no ICU (ADR-018, condition 1)"
    fi
  done < <(find "$root/src" \( -name bin -o -name obj \) -prune -o -type f \
    \( -name '*.csproj' -o -name '*.props' -o -name '*.targets' -o -name 'runtimeconfig.template.json' \) -print | LC_ALL=C sort)

  while IFS= read -r file; do
    report "${file#"$root"/}: TimeZoneInfo is used, the chiseled image has no tzdata (ADR-018, condition 1)"
  done < <(find "$root/src" \( -name bin -o -name obj \) -prune -o -type f -name '*.cs' -print \
    | LC_ALL=C sort | while IFS= read -r cs; do grep -l 'TimeZoneInfo' "$cs" || true; done)

  [ "$problems" -eq 0 ]
}

# The failing cases: a valid copy, then one rule broken.

zero_digest() { printf '%064d' 0 | tr 0 a; }

# valid_root DIR: the smallest tree that S36 accepts.
valid_root() {
  local dir="$1" digest
  digest="$(zero_digest)"
  mkdir -p "$dir/src/Api"
  printf '%s\n' \
    "FROM mcr.microsoft.com/dotnet/sdk:10.0.404@sha256:$digest AS sdk" \
    "FROM sdk AS publish" \
    "RUN dotnet publish Api/Api.csproj --output /app" \
    "FROM mcr.microsoft.com/dotnet/aspnet:10.0.15-noble-chiseled@sha256:$digest AS runtime" \
    "WORKDIR /app" \
    "COPY --from=publish /app ." \
    "USER \$APP_UID" \
    'ENTRYPOINT ["dotnet", "Api.dll"]' \
    >"$dir/src/Api/Dockerfile"
  printf '%s\n' \
    "<Project>" \
    "  <PropertyGroup>" \
    "    <InvariantGlobalization>true</InvariantGlobalization>" \
    "  </PropertyGroup>" \
    "</Project>" \
    >"$dir/src/Directory.Build.props"
  printf '%s\n' "namespace Api;" "public sealed class Clock { public DateTimeOffset Now => DateTimeOffset.UtcNow; }" \
    >"$dir/src/Api/Clock.cs"
}

# run_case NAME EXPECTED FILE OLD NEW: breaks one rule by replacing OLD with
# NEW in FILE of a valid copy ("append:TEXT" in OLD adds a line instead), and
# checks the refusal.
run_case() {
  local name="$1" expect="$2" file="$3" old="$4" new="$5" dir out
  dir="$(mktemp -d)"
  valid_root "$dir"
  if [ "$old" = append ]; then
    printf '%s\n' "$new" >>"$dir/$file"
  else
    sed -i.bak -e "s|$old|$new|" "$dir/$file"
    rm -f "$dir/$file.bak"
  fi
  if out="$(bash "$self" "$dir" 2>&1)"; then
    printf '%s: accepted, yet it is a failing case: %s\n' "$name" "$expect"
    rm -rf "${dir:?}"
    return 1
  fi
  rm -rf "${dir:?}"
  if ! printf '%s\n' "$out" | grep -F -q -e "$expect"; then
    printf '%s: refused, but no message holds: %s\n' "$name" "$expect"
    return 1
  fi
}

run_cases() {
  local failed=0 dir
  dir="$(mktemp -d)"
  valid_root "$dir"
  if ! bash "$self" "$dir" >/dev/null 2>&1; then
    echo "the valid tree of the cases is refused: the cases prove nothing"
    failed=1
  fi
  rm -rf "${dir:?}"
  run_case "bare-tag" "must start from mcr.microsoft.com/dotnet/aspnet:<version>-noble-chiseled" \
    src/Api/Dockerfile "10.0.15-noble-chiseled@" "10.0.15@" || failed=1
  run_case "extra-variant" "must start from mcr.microsoft.com/dotnet/aspnet:<version>-noble-chiseled" \
    src/Api/Dockerfile "noble-chiseled@" "noble-chiseled-extra@" || failed=1
  run_case "composite-variant" "must start from mcr.microsoft.com/dotnet/aspnet:<version>-noble-chiseled" \
    src/Api/Dockerfile "noble-chiseled@" "noble-chiseled-composite@" || failed=1
  run_case "tag-without-digest" "must start from mcr.microsoft.com/dotnet/aspnet:<version>-noble-chiseled" \
    src/Api/Dockerfile "@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa AS runtime" " AS runtime" || failed=1
  run_case "run-in-runtime" "the chiseled runtime stage has no shell, so RUN cannot run" \
    src/Api/Dockerfile "WORKDIR /app" "RUN chmod 555 /app" || failed=1
  run_case "shell-form-entrypoint" "ENTRYPOINT of the runtime stage must be in exec form" \
    src/Api/Dockerfile 'ENTRYPOINT \["dotnet", "Api.dll"\]' "ENTRYPOINT dotnet Api.dll" || failed=1
  run_case "shell-form-cmd" "CMD of the runtime stage must be in exec form" \
    src/Api/Dockerfile append "CMD dotnet Api.dll" || failed=1
  run_case "healthcheck-in-runtime" "HEALTHCHECK cannot run" \
    src/Api/Dockerfile append "HEALTHCHECK CMD [\"dotnet\", \"Api.dll\", \"--check\"]" || failed=1
  run_case "invariant-false" "InvariantGlobalization must be set to true" \
    src/Directory.Build.props ">true<" ">false<" || failed=1
  run_case "invariant-missing" "InvariantGlobalization must be set to true" \
    src/Directory.Build.props "<InvariantGlobalization>true</InvariantGlobalization>" "" || failed=1
  run_case "invariant-false-in-a-project" "InvariantGlobalization is set to something other than true" \
    src/Api/Api.csproj append "<Project><PropertyGroup><InvariantGlobalization>false</InvariantGlobalization></PropertyGroup></Project>" || failed=1
  run_case "invariant-false-in-runtimeconfig" "System.Globalization.Invariant is set to something other than true" \
    src/Api/runtimeconfig.template.json append '{"configProperties": {"System.Globalization.Invariant": false}}' || failed=1
  run_case "time-zone-in-src" "TimeZoneInfo is used" \
    src/Api/Clock.cs append "public sealed class Zone { public TimeZoneInfo Local => TimeZoneInfo.Local; }" || failed=1
  return "$failed"
}

if [ "$#" -eq 1 ]; then
  root="$(CDPATH='' cd -- "$1" && pwd)"
  check_root "$root"
  exit $?
fi

root="$(CDPATH='' cd -- "$here/../.." && pwd)"
cases_out="$(run_cases)" || {
  printf '%s\n' "$cases_out"
  exit 1
}
if out="$(check_root "$root")"; then
  exit 0
fi
printf '%s\n' "$out"
exit 1
