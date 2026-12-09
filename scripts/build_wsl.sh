#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
export THEOS="${THEOS:-/home/root200301/theos}"
export PATH="$THEOS/toolchain/linux/iphone/bin:$THEOS/bin:$PATH"
if [[ ! -f "$THEOS/makefiles/common.mk" ]]; then
    echo "Theos not found: $THEOS" >&2
    exit 2
fi
if [[ ! -d "$THEOS/sdks/iPhoneOS16.5.sdk" ]]; then
    echo "iPhoneOS16.5.sdk not found under $THEOS/sdks" >&2
    exit 3
fi
cd "$ROOT"
make clean
make -j2 FINALPACKAGE=1 DEBUG=0 STRIP=1 TARGET_DSYMUTIL=
binary="$ROOT/.theos/obj/XHSCommentAssistant.dylib"
if [[ ! -f "$binary" ]]; then echo 'No final signed dylib produced' >&2; exit 4; fi
mkdir -p "$ROOT/build"
cp "$binary" "$ROOT/build/XHSCommentAssistant.dylib"
cp "$ROOT/XHSCommentAssistant.plist" "$ROOT/build/XHSCommentAssistant.plist"
python3 "$ROOT/scripts/verify_binary.py" "$ROOT/build/XHSCommentAssistant.dylib"
sha256sum "$ROOT/build/XHSCommentAssistant.dylib" > "$ROOT/build/XHSCommentAssistant.dylib.sha256"

echo 'Built: build/XHSCommentAssistant.dylib'
