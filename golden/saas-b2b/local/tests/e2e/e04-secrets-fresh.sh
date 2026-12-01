#!/usr/bin/env bash
# control: E04
# carries: FR-004, FR-005; SC-004; ADR-007, condition 1; ADR-012, condition 10; ADR-014, condition 6; ADR-015, condition 19; research RS-10
#
# Two new environments share no password: task down, task up, read the
# passwords of db-auth, db-superuser and cache-auth; task down, task up, read them
# again. Each password is 32 characters at least and none of the known
# values (root, admin, postgres, password, changeme, mysecretpassword,
# foobared, password123, password1, password2, the empty value); the
# passwords of one environment differ (three in lite, and in standard a
# fourth, that of mail-ui-auth: the part of mp-ui-auth after the first colon,
# without space or colon, the user name mailpit staying out of the
# comparison, ADR-014, condition 6); no password of the first environment
# comes back in the second. username is fixed by construction and stays out
# of the comparison (ADR-012, condition 10). The values stay in the memory of
# the test: no message prints one. The mirror volume is kept between both, so
# the second start reads the images from it.
#
# In the standard profile, the two Secrets of the identity layer, idp-admin
# and idp-db, follow the same rules, with the three known values that
# ADR-013, condition 6 adds (keycloak, change_me, Password1!): five passwords
# per environment, all distinct, none shared between the two environments. The
# profile is the one that task up announces.
#
# gateway-tls holds a key and a certificate, no password (research RS-10;
# contracts/secrets.md): the 32-character rule does not apply to it. In each
# environment its tls.key is a PEM private key, its tls.crt a PEM
# certificate, and the key is the key of the certificate; between the two
# environments neither the key nor the certificate comes back. Only their
# SHA-256 fingerprints are kept and compared; none is printed.
set -uo pipefail
# shellcheck disable=SC1091 # lib/e2e.sh is checked on its own
. "$(dirname -- "${BASH_SOURCE[0]}")/lib/e2e.sh"

# read_mail_password: appends to PASSWORDS the password of mail-ui-auth, the
# part of the key mp-ui-auth that follows the first colon (ADR-014, condition
# 6), and checks it against the rules of a password, plus the two that its
# format adds: no space and no colon, which separate the entries of MP_UI_AUTH
# (S12 of BENCH-013). The user name before the colon is fixed by construction
# and stays out of the comparison, as username does for db-auth.
read_mail_password() {
  local value password known
  if ! value="$(mail_credential)"; then
    fail "the Secret $E2E_MAIL_SECRET has no readable key $E2E_MAIL_KEY after task up"
    return 0
  fi
  if [ "${value%%:*}" != "$E2E_MAIL_USER" ] || [ "$value" = "${value#*:}" ]; then
    fail "the key $E2E_MAIL_KEY of $E2E_MAIL_SECRET is not \"$E2E_MAIL_USER:<password>\""
    return 0
  fi
  password="${value#*:}"
  if [ "${#password}" -lt "$E2E_MIN_PASSWORD_LENGTH" ]; then
    fail "the password of $E2E_MAIL_SECRET is ${#password} characters long, $E2E_MIN_PASSWORD_LENGTH at least expected"
  fi
  case "$password" in
    *[[:space:]:]*) fail "the password of $E2E_MAIL_SECRET holds a space or a colon, which separate the entries of MP_UI_AUTH" ;;
  esac
  for known in $E2E_KNOWN_VALUES; do
    [ "$password" = "$known" ] && fail "the password of $E2E_MAIL_SECRET is a known value"
  done
  PASSWORDS="$PASSWORDS$password"$'\n'
}

# read_passwords: sets PASSWORDS to the passwords of the Secrets of
# E2E_PASSWORD_SECRETS, one per line, in that order, then that of
# mail-ui-auth in the standard profile; checks each against the rules,
# and fails the test on a break, in this shell.
read_passwords() {
  local secret value known
  PASSWORDS=""
  for secret in $E2E_PASSWORD_SECRETS; do
    if ! value="$(secret_value "$secret" password)"; then
      fail "the Secret $secret has no readable key password after task up"
      continue
    fi
    if [ "${#value}" -lt "$E2E_MIN_PASSWORD_LENGTH" ]; then
      fail "the password of $secret is ${#value} characters long, $E2E_MIN_PASSWORD_LENGTH at least expected"
    fi
    for known in $E2E_KNOWN_VALUES; do
      [ "$value" = "$known" ] && fail "the password of $secret is a known value"
    done
    PASSWORDS="$PASSWORDS$value"$'\n'
  done
  [ "$E2E_PROFILE" != standard ] || read_mail_password
}

