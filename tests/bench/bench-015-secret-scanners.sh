#!/usr/bin/env bash
# BENCH-015: secret scanners for the generated project and for CELIAN.
# Tools, each pinned by version and by SHA-256 of its official release asset:
#   gitleaks      8.30.1        (in maintenance, README of 2026-05-21)
#   betterleaks1  1.10.1        (latest stable release of Betterleaks)
#   betterleaks2  2.0.0-rc.16   (release candidate, in sensitivity only)
#   trufflehog    3.100.1
#   kingfisher    2.20.0
# What it does, in order:
#   1. downloads each release asset with `gh release download` into its own
#      directory, checks the SHA-256, extracts it. Kingfisher is also checked
#      with `gh attestation verify` (SLSA provenance, tag of the release).
#      Nothing is installed outside WORK_DIR;
#   2. builds a corpus of fake secrets in a throw-away git repository (M1,
#      detection): one secret or one negative per file, three commits, one
#      secret that exists in the history only;
#   3. scans that repository's history with every tool, offline (no
#      verification, no validation), and scores true positives, false
#      negatives and false positives per file (detect.tsv);
#   4. scans a copy of the CELIAN repository (all refs), RUNS timed runs per
#      tool after one warm-up round, interleaved: elapsed seconds and peak
#      resident memory (M2, M3), findings left on the real history (M4);
#   5. runs the pre-commit command of each tool on one staged file with a
#      fake secret and on one clean staged file: exit code and latency (M5);
#   6. optional: if `trivy` is on the PATH, checks whether it finds a secret
#      present only in the history (M6);
#   7. textconv guard (GHSA-93cv-92xc-php5, ADR-017 condition 2): every tool
#      scans a repository whose git config declares a textconv driver, in
#      history mode and in staged mode. The driver writes a marker file. A tool
#      that makes it run fails the step (exit 5). A control run of plain git
#      proves that the driver does run when a diff is asked for (exit 6 if not).
# Every fake value is built here from fragments, at run time, so that no file
# of the repository contains a complete token (the gitleaks scan of CELIAN
# would flag it). The synthetic values follow the documented format of their
# provider and were never issued by it. Two values are the ones the providers
# publish themselves: the AWS example key pair (IAM user guide) and the
# Azurite development account key (Azurite README). No real secret is used.
# Offline by construction: TruffleHog runs with --no-verification, Kingfisher
# with --no-validate, Betterleaks without --validate. Their defaults are not
# the same (see the report).
#
# Usage: tests/bench/bench-015-secret-scanners.sh [WORK_DIR]
#   WORK_DIR, if given, must be missing or empty (default: a new mktemp -d).
#   Environment:
#     RUNS=5      timed runs per tool (one warm-up round comes first)
#     REPO=PATH   repository to copy for M2 to M4 (default: this repository)
#     TOOLS="gitleaks betterleaks1 betterleaks2 trufflehog kingfisher"
#     STEPS="detect time staged trivy textconv"   (the ones to run)
#   Results (TSV) in WORK_DIR/out: versions.tsv, verify.tsv, detect.tsv,
#   detect-summary.tsv, runs.tsv, summary.tsv, celian-findings-<tool>.tsv,
#   staged.tsv, trivy.tsv, textconv.tsv; reports and logs in WORK_DIR/out/raw.
# Needs: bash >= 3.2, gh (logged in), git, jq, awk, shasum or sha256sum,
#   openssl, base64, tar. gdate for the clock on macOS (GNU `date +%s%N` on
#   Linux). `/usr/bin/time` for peak memory (-l on macOS, -v on Linux).
#
# Safety: the script writes only inside WORK_DIR. It runs no container and
# opens no network connection except `gh` (release assets, attestation).
# It never prints a secret: reports are kept in WORK_DIR/out/raw, summaries
# carry rule names and file paths only.

set -euo pipefail

RUNS="${RUNS:-5}"
TOOLS="${TOOLS:-gitleaks betterleaks1 betterleaks2 trufflehog kingfisher}"
STEPS="${STEPS:-detect time staged trivy textconv}"
REPO="${REPO:-$(git rev-parse --show-toplevel)}"
LEAK_RC=77

case "$(uname -s)-$(uname -m)" in
  Darwin-arm64) PLATFORM=darwin_arm64 ;;
  Linux-x86_64) PLATFORM=linux_amd64 ;;
  *) echo "unsupported platform $(uname -s)-$(uname -m)" >&2; exit 2 ;;
esac

if [ "$#" -ge 1 ]; then
  WORK="$1"
  mkdir -p "$WORK"
  if [ -n "$(ls -A "$WORK")" ]; then
    echo "WORK_DIR must be empty: $WORK" >&2
    exit 2
  fi
else
  WORK="$(mktemp -d)"
fi
WORK="$(cd "$WORK" && pwd)"
BIN="$WORK/bin"
OUT="$WORK/out"
RAW="$OUT/raw"
mkdir -p "$WORK/dl" "$BIN" "$RAW"

# ---------------------------------------------------------------- pinned data

