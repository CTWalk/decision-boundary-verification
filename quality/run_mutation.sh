#!/usr/bin/env bash
# Usage: quality/run_mutation.sh <venv-python> [git-ref (default b5d1fe9)] [outdir]
# <venv-python>: python of a venv installed from requirements-quality.lock.
# Copies <git-ref> via git archive (or the working tree if ref is WORKTREE) into a temp dir,
# writes the mutmut config there and runs mutmut on reference_loop/.
# Never runs mutmut inside the repo. Env: TESTS (default "tests/").
set -euo pipefail
PY=$(cd "$(dirname "$1")" && pwd)/$(basename "$1")
REF=${2:-b5d1fe9}  # checkpoint commit = the "before" baseline
REPO=$(cd "$(dirname "$0")/.." && pwd)
TESTS=${TESTS:-tests/}
W=$(mktemp -d)
if [ "$REF" != "WORKTREE" ]; then
  git -C "$REPO" archive "$REF" | tar -x -C "$W"
  # Overlay the current tests_quality/ (new files only; the code under test stays at $REF).
  # It only runs when TESTS names it, e.g. TESTS="tests/ tests_quality/".
  [ -d "$REPO/tests_quality" ] && rsync -a --exclude __pycache__ --exclude .hypothesis "$REPO/tests_quality/" "$W/tests_quality/"
else
  rsync -a --exclude .git --exclude mutants --exclude __pycache__ --exclude .handoff \
    --exclude .pytest_cache --exclude .hypothesis --exclude .coverage "$REPO"/ "$W"/
fi
cd "$W"
cat > setup.cfg <<CFG
[mutmut]
source_paths=reference_loop
pytest_add_cli_args_test_selection=
$(for t in $TESTS; do echo "    $t"; done)
also_copy=
    evaluation_design/
    oracle_qualification/
    contracts/
    evidence/
    validate_contracts.py
    tests_quality/
CFG
mkdir -p tests_quality  # also_copy needs the path to exist
BIN=$(dirname "$PY")
"$BIN/mutmut" --version
"$BIN/mutmut" run >/dev/null 2>&1 || true
"$BIN/mutmut" results --all true 2>/dev/null > results.txt
[ -n "${3:-}" ] && mkdir -p "$3" && cp results.txt "$3/results-all.txt"
echo "workdir: $W"
echo "== status counts =="
sed -E 's/^.*: //' results.txt | sort | uniq -c
echo "== per module =="
sed -E 's/^ *reference_loop\.([a-z_]+)\..*: (.*)$/\1 \2/' results.txt | sort | uniq -c
