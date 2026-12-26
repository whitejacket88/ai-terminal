#!/usr/bin/env bash
# Runs every test, the window tests side by side. Prints only what failed.
cd "$(dirname "$0")/.." || exit 1
many=7; [ "$(uname)" = Darwin ] && many=5
command -v timeout >/dev/null || timeout() { perl -e 'alarm shift; exec @ARGV' "$@"; }
d=$(mktemp -d); trap 'rm -rf "$d"' EXIT
one() { timeout 60 .venv/bin/python -m pytest -q -s --tb=short -p no:cacheprovider --basetemp "$d/tmp-${1//[^a-z_]/_}" "$1" >"$d/${1//\//_}" 2>&1 || { echo "FAILED $1"; grep -vE 'Vulkan|GLX|GPUInfo|Binary file' "$d/${1//\//_}" | cut -c1-260 | tail -30; touch "$d/bad"; }; }
one tests/test_providers.py &
for f in tests/test_box.py tests/test_classic.py tests/test_agent.py tests/test_more.py tests/test_files.py tests/test_notes.py tests/test_github.py tests/test_updates.py tests/test_photo.py tests/test_system.py tests/test_workspace.py tests/test_manager.py tests/test_cart.py tests/test_soul.py tests/test_drive.py tests/test_mac.py; do for t in $(grep -oE '^def test_\w+' "$f" | cut -c5-); do while [ "$(jobs -rp | wc -l)" -ge $many ]; do wait -n 2>/dev/null || wait; done; one "$f::$t" & done; done
(cd tests && XDG_CONFIG_HOME="$d" timeout 40 ../.venv/bin/python quit_check.py >"$d/quit" 2>&1 || { echo "FAILED quit"; tail -5 "$d/quit"; touch "$d/bad"; }) &
wait; grep -h '^page:' "$d"/* 2>/dev/null | sort | uniq -c | head -5
[ -e "$d/bad" ] && exit 1; echo "all tests pass"
