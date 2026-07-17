#!/usr/bin/env bash
# Maintainer-only: scan artifact-bound files for identifying strings.
# Usage: scripts/check_anonymization.sh [dir]   (default: the artifact whitelist in place)
# Exit 1 on any hit. The blocklist lives in .anonblocklist (internal, never shipped).
set -euo pipefail
cd "$(dirname "$0")/.."

BLOCKLIST=".anonblocklist"
[ -f "$BLOCKLIST" ] || { echo "missing $BLOCKLIST"; exit 2; }

# Files/dirs that ship in the artifact (keep in sync with build_artifact.sh)
PUBLIC_PATHS=(README.md LICENSE Makefile EXPERIMENT_DESIGN.md MEASUREMENT_PLAYBOOK.md \
  ANALYSIS_PLAN.md REPO_CANDIDATES.md repos.json docs data scripts analysis agents .gitignore)

TARGET="${1:-.}"
fail=0
while IFS= read -r pattern; do
  [[ -z "$pattern" || "$pattern" == \#* ]] && continue
  if [ "$TARGET" = "." ]; then
    hits=$(grep -rniE "$pattern" "${PUBLIC_PATHS[@]}" 2>/dev/null \
           | grep -vE '^(scripts/check_anonymization\.sh|scripts/build_artifact\.sh):' || true)
  else
    hits=$(grep -rniE "$pattern" "$TARGET" 2>/dev/null || true)
  fi
  if [ -n "$hits" ]; then
    echo "ANONYMIZATION FAILURE for pattern: $pattern"
    echo "$hits"
    fail=1
  fi
done < "$BLOCKLIST"

if [ "$fail" -eq 0 ]; then
  echo "anonymization check: clean"
else
  exit 1
fi
