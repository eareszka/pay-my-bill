#!/usr/bin/env bash
# Signs a release bundle with the Play upload key, checks the signature, and prints the upload
# certificate's SHA-256 fingerprint (#385). The release workflow runs it with the real key; the
# Android check runs it on every mobile PR with a throwaway one.
#
# Usage: bash sign-bundle.sh UNSIGNED.aab SIGNED.aab
# The key comes from the environment: ANDROID_UPLOAD_KEYSTORE (the keystore file in base64),
# ANDROID_KEYSTORE_PASSWORD, ANDROID_KEY_ALIAS, and ANDROID_KEY_PASSWORD. The key file is
# deleted however the script ends. If ANDROID_UPLOAD_CERT_SHA256 is set to Play Console's upload
# certificate, a key with any other certificate stops the script before it signs.
set -euo pipefail

[ $# -eq 2 ] || { echo "Usage: bash sign-bundle.sh UNSIGNED.aab SIGNED.aab" >&2; exit 2; }
for name in ANDROID_UPLOAD_KEYSTORE ANDROID_KEYSTORE_PASSWORD ANDROID_KEY_ALIAS ANDROID_KEY_PASSWORD; do
  [ -n "${!name:-}" ] || { echo "Missing $name" >&2; exit 1; }
done

sha256() { awk '/^[[:space:]]*SHA256: /{sub(/^[[:space:]]*SHA256: /, ""); sub(/\r$/, ""); print; exit}' <<<"$1"; }
# Play Console and keytool differ in colons and case, and a pasted value may carry spaces.
normalize() { tr -cd '[:xdigit:]' <<<"$1" | tr '[:lower:]' '[:upper:]'; }

# A signed bundle would get a second signer, and the fingerprint could be the other one.
entries="$(jar tf "$1" | tr -d '\r')"
if grep -q -i -E '^META-INF/[^/]+\.(SF|RSA|DSA|EC)$' <<<"$entries"; then
  echo "$1 is already signed. Sign the unsigned bundle." >&2
  exit 1
fi

key="$(mktemp)"
trap 'rm -f "$key"' EXIT
printf '%s' "$ANDROID_UPLOAD_KEYSTORE" | base64 --decode > "$key"
listing="$(keytool -list -v -keystore "$key" -alias "$ANDROID_KEY_ALIAS" -storepass:env ANDROID_KEYSTORE_PASSWORD)"
key_cert="$(sha256 "$listing")"
[ -n "$key_cert" ] || { echo "No certificate for $ANDROID_KEY_ALIAS in the keystore" >&2; exit 1; }
play_cert="${ANDROID_UPLOAD_CERT_SHA256:-}"
if [ -n "$play_cert" ] && [ "$(normalize "$key_cert")" != "$(normalize "$play_cert")" ]; then
  echo "The key's certificate ($key_cert) isn't Play's upload certificate ($play_cert). Check the keystore secret." >&2
  exit 1
fi

# The passwords come from the environment, never the command line.
jarsigner -keystore "$key" -storepass:env ANDROID_KEYSTORE_PASSWORD -keypass:env ANDROID_KEY_PASSWORD \
  -signedjar "$2" "$1" "$ANDROID_KEY_ALIAS" > /dev/null

# An upload key's certificate is self-signed, so this checks the signature, not a chain of trust.
verify="$(jarsigner -verify "$2")"
grep -q "^jar verified" <<<"$verify" || { echo "The signed bundle doesn't verify" >&2; exit 1; }
signed_cert="$(sha256 "$(keytool -printcert -jarfile "$2")")"
[ "$signed_cert" = "$key_cert" ] || { echo "The bundle's signer ($signed_cert) isn't the upload key ($key_cert)" >&2; exit 1; }
echo "$signed_cert"