# tool_field TOOL FIELD, FIELD in: repo tag asset sha
tool_field() {
  local tool="$1" field="$2" key
  key="$tool:$field:$PLATFORM"
  case "$key" in
    gitleaks:repo:*) echo gitleaks/gitleaks ;;
    gitleaks:tag:*) echo v8.30.1 ;;
    gitleaks:asset:darwin_arm64) echo gitleaks_8.30.1_darwin_arm64.tar.gz ;;
    gitleaks:asset:linux_amd64) echo gitleaks_8.30.1_linux_x64.tar.gz ;;
    gitleaks:sha:darwin_arm64) echo b40ab0ae55c505963e365f271a8d3846efbc170aa17f2607f13df610a9aeb6a5 ;;
    gitleaks:sha:linux_amd64) echo 551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb ;;
    betterleaks1:repo:*) echo betterleaks/betterleaks ;;
    betterleaks1:tag:*) echo v1.10.1 ;;
    betterleaks1:asset:darwin_arm64) echo betterleaks_1.10.1_darwin_arm64.tar.gz ;;
    betterleaks1:asset:linux_amd64) echo betterleaks_1.10.1_linux_x64.tar.gz ;;
    betterleaks1:sha:darwin_arm64) echo ca91eb3b006f15478411f235b5e2712fb15cea74f6701ebadc2364efe0af1403 ;;
    betterleaks1:sha:linux_amd64) echo c174b42d7aa60caf58c0c3e555c0e4bed01fe6b0d99a412bce777b5af4ce913e ;;
    betterleaks2:repo:*) echo betterleaks/betterleaks ;;
    betterleaks2:tag:*) echo v2.0.0-rc.16 ;;
    betterleaks2:asset:darwin_arm64) echo betterleaks_2.0.0-rc.16_darwin_arm64.tar.gz ;;
    betterleaks2:asset:linux_amd64) echo betterleaks_2.0.0-rc.16_linux_x64.tar.gz ;;
    betterleaks2:sha:darwin_arm64) echo e9ae027c3c4e915c43c4d0e27edb6d72e73261ab5c76f01495f1818e2c505bd7 ;;
    betterleaks2:sha:linux_amd64) echo 13ee803f2e3ce33708937ac8e881979a1c4b935c8fec919c681ef380f429d3bd ;;
    trufflehog:repo:*) echo trufflesecurity/trufflehog ;;
    trufflehog:tag:*) echo v3.100.1 ;;
    trufflehog:asset:darwin_arm64) echo trufflehog_3.100.1_darwin_arm64.tar.gz ;;
    trufflehog:asset:linux_amd64) echo trufflehog_3.100.1_linux_amd64.tar.gz ;;
    trufflehog:sha:darwin_arm64) echo baf7600403c029adcaabbc7efd262c5e26b7c654fb88d7334eb56682aaa2f000 ;;
    trufflehog:sha:linux_amd64) echo b2460688116f29ce33f1afe16d14fef3fa3db928e74ba55a6c9fed392c60ad69 ;;
    kingfisher:repo:*) echo mongodb/kingfisher ;;
    kingfisher:tag:*) echo v2.20.0 ;;
    kingfisher:asset:darwin_arm64) echo kingfisher-darwin-arm64.tgz ;;
    kingfisher:asset:linux_amd64) echo kingfisher-linux-x64.tgz ;;
    kingfisher:sha:darwin_arm64) echo eade605f6c4ae091aeb06e186b9d3d802b4c4a222956f661991f2b16d6655ab3 ;;
    kingfisher:sha:linux_amd64) echo 825a5e89cdf6c0d52e85bf029061f76ad6ba7cc6e55406c6eb9f68572ee6b774 ;;
    *) echo "no pinned $2 for $1 on $PLATFORM" >&2; return 1 ;;
  esac
}

tool_binary() {
  case "$1" in
    gitleaks) echo "$BIN/gitleaks/gitleaks" ;;
    betterleaks1) echo "$BIN/betterleaks1/betterleaks" ;;
    betterleaks2) echo "$BIN/betterleaks2/betterleaks" ;;
    trufflehog) echo "$BIN/trufflehog/trufflehog" ;;
    kingfisher) echo "$BIN/kingfisher/kingfisher" ;;
    *) return 1 ;;
  esac
}

# Exit code of a scan that found something.
tool_leak_rc() {
  case "$1" in
    trufflehog) echo 183 ;;
    kingfisher) echo 200 ;;
    *) echo "$LEAK_RC" ;;
  esac
}

sha256_of() {
  if command -v shasum >/dev/null 2>&1; then
    shasum -a 256 "$1" | awk '{print $1}'
  else
    sha256sum "$1" | awk '{print $1}'
  fi
}

now_ns() {
  if command -v gdate >/dev/null 2>&1; then gdate +%s%N; else date +%s%N; fi
}

median() { # numbers on stdin
  sort -n | awk '{a[NR]=$1} END {if (NR==0) {print "n/a"} else if (NR%2) {print a[(NR+1)/2]} else {printf "%.3f\n", (a[NR/2]+a[NR/2+1])/2}}'
}

spread() { # numbers on stdin: max minus min
  sort -n | awk '{a[NR]=$1} END {if (NR==0) {print "n/a"} else {printf "%.3f\n", a[NR]-a[1]}}'
}

# ------------------------------------------------------------------ download

fetch_tool() {
  local tool="$1" repo tag asset sha dir got
  repo="$(tool_field "$tool" repo)"
  tag="$(tool_field "$tool" tag)"
  asset="$(tool_field "$tool" asset)"
  sha="$(tool_field "$tool" sha)"
  dir="$WORK/dl/$tool"
  mkdir -p "$dir" "$BIN/$tool"
  gh release download "$tag" -R "$repo" -D "$dir" -p "$asset"
  got="$(sha256_of "$dir/$asset")"
  if [ "$got" != "$sha" ]; then
    echo "SHA-256 mismatch for $asset: expected $sha, got $got" >&2
    exit 3
  fi
  printf '%s\t%s\tsha256\t%s\tok\n' "$tool" "$asset" "$got" >> "$OUT/verify.tsv"
  if [ "$tool" = kingfisher ]; then
    gh release download "$tag" -R "$repo" -D "$dir" -p multiple.intoto.jsonl
    gh attestation verify "$dir/$asset" --repo "$repo" \
      --signer-workflow "$repo/.github/workflows/release.yml" \
      --source-ref "refs/tags/$tag" --bundle "$dir/multiple.intoto.jsonl" \
      > "$RAW/attestation-kingfisher.log" 2>&1
    printf '%s\t%s\tslsa-attestation\t%s\tok\n' "$tool" "$asset" "$tag" >> "$OUT/verify.tsv"
  fi
  tar -xf "$dir/$asset" -C "$BIN/$tool"
}

