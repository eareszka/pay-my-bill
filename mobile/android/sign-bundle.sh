#!/usr/bin/env bash
# Signs a release bundle with the Play upload key, checks the signature, and prints the upload
# certificate's SHA-256 fingerprint (#385). The release workflow runs it with the real key; the
# Android check runs it on every mobile PR with a throwaway one.
#
# Usage: bash sign-bundle.sh UNSIGNED.aab SIGNED.aab
# The key comes from the environment: ANDROID_UPLOAD_KEYSTORE (the keystore file in base64),
# ANDROID_KEYSTORE_PASSWORD, ANDROID_KEY_ALIAS, and ANDROID_KEY_PASSWORD. The key file is
# deleted however the script ends.
set -euo pipefail

[ $# -eq 2 ] || { echo "Usage: bash sign-bundle.sh UNSIGNED.aab SIGNED.aab" >&2; exit 2; }
for name in ANDROID_UPLOAD_KEYSTORE ANDROID_KEYSTORE_PASSWORD ANDROID_KEY_ALIAS ANDROID_KEY_PASSWORD; do
  [ -n "${!name:-}" ] || { echo "Missing $name" >&2; exit 1; }
done

key="$(mktemp)"
trap 'rm -f "$key"' EXIT
printf '%s' "$ANDROID_UPLOAD_KEYSTORE" | base64 --decode > "$key"

# The passwords come from the environment, never the command line.
jarsigner -keystore "$key" -storepass:env ANDROID_KEYSTORE_PASSWORD -keypass:env ANDROID_KEY_PASSWORD \
  -signedjar "$2" "$1" "$ANDROID_KEY_ALIAS" > /dev/null

# An upload key's certificate is self-signed, so this checks the signature, not a chain of trust.
verify="$(jarsigner -verify "$2")"
grep -q "^jar verified" <<<"$verify" || { echo "The signed bundle doesn't verify" >&2; exit 1; }
certs="$(keytool -printcert -jarfile "$2")"
fingerprint="$(awk '/^[[:space:]]*SHA256: /{sub(/^[[:space:]]*SHA256: /, ""); print; exit}' <<<"$certs")"
[ -n "$fingerprint" ] || { echo "No signing certificate in the bundle" >&2; exit 1; }
echo "$fingerprint"
