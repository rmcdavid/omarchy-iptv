#!/bin/bash
# scripts/dev-harness/spikes/process-exit-order/chunk.sh -- D-HOST-26 (J893):
# run the named cases (cases/LIST.txt: name, seconds, loaders) in a fresh
# 0700 scratch folder, under one hold of HEAVY_LOCK when it is set.
#   OUT=<folder> chunk.sh NAME...     GDBX=file is passed on to run-case.sh
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
: "${OUT:?set OUT to the folder results.jsonl goes in}"
mkdir -p "$OUT" || exit 4
SCR=$(mktemp -d "${TMPDIR:-/tmp}/pxo.XXXXXX") || exit 4
chmod 700 "$SCR" && mkdir -m 700 "$SCR/tmp" "$SCR/rt" || exit 4
trap 'rm -rf -- "$SCR"' EXIT
export SCR OUT
LOCK=${HEAVY_LOCK:-/dev/null}
exec 9<"$LOCK" || exit 4
flock -w 3600 9 || { echo "chunk: the heavy lock was not free within 3600 s"; exit 4; }
echo "chunk: lock taken at $(date +%H:%M:%S)"
for name in "$@"; do
  line=$(grep -E "^$name " "$HERE/cases/LIST.txt")
  [[ -n $line ]] || { echo "chunk: no case $name"; continue; }
  secs=$(cut -d' ' -f2 <<<"$line"); loaders=$(cut -d' ' -f3 <<<"$line")
  : >"$SCR/tmp/hx26-file"; rm -f "$SCR/rt/hx.sock"
  HX_LOCKED=1 bash "$HERE/run-case.sh" "$HERE/cases/$name.json" "$secs" "$loaders" 9<&-
  st=$?
  echo "chunk: $name ended $st at $(date +%H:%M:%S)"
  if (( st == 99 || st == 3 )); then echo "chunk: STOPPED"; flock -u 9; exit "$st"; fi
done
flock -u 9
echo "chunk: done at $(date +%H:%M:%S)"