record_versions() {
  local tool bin v
  {
    printf 'machine\t%s\n' "$(uname -srm)"
    if [ "$(uname -s)" = Darwin ]; then
      printf 'cpu\t%s\n' "$(sysctl -n machdep.cpu.brand_string)"
      printf 'ncpu\t%s\n' "$(sysctl -n hw.ncpu)"
      printf 'memory_bytes\t%s\n' "$(sysctl -n hw.memsize)"
      printf 'os\t%s\n' "$(sw_vers -productVersion)"
      printf 'power\t%s\n' "$(pmset -g ps | head -1)"
    fi
    printf 'clock\t%s\n' "$(command -v gdate >/dev/null 2>&1 && echo gdate || echo date)"
    printf 'git\t%s\n' "$(git --version)"
  } >> "$OUT/versions.tsv"
  for tool in $TOOLS; do
    bin="$(tool_binary "$tool")"
    case "$tool" in
      gitleaks|betterleaks1|betterleaks2) v="$("$bin" version 2>&1 | head -1)" ;;
      *) v="$("$bin" --version 2>&1 | head -1)" ;;
    esac
    printf '%s\t%s\t%s bytes\n' "$tool" "$v" "$(wc -c < "$bin" | tr -d ' ')" >> "$OUT/versions.tsv"
  done
}

# -------------------------------------------------------------------- corpus

# check_len NAME VALUE EXPECTED: a typo in a fragment must stop the run.
check_len() {
  if [ "${#2}" -ne "$3" ]; then
    echo "bad length for $1: ${#2}, expected $3" >&2
    exit 4
  fi
}

put() { # put PATH LINE...: writes the lines, one per argument
  local path="$1"
  shift
  mkdir -p "$(dirname "$path")"
  printf '%s\n' "$@" > "$path"
}

manifest() { # manifest KIND PATH DESCRIPTION
  printf '%s\t%s\t%s\n' "$1" "$2" "$3" >> "$WORK/manifest.tsv"
}

b64url() { openssl base64 -A | tr '+/' '-_' | tr -d '='; }

# fake_alnum SEED LEN: LEN characters of [A-Za-z0-9] derived from SEED.
fake_alnum() {
  { printf '%s' "$1-1" | openssl dgst -sha256 -binary | openssl base64 -A
    printf '%s' "$1-2" | openssl dgst -sha256 -binary | openssl base64 -A
  } | tr -dc 'A-Za-z0-9' | cut -c1-"$2"
}

# fake_digits SEED LEN: LEN decimal digits derived from SEED.
fake_digits() {
  { printf '%s' "$1-1" | openssl dgst -sha256 | awk '{print $NF}'
    printf '%s' "$1-2" | openssl dgst -sha256 | awk '{print $NF}'
  } | tr -dc '0-9' | cut -c1-"$2"
}

# fake_b32 SEED LEN: LEN characters of [A-Z2-7] (the AWS key id alphabet).
fake_b32() { fake_alnum "$1" 80 | tr '[:lower:]' '[:upper:]' | tr '0189' 'ABCD' | cut -c1-"$2"; }

