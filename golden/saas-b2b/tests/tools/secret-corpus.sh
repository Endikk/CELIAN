# shellcheck shell=bash
# Corpus of fake secrets of BENCH-015 (docs/benchmarks/BENCH-015-scanners-secrets.md),
# for S38: a throw-away Git repository with 12 negatives that must stay silent,
# 14 positives that a scanner must find (the "pos" files of the manifest), two
# values that their providers publish themselves ("info"), and one secret that
# exists in the history only ("hist").
#
# Source of truth for the values: tests/bench/bench-015-secret-scanners.sh in
# CELIAN, copied here so that a project generated from this golden repo carries
# its own detection test (ADR-017, consequences). Sourced, not run:
#   . tests/tools/secret-corpus.sh
#   build_corpus <empty directory> <manifest file>
# The manifest has one line per file: kind, path, description, tab separated.
#
# Every fake value is built here from fragments, at run time, so that no file
# of the repository holds a complete token (the scan of the history would flag
# it). The synthetic values follow the documented format of their provider and
# were never issued by it. Two values are the ones the providers publish
# themselves: the AWS example key pair (IAM user guide) and the Azurite
# development account key (Azurite README). No real secret is used.
#
# Needs git, openssl, gzip, xxd, tr, cut and awk.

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
  printf '%s\t%s\t%s\n' "$1" "$2" "$3" >> "$manifest_file"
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
  local c="$1" manifest_file="$2"
  local aws_ex_id ex_b aws_id aws_secret gh_pat stripe slack_bot slack_hook
  local google sendgrid npm_tok dev_b jwt pg_pw db_pw k8s_pw sha_hex integrity
  : > "$manifest_file"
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
