#!/bin/sh
# Run from anywhere with a clean checkout, using a Go overlay for the updater test.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
src=$(cd "$1" && pwd)
export POP_VERSION="$2"
if [ "$3" = online ]; then
    export POP_ONLINE=1
else
    unset POP_ONLINE
    POP_ARTIFACTS=$(cd "$3" && pwd)
    export POP_ARTIFACTS
fi
tmp=$(mktemp -d)
trap 'rm -f "$tmp/results" "$tmp/overlay.json" "$tmp/feed_local_test.go"; rmdir "$tmp"' EXIT
cp "$here/feed_local_test.go.txt" "$tmp/feed_local_test.go"
cd "$src/echod"
python3 - "$tmp" <<'PY'
import json,sys,pathlib
temp=pathlib.Path(sys.argv[1])
(temp/'overlay.json').write_text(json.dumps({"Replace":{str(pathlib.Path.cwd()/'internal/update/feed_local_test.go'):str(temp/'feed_local_test.go')}}))
PY
run_test() {
    name=$1
    shift
    if ! go test -count=1 -tags dot,cannoli,churro,popfork -run "^$name\$" -v "$@" >"$tmp/results" 2>&1; then
        cat "$tmp/results" >&2
        exit 1
    fi
    cat "$tmp/results"
    grep -q "^--- PASS: $name " "$tmp/results" || {
        echo "$name was missing or skipped" >&2
        exit 1
    }
}
run_test TestPlainAW21018Bar ./internal/hardware/led
run_test TestForkFeedLocal -overlay="$tmp/overlay.json" ./internal/update