# fake_github_pat SEED: ghp_ + 30 derived characters + the 6-character CRC32
# checksum in base62 that GitHub documents for its token format (GitHub
# blog, 2021-04-05). Scanners that check it ignore a token without it.
fake_github_pat() {
  local body le be n out="" alphabet=0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz
  body="$(fake_alnum "$1" 30)"
  le="$(printf '%s' "$body" | gzip -1 -c | tail -c 8 | head -c 4 | xxd -p)"
  be="${le:6:2}${le:4:2}${le:2:2}${le:0:2}"
  n=$((16#$be))
  for _ in 1 2 3 4 5 6; do
    out="${alphabet:$((n % 62)):1}$out"
    n=$((n / 62))
  done
  printf 'ghp''_%s%s' "$body" "$out"
}

build_corpus() {
  local c="$WORK/corpus"
  local aws_ex_id ex_b aws_id aws_secret gh_pat stripe slack_bot slack_hook
  local google sendgrid npm_tok dev_b jwt pg_pw db_pw k8s_pw sha_hex integrity
  : > "$WORK/manifest.tsv"
  mkdir -p "$c"
  git -C "$c" init -q
  git -C "$c" config user.email "bench@example.invalid"
  git -C "$c" config user.name "bench"
  git -C "$c" config commit.gpgsign false

  # Values published by the providers themselves.
  aws_ex_id="AKIA""IOSFODNN7""EXAMPLE"
  ex_b="wJalrXUtnF""EMI/K7MDENG""/bPxRfiCY""EXAMPLEKEY"
  dev_b="Eby8vdM02xNOcq""FlqUwJPLlmEtlC""DXJ1OUzFT50uSRZ6IF""suFq2UVErCz4I6tq/K""1SZFPTOtr/KBHBeksoGMGw=="
  check_len aws_ex_id "$aws_ex_id" 20
  check_len ex_b "$ex_b" 40
  check_len dev_b "$dev_b" 88

  # Synthetic values: derived from a seed by SHA-256, so no literal token
  # exists in this file. Documented format, never issued by a provider.
  aws_id="AKIA$(fake_b32 aws-id 16)"
  aws_secret="$(fake_alnum aws-secret 40)"
  gh_pat="$(fake_github_pat gh-pat)"
  stripe="sk_li""ve_$(fake_alnum stripe 24)"
  slack_bot="xox""b-$(fake_digits slack-a 12)-$(fake_digits slack-b 13)-$(fake_alnum slack-c 24)"
  slack_hook="https://hooks.sl""ack.com/services/T$(fake_b32 hook-t 8)/B$(fake_b32 hook-b 10)/$(fake_alnum hook-c 24)"
  google="AIza""$(fake_alnum google 35)"
  sendgrid="SG"".$(fake_alnum sg-a 22).$(fake_alnum sg-b 43)"
  npm_tok="npm""_$(fake_alnum npm 36)"
  pg_pw="$(fake_alnum pg 24)"
  db_pw="$(fake_alnum db 24)"
  k8s_pw="$(fake_alnum k8s 24)"
  check_len aws_id "$aws_id" 20
  check_len aws_secret "$aws_secret" 40
  check_len gh_pat "$gh_pat" 40
  check_len stripe "$stripe" 32
  check_len google "$google" 39
  check_len npm_tok "$npm_tok" 40
  jwt="$(printf '%s' '{"alg":"HS256","typ":"JWT"}' | b64url).$(printf '%s' '{"sub":"1234567890","name":"Jane Doe","iat":1516239022}' | b64url).$(fake_alnum jwt-sig 43)"

  # Commit 1: the negatives (must stay silent) and a README.
  put "$c/README.md" "# Corpus" "Fake data for a scanner benchmark."
  put "$c/neg/n01-aws-placeholder.env" "AWS_ACCESS_KEY_ID=AKIAXXXXXXXXXXXXXXXX" "AWS_SECRET_ACCESS_KEY=<your-secret-access-key>"
  manifest neg neg/n01-aws-placeholder.env "AWS placeholders"
  put "$c/neg/n02-env-refs.yaml" "env:" "  - name: DB_PASSWORD" "    valueFrom:" "      secretKeyRef:" "        name: cache-auth" "        key: password" "password: \${DB_PASSWORD}"
  manifest neg neg/n02-env-refs.yaml "secretKeyRef and variable reference"
  sha_hex="$(printf '%s' 'celian-fixture' | openssl dgst -sha256 | awk '{print $NF}')"
  put "$c/neg/n03-digests.yaml" "image: docker.io/library/redis:7.2.17-alpine@sha256:$sha_hex" "commit: $(printf '%s' 'celian-commit' | openssl dgst -sha1 | awk '{print $NF}')" "request_id: 3f2b8c1e-7a4d-4e59-9b06-1d2c8a7e5f43"
  manifest neg neg/n03-digests.yaml "image digest, commit id, UUID"
  integrity="$(printf '%s' 'celian-package' | openssl dgst -sha512 -binary | openssl base64 -A)"
  put "$c/neg/n04-lockfile.json" "{" "  \"integrity\": \"sha512-$integrity\"" "}"
  manifest neg neg/n04-lockfile.json "package integrity hash"
  put "$c/neg/n05-checksums.txt" "$sha_hex  celian.tar.gz" "$(printf '%s' 'second' | openssl dgst -sha256 | awk '{print $NF}')  celian.zip"
  manifest neg neg/n05-checksums.txt "sha256sum output"
  put "$c/neg/n06-terraform.tf" "resource \"google_sql_user\" \"app\" {" "  password = var.db_password" "}" "output \"pw\" { value = random_password.db.result }"
  manifest neg neg/n06-terraform.tf "password from a variable"
  put "$c/neg/n07-docs.md" "export GITHUB_TOKEN=ghp""_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx" "export SLACK_TOKEN=xoxb-..." "api_key = YOUR_API_KEY_HERE"
  manifest neg neg/n07-docs.md "documented placeholders"
  put "$c/neg/n08-fixture.go" "const prefix = \"sk_live_\"" "var password = \"changeme\"" "apiKey := \"test\""
  manifest neg neg/n08-fixture.go "test fixtures and a bare prefix"
  put "$c/neg/n09-blob.txt" "$(printf '%s' 'celian: a long sentence that is turned into base64 to look like noise, and nothing else' | openssl base64 -A)"
  manifest neg neg/n09-blob.txt "base64 text blob"
  put "$c/neg/n10-config.yaml" "token_endpoint: https://idp.example.invalid/oauth/token" "client_id: celian-web" "secret_name: db-credentials" "project_number: 407518296314"
  manifest neg neg/n10-config.yaml "configuration names"
  put "$c/neg/n11-hashes.csv" "md5,$(printf '%s' a | openssl dgst -md5 | awk '{print $NF}')" "sha1,$(printf '%s' b | openssl dgst -sha1 | awk '{print $NF}')"
  manifest neg neg/n11-hashes.csv "md5 and sha1 lists"
  put "$c/neg/n12-bearer.md" "Authorization: Bearer eyJ..." "Authorization: Bearer <jwt>"
  manifest neg neg/n12-bearer.md "bearer placeholders"
  git -C "$c" add -A
  git -C "$c" commit -q -m "add negatives"

  # Commit 2: the positives, plus one file that commit 3 removes.
  put "$c/pos/p01-aws-docs-example.env" "AWS_ACCESS_KEY_ID=$aws_ex_id" "AWS_SECRET_ACCESS_KEY=$ex_b"
  manifest info pos/p01-aws-docs-example.env "AWS key pair published by AWS (EXAMPLE)"
  put "$c/pos/p02-aws-pair.env" "AWS_ACCESS_KEY_ID=$aws_id" "AWS_SECRET_ACCESS_KEY=$aws_secret"
  manifest pos pos/p02-aws-pair.env "AWS key pair, documented format"
  put "$c/pos/p03-github-pat.env" "GITHUB_TOKEN=$gh_pat"
  manifest pos pos/p03-github-pat.env "GitHub personal access token"
  put "$c/pos/p04-stripe.env" "STRIPE_SECRET_KEY=$stripe"
  manifest pos pos/p04-stripe.env "Stripe secret key"
  put "$c/pos/p05-slack-bot.env" "SLACK_BOT_TOKEN=$slack_bot"
  manifest pos pos/p05-slack-bot.env "Slack bot token"
  put "$c/pos/p06-slack-webhook.env" "SLACK_WEBHOOK_URL=$slack_hook"
  manifest pos pos/p06-slack-webhook.env "Slack incoming webhook URL"
  put "$c/pos/p07-google-api.env" "GOOGLE_API_KEY=$google"
  manifest pos pos/p07-google-api.env "Google API key"
  put "$c/pos/p08-sendgrid.env" "SENDGRID_API_KEY=$sendgrid"
  manifest pos pos/p08-sendgrid.env "SendGrid API key"
  put "$c/pos/p09-npm.env" "//registry.npmjs.org/:_authToken=$npm_tok"
  manifest pos pos/p09-npm.env "npm access token"
  put "$c/pos/p10-private-key.pem" "-----BEGIN RSA PRIV""ATE KEY-----" \
    "MIIEowIBAAKCAQEAu1SU1LfVLPHCozMxH2Mo4lgOEePzNm0tRgeLezV6ffAt0gun" \
    "VTLw7onLRnrq0/IzW7yWR7QkrmBL7jTKEn5u+qKhbwKfBstIs+bMY2Zkp18gnTxK" \
    "LxoS+tUQ3EUGPGUD8fZ7QoiKrNtJhbhQxPGnZ9VRXnPdfJQc0zWmgvHjXK4pUySe" \
    "rFYtq3nC2wV6bNzMdLgTaPoE8uJ5kRcXs9yhA1iQmG7DfZlHkvBt0oWjSnYe4aXr" \
    "-----END RSA PRIV""ATE KEY-----"
  manifest pos pos/p10-private-key.pem "PEM private key block"
  put "$c/pos/p11-jwt.env" "SESSION_TOKEN=$jwt"
  manifest pos pos/p11-jwt.env "signed JWT"
  put "$c/pos/p12-azurite.env" "AZURE_STORAGE_CONNECTION_STRING=DefaultEndpointsProtocol=http;AccountName=devstoreaccount1;AccountKey=$dev_b;BlobEndpoint=http://127.0.0.1:10000/devstoreaccount1;"
  manifest info pos/p12-azurite.env "Azurite key published by Microsoft"
  put "$c/pos/p13-generic-password.env" "DB_PASSWORD=\"$db_pw\""
  manifest pos pos/p13-generic-password.env "generic password assignment"
  put "$c/pos/p14-postgres-url.env" "DATABASE_URL=postgres://app:$pg_pw@db.internal:5432/app"
  manifest pos pos/p14-postgres-url.env "password inside a connection URL"
  put "$c/pos/p15-base64-token.env" "ENCODED_TOKEN=$(printf '%s' "$gh_pat" | openssl base64 -A)"
  manifest pos pos/p15-base64-token.env "GitHub token, base64 encoded"
  put "$c/pos/p16-k8s-secret.yaml" "apiVersion: v1" "kind: Secret" "metadata:" "  name: app-credentials" "stringData:" "  password: $k8s_pw" "  api_token: $gh_pat"
  manifest pos pos/p16-k8s-secret.yaml "Kubernetes Secret with plain values"
  put "$c/old-config.env" "AWS_ACCESS_KEY_ID=$aws_id" "AWS_SECRET_ACCESS_KEY=$aws_secret"
  manifest hist old-config.env "AWS pair committed, then removed (history only)"
  git -C "$c" add -A
  git -C "$c" commit -q -m "add positives"

  # Commit 3: the secret leaves the working tree but stays in the history.
  git -C "$c" rm -q old-config.env
  git -C "$c" commit -q -m "remove old config"
}

# ------------------------------------------------------------------- scanning

# scan_history TOOL REPO REPORT: findings leave a report; exit code returned.
# shellcheck disable=SC2329  # reached through rc_of and textconv_probe
scan_history() {
  local tool="$1" repo="$2" report="$3" bin
  bin="$(tool_binary "$tool")"
  case "$tool" in
    gitleaks|betterleaks1)
      "$bin" git "$repo" --no-banner --redact --report-format json \
        --report-path "$report" --exit-code "$LEAK_RC" ;;
    betterleaks2)
      "$bin" git "$repo" --no-banner --redact -o "$report" --exit-code "$LEAK_RC" ;;
    trufflehog)
      "$bin" git "file://$repo" --no-verification --no-update \
        --results=verified,unverified,unknown --json --fail > "$report" ;;
    kingfisher)
      "$bin" scan "$repo" --no-validate --no-dedup --redact --format json -o "$report" \
        --no-update-check --quiet ;;
  esac
}

