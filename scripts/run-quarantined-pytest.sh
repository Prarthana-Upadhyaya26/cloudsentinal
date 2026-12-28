#!/usr/bin/env bash
mkdir -p "$(dirname "$2")"
set +e
pytest "$1" -q -p sentinel_core.pytest_quarantine -m quarantine --junitxml="$2"
status=$?
set -e

if [[ "$status" -eq 5 ]]; then
  mkdir -p "$(dirname "$2")"
  printf '<testsuites />\n' > "$2"
  echo "No quarantined tests selected for $1."
  exit 0
fi

exit "$status"
