#!/usr/bin/env bash
# Apply the patches this firmware needs to the ESP-Matter checkout in
# ESP_MATTER_PATH. Running it again changes nothing.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
: "${ESP_MATTER_PATH:?source tools/env.sh first}"
SDK="$ESP_MATTER_PATH/connectedhomeip/connectedhomeip"
[[ -d "$SDK/src" ]] || {
    printf 'no connectedhomeip checkout in %s\n' "$SDK" >&2
    exit 1
}
for file in "$ROOT"/patches/connectedhomeip/*.patch; do
    name="$(basename "$file")"
    if patch --directory "$SDK" --strip 1 --dry-run --force --reverse --silent <"$file" >/dev/null; then
        printf 'already applied: %s\n' "$name"
    elif patch --directory "$SDK" --strip 1 --dry-run --force --silent <"$file" >/dev/null; then
        patch --directory "$SDK" --strip 1 --force --silent <"$file"
        printf 'applied: %s\n' "$name"
    else
        printf '%s fits neither a clean nor a patched SDK. check the revision in docs/setup.md\n' "$name" >&2
        exit 1
    fi
done