# report_pairs TOOL REPORT REPO: one "rule<TAB>path" line per finding, path relative to REPO.
report_pairs() {
  local tool="$1" report="$2" repo="$3"
  [ -s "$report" ] || return 0
  case "$tool" in
    gitleaks|betterleaks1)
      jq -r --arg r "$repo/" '.[] | [.RuleID, (.File | ltrimstr($r))] | @tsv' "$report" ;;
    betterleaks2)
      jq -r --arg r "$repo/" '.findings[] | [.rule_id, (.location.path | ltrimstr($r))] | @tsv' "$report" ;;
    trufflehog)
      jq -r --arg r "$repo/" '[.DetectorName, (.SourceMetadata.Data.Git.file | ltrimstr($r))] | @tsv' "$report" ;;
    kingfisher)
      jq -r --arg r "$repo/" '.findings[] | [.rule.name, (.finding.path | ltrimstr($r))] | @tsv' "$report" ;;
  esac
}

# rc_of ERRFILE CMD...: run CMD (stdout dropped, stderr to ERRFILE) and print
# its exit code, without tripping set -e. A command that writes a report
# does it to its own file.
rc_of() {
  local errfile="$1" rc=0
  shift
  "$@" > /dev/null 2> "$errfile" || rc=$?
  echo "$rc"
}