# read_tls: sets TLS_SUMS to the SHA-256 fingerprints of tls.crt and tls.key
# of gateway-tls, one per line, and fails the test when the Secret is not a
# PEM certificate with the PEM private key that belongs to it.
read_tls() {
  local crt_head key_head
  TLS_SUMS=""
  crt_head="$(secret_value "$E2E_TLS_SECRET" tls.crt 2>/dev/null | head -n 1)"
  key_head="$(secret_value "$E2E_TLS_SECRET" tls.key 2>/dev/null | head -n 1)"
  if [ "$crt_head" != "-----BEGIN CERTIFICATE-----" ]; then
    fail "the key tls.crt of $E2E_TLS_SECRET is not a PEM certificate after task up"
  fi
  # A pattern, not the label itself: the hook detect-private-key of the
  # repository refuses a file that holds the label of a private key.
  if ! [[ $key_head =~ ^-----BEGIN\ ([A-Z]+\ )?PRIVATE\ KEY-----$ ]]; then
    fail "the key tls.key of $E2E_TLS_SECRET is not a PEM private key after task up"
  fi
  tls_pair_matches || fail "the key tls.key of $E2E_TLS_SECRET is not the key of the certificate tls.crt"
  TLS_SUMS="$(secret_value "$E2E_TLS_SECRET" tls.crt 2>/dev/null | sha256_stdin)"$'\n'
  TLS_SUMS="$TLS_SUMS$(secret_value "$E2E_TLS_SECRET" tls.key 2>/dev/null | sha256_stdin)"$'\n'
}

# distinct_count VALUES: the number of distinct lines of VALUES.
distinct_count() {
  printf '%s' "$1" | LC_ALL=C sort -u | grep -c . || true
}

must_succeed down || e2e_finish
must_succeed up || e2e_finish
adopt_profile
# shellcheck disable=SC2086 # the Secrets are a list of words
expected="$(count_words $E2E_PASSWORD_SECRETS)"
# One more in standard: the password of mail-ui-auth.
[ "$E2E_PROFILE" != standard ] || expected=$((expected + 1))
read_passwords
read_tls
first_tls="$TLS_SUMS"
first="$PASSWORDS"
if [ "$(distinct_count "$first")" -ne "$expected" ]; then
  fail "the $expected passwords of the first environment ($E2E_PASSWORD_SECRETS) are not $expected distinct values"
fi

must_succeed down || e2e_finish
must_succeed up || e2e_finish
adopt_profile
read_passwords
read_tls
second_tls="$TLS_SUMS"
second="$PASSWORDS"
if [ "$(distinct_count "$second")" -ne "$expected" ]; then
  fail "the $expected passwords of the second environment ($E2E_PASSWORD_SECRETS) are not $expected distinct values"
fi

common="$(LC_ALL=C comm -12 <(printf '%s' "$first" | LC_ALL=C sort -u) <(printf '%s' "$second" | LC_ALL=C sort -u) | grep -c . || true)"
if [ "$common" -ne 0 ]; then
  fail "$common password(s) of the first environment come back in the second"
fi
tls_common="$(LC_ALL=C comm -12 <(printf '%s' "$first_tls" | LC_ALL=C sort -u) <(printf '%s' "$second_tls" | LC_ALL=C sort -u) | grep -c . || true)"
if [ "$tls_common" -ne 0 ]; then
  fail "the key or the certificate of $E2E_TLS_SECRET of the first environment comes back in the second ($tls_common value(s))"
fi
printf 'note: two new environments, %s and %s distinct passwords, none shared; the key and the certificate of %s differ.\n' \
  "$(distinct_count "$first")" "$(distinct_count "$second")" "$E2E_TLS_SECRET"

e2e_finish
