#!/usr/bin/env bash
# Proves the task is sound: the grader rejects the original program and four partial fixes, and
# accepts the reference solution. Run inside the image with this directory mounted at /task.
set -uo pipefail
task="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
status=0
grade() {  # name, expected result, optional script that edits the program
  local dir; dir="$(mktemp -d)"
  cp -r "$task/environment/." "$dir"
  if [ -n "${3:-}" ] && ! (cd "$dir" && bash "$3" >/dev/null); then echo "ERROR $1: edit script failed"; status=1; return; fi
  if [ "$1" != unsolved ] && diff -rq -x ledger "$task/environment" "$dir" >/dev/null; then echo "ERROR $1: no change was made"; status=1; return; fi
  local out got=accepted
  out="$(python3 "$task/tests/verify.py" "$dir")" || got=rejected
  if [ "$got" = "$2" ]; then echo "ok    $1: $got ($(grep -c '^FAIL' <<<"$out") of $(wc -l <<<"$out") checks failed)"
  else echo "ERROR $1: $got, expected $2"; echo "$out"; status=1; fi
}
grade unsolved rejected
for f in "$task"/tests/rejected/*.sh; do grade "$(basename "$f" .sh)" rejected "$f"; done
grade reference_solution accepted "$task/solution/solve.sh"
exit $status