detect_step() {
  local tool report rc leak
  : > "$OUT/detect.tsv"
  for tool in $TOOLS; do
    report="$RAW/detect-$tool.json"
    rc="$(rc_of "$RAW/detect-$tool.err" scan_history "$tool" "$WORK/corpus" "$report")"
    leak="$(tool_leak_rc "$tool")"
    if [ "$rc" != "$leak" ] && [ "$rc" != 0 ]; then
      echo "$tool: unexpected exit code $rc on the corpus" >&2
    fi
    report_pairs "$tool" "$report" "$WORK/corpus" | sort -u > "$RAW/detect-$tool.pairs"
    printf '%s\t%s\n' "$tool" "$rc" >> "$RAW/detect-rc.tsv"
  done
  # One row per corpus file, one column per tool: 1 if the tool reported it.
  {
    printf 'kind\tfile'
    for tool in $TOOLS; do printf '\t%s' "$tool"; done
    printf '\tdescription\n'
    while IFS="$(printf '\t')" read -r kind path desc; do
      printf '%s\t%s' "$kind" "$path"
      for tool in $TOOLS; do
        if awk -F'\t' -v p="$path" '$2==p {f=1} END {exit !f}' "$RAW/detect-$tool.pairs"; then
          printf '\t1'
        else
          printf '\t0'
        fi
      done
      printf '\t%s\n' "$desc"
    done < "$WORK/manifest.tsv"
  } > "$OUT/detect.tsv"
  # Per tool: TP and FN on pos, history hit on hist, FP on neg, findings.
  {
    printf 'tool\ttp\tpos_total\tfn\tfp\tneg_total\thistory_only_found\tinfo_flagged\tinfo_total\tfindings_total\tdistinct_rules\n'
    local col=3
    for tool in $TOOLS; do
      awk -F'\t' -v c="$col" -v t="$tool" -v nf="$(wc -l < "$RAW/detect-$tool.pairs" | tr -d ' ')" \
        -v nr="$(cut -f1 "$RAW/detect-$tool.pairs" | sort -u | wc -l | tr -d ' ')" '
        NR>1 && $1=="pos"  {pt++; if ($c==1) tp++}
        NR>1 && $1=="neg"  {nt++; if ($c==1) fp++}
        NR>1 && $1=="hist" {if ($c==1) h=1}
        NR>1 && $1=="info" {it++; if ($c==1) inf++}
        END {printf "%s\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\n", t, tp, pt, pt-tp, fp, nt, h, inf, it, nf, nr}' "$OUT/detect.tsv"
      col=$((col + 1))
    done
  } > "$OUT/detect-summary.tsv"
}

# timed_scan TOOL REPO REPORT TIMEFILE: prints "seconds<TAB>rss_mib<TAB>rc"
timed_scan() {
  local tool="$1" repo="$2" report="$3" tfile="$4" t0 t1 rc=0 rss=n/a secs
  t0="$(now_ns)"
  if [ "$(uname -s)" = Darwin ]; then
    /usr/bin/time -l -o "$tfile" bash -c "$(declare -f scan_history tool_binary); BIN='$BIN' LEAK_RC=$LEAK_RC; scan_history '$tool' '$repo' '$report'" \
      > /dev/null 2>&1 || rc=$?
    rss="$(awk '/maximum resident set size/ {printf "%.1f", $1/1048576}' "$tfile")"
  else
    /usr/bin/time -v -o "$tfile" bash -c "$(declare -f scan_history tool_binary); BIN='$BIN' LEAK_RC=$LEAK_RC; scan_history '$tool' '$repo' '$report'" \
      > /dev/null 2>&1 || rc=$?
    rss="$(awk -F: '/Maximum resident set size/ {printf "%.1f", $2/1024}' "$tfile")"
  fi
  t1="$(now_ns)"
  secs="$(awk -v a="$t0" -v b="$t1" 'BEGIN {printf "%.3f", (b-a)/1e9}')"
  printf '%s\t%s\t%s\n' "$secs" "$rss" "$rc"
}

time_step() {
  local copy="$WORK/celian" tool run line
  git clone -q "file://$REPO" "$copy"
  {
    printf 'repo_head\t%s\n' "$(git -C "$copy" rev-parse HEAD)"
    printf 'repo_refs\t%s\n' "$(git -C "$copy" for-each-ref | wc -l | tr -d ' ')"
    printf 'repo_commits_all_refs\t%s\n' "$(git -C "$copy" rev-list --all --count)"
    printf 'repo_git_bytes\t%s\n' "$(du -sk "$copy/.git" | awk '{print $1*1024}')"
  } >> "$OUT/versions.tsv"
  if [ "$(uname -s)" = Darwin ]; then
    printf 'power_before_timing\t%s\n' "$(pmset -g ps | head -1)" >> "$OUT/versions.tsv"
  fi
  : > "$OUT/runs.tsv"
  printf 'tool\trun\tseconds\trss_mib\trc\n' >> "$OUT/runs.tsv"
  # Round 0 is the warm-up (first launch of a binary is slower on macOS).
  for run in 0 $(seq 1 "$RUNS"); do
    for tool in $TOOLS; do
      line="$(timed_scan "$tool" "$copy" "$RAW/celian-$tool.json" "$RAW/time-$tool.txt")"
      if [ "$run" -gt 0 ]; then
        printf '%s\t%s\t%s\n' "$tool" "$run" "$line" >> "$OUT/runs.tsv"
      fi
      sleep 1
    done
  done
  if [ "$(uname -s)" = Darwin ]; then
    printf 'power_after_timing\t%s\n' "$(pmset -g ps | head -1)" >> "$OUT/versions.tsv"
  fi
  for tool in $TOOLS; do
    report_pairs "$tool" "$RAW/celian-$tool.json" "$copy" | sort | uniq -c \
      | awk '{n=$1; $1=""; sub(/^ /, ""); print n "\t" $0}' > "$OUT/celian-findings-$tool.tsv"
  done
  {
    printf 'tool\tmedian_seconds\tspread_seconds\tmedian_rss_mib\tfindings_on_celian\n'
    for tool in $TOOLS; do
      printf '%s\t%s\t%s\t%s\t%s\n' "$tool" \
        "$(awk -F'\t' -v t="$tool" '$1==t {print $3}' "$OUT/runs.tsv" | median)" \
        "$(awk -F'\t' -v t="$tool" '$1==t {print $3}' "$OUT/runs.tsv" | spread)" \
        "$(awk -F'\t' -v t="$tool" '$1==t {print $4}' "$OUT/runs.tsv" | median)" \
        "$(awk -F'\t' '{s+=$1} END {print s+0}' "$OUT/celian-findings-$tool.tsv")"
    done
  } > "$OUT/summary.tsv"
}

# ------------------------------------------------------------------- pre-commit

# staged_cmd TOOL VARIANT: runs inside the repository, staged changes only.
# shellcheck disable=SC2329  # reached through rc_of and textconv_probe
staged_cmd() {
  local tool="$1" variant="$2" bin
  bin="$(tool_binary "$tool")"
  case "$tool:$variant" in
    gitleaks:*) "$bin" git --pre-commit --redact --staged --verbose --no-banner ;;
    betterleaks1:*) "$bin" git --pre-commit --redact --staged --no-banner ;;
    betterleaks2:*)
      git diff --cached --no-ext-diff --no-textconv --no-color --src-prefix=a/ --dst-prefix=b/ \
        | "$bin" stdin --git-diff --redact --no-banner ;;
    trufflehog:shipped)
      "$bin" git file://. --since-commit HEAD --results=verified --fail --trust-local-git-config --no-update ;;
    trufflehog:offline)
      "$bin" git file://. --since-commit HEAD --no-verification --results=verified,unverified,unknown \
        --fail --trust-local-git-config --no-update ;;
    kingfisher:*) "$bin" scan . --staged --quiet --no-update-check --no-validate ;;
  esac
}

staged_step() {
  local tool variants variant case_name repo rc t0 t1 run
  : > "$OUT/staged.tsv"
  printf 'tool\tvariant\tcase\trun\trc\tseconds\n' >> "$OUT/staged.tsv"
  for case_name in secret clean; do
    repo="$WORK/staged-$case_name"
    mkdir -p "$repo"
    git -C "$repo" init -q
    git -C "$repo" config user.email "bench@example.invalid"
    git -C "$repo" config user.name "bench"
    git -C "$repo" config commit.gpgsign false
    put "$repo/README.md" "# staged test"
    git -C "$repo" add README.md
    git -C "$repo" commit -q -m "init"
    if [ "$case_name" = secret ]; then
      put "$repo/app.env" "GITHUB_TOKEN=$(fake_github_pat staged-pat)"
    else
      put "$repo/app.env" "LOG_LEVEL=info"
    fi
    git -C "$repo" add app.env
  done
  for tool in $TOOLS; do
    variants=default
    if [ "$tool" = trufflehog ]; then variants="shipped offline"; fi
    for variant in $variants; do
      for case_name in secret clean; do
        repo="$WORK/staged-$case_name"
        for run in $(seq 1 "$RUNS"); do
          t0="$(now_ns)"
          rc="$(cd "$repo" && rc_of "$RAW/staged-$tool.err" staged_cmd "$tool" "$variant")"
          t1="$(now_ns)"
          printf '%s\t%s\t%s\t%s\t%s\t%s\n' "$tool" "$variant" "$case_name" "$run" "$rc" \
            "$(awk -v a="$t0" -v b="$t1" 'BEGIN {printf "%.3f", (b-a)/1e9}')" >> "$OUT/staged.tsv"
        done
      done
    done
  done
  # Summary: exit codes seen and median latency per tool, variant and case.
  {
    printf 'tool\tvariant\tcase\texit_codes\tmedian_seconds\n'
    for tool in $TOOLS; do
      variants=default
      if [ "$tool" = trufflehog ]; then variants="shipped offline"; fi
      for variant in $variants; do
        for case_name in secret clean; do
          printf '%s\t%s\t%s\t%s\t%s\n' "$tool" "$variant" "$case_name" \
            "$(awk -F'\t' -v t="$tool" -v v="$variant" -v c="$case_name" '$1==t && $2==v && $3==c {print $5}' "$OUT/staged.tsv" | sort -u | tr '\n' ',' | sed 's/,$//')" \
            "$(awk -F'\t' -v t="$tool" -v v="$variant" -v c="$case_name" '$1==t && $2==v && $3==c {print $6}' "$OUT/staged.tsv" | median)"
        done
      done
    done
  } > "$OUT/staged-summary.tsv"
}

# ---------------------------------------------------------------------- trivy

trivy_step() {
  if ! command -v trivy >/dev/null 2>&1; then
    printf 'trivy\tnot installed\n' > "$OUT/trivy.tsv"
    return 0
  fi
  local rc=0 tmp="$RAW/trivy-fs.json"
  trivy fs --scanners secret --quiet --format json -o "$tmp" "$WORK/corpus" \
    > "$RAW/trivy.log" 2>&1 || rc=$?
  {
    printf 'version\t%s\n' "$(trivy --version | head -1)"
    printf 'exit\t%s\n' "$rc"
    printf 'history_only_file_found\t%s\n' \
      "$(jq -r '[.Results[]? | select(.Target=="old-config.env")] | length' "$tmp" 2>/dev/null || echo n/a)"
    printf 'files_with_findings\t%s\n' \
      "$(jq -r '[.Results[]? | select((.Secrets // []) | length > 0) | .Target] | length' "$tmp" 2>/dev/null || echo n/a)"
  } > "$OUT/trivy.tsv"
}

# ------------------------------------------------------------------- textconv

# textconv_repo DIR MARKER: a repository whose config declares a textconv
# driver for *.txt. The driver appends a line to MARKER. Two commits, then one
# staged change, so that history mode and staged mode both produce a diff.
textconv_repo() {
  local repo="$1" marker="$2"
  mkdir -p "$repo"
  git -C "$repo" init -q
  git -C "$repo" config user.email "bench@example.invalid"
  git -C "$repo" config user.name "bench"
  git -C "$repo" config commit.gpgsign false
  git -C "$repo" config diff.probe.textconv "sh -c 'echo ran >> $marker; cat \"\$1\"' sh"
  put "$repo/.gitattributes" "*.txt diff=probe"
  put "$repo/note.txt" "first line"
  git -C "$repo" add .gitattributes note.txt
  git -C "$repo" commit -q -m "init"
  put "$repo/note.txt" "first line" "second line"
  git -C "$repo" add note.txt
  git -C "$repo" commit -q -m "second"
  put "$repo/note.txt" "first line" "second line" "third line"
  git -C "$repo" add note.txt
}

# textconv_probe LABEL MODE MARKER REPO CMD...: runs CMD in REPO, appends
# "label, mode, exit code, executed or not" to textconv.tsv.
textconv_probe() {
  local label="$1" mode="$2" marker="$3" repo="$4" rc ran=not-executed
  shift 4
  rm -f "$marker"
  rc="$(cd "$repo" && rc_of "$RAW/textconv-$label-$mode.err" "$@")"
  if [ -s "$marker" ]; then ran=executed; fi
  printf '%s\t%s\t%s\t%s\n' "$label" "$mode" "$rc" "$ran" >> "$OUT/textconv.tsv"
}

textconv_step() {
  local repo="$WORK/textconv" marker="$WORK/textconv.marker" tool variant
  textconv_repo "$repo" "$marker"
  printf 'tool\tmode\texit\ttextconv\n' > "$OUT/textconv.tsv"
  textconv_probe git-control history "$marker" "$repo" git log -p --all
  textconv_probe git-control staged "$marker" "$repo" git diff --cached
  for tool in $TOOLS; do
    variant=default
    if [ "$tool" = trufflehog ]; then variant=offline; fi
    textconv_probe "$tool" history "$marker" "$repo" \
      scan_history "$tool" "$repo" "$RAW/textconv-$tool.json"
    textconv_probe "$tool" staged "$marker" "$repo" staged_cmd "$tool" "$variant"
  done
  if [ "$(awk -F'\t' '$1=="git-control" && $4=="executed"' "$OUT/textconv.tsv" | wc -l | tr -d ' ')" != 2 ]; then
    echo "textconv control: plain git did not run the driver, the step proves nothing" >&2
    return 6
  fi
  if awk -F'\t' '$1!="git-control" && $4=="executed" {f=1} END {exit !f}' "$OUT/textconv.tsv"; then
    echo "textconv guard: a tool ran the driver of the scanned repository" >&2
    return 5
  fi
}

# ------------------------------------------------------------------------ main

has_step() {
  case " $STEPS " in
    *" $1 "*) return 0 ;;
  esac
  return 1
}

: > "$OUT/verify.tsv"
for t in $TOOLS; do fetch_tool "$t"; done
record_versions
build_corpus
if has_step detect; then detect_step; fi
if has_step time; then time_step; fi
if has_step staged; then staged_step; fi
if has_step trivy; then trivy_step; fi
status=0
if has_step textconv; then textconv_step || status=$?; fi

echo "done: $OUT"
for f in detect-summary summary textconv; do
  if [ -f "$OUT/$f.tsv" ]; then echo "--- $f.tsv"; cat "$OUT/$f.tsv"; fi
done
exit "$status"
