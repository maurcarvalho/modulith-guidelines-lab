#!/usr/bin/env bash
# Reproducibility spot-check: re-execute a repo's commands.sh against its pinned SHA
# and diff the regenerated metrics against the committed ones.
# Usage: scripts/reproduce.sh <repo-name>   (or: make reproduce REPO=<repo-name>)
set -euo pipefail
cd "$(dirname "$0")/.."

NAME="${1:?usage: scripts/reproduce.sh <repo-name>}"
RAW="data/raw/$NAME"
[ -f "$RAW/commands.sh" ] || { echo "no $RAW/commands.sh; nothing to reproduce"; exit 2; }
[ -f "$RAW/metrics.json" ] || { echo "no $RAW/metrics.json; nothing to compare"; exit 2; }

URL=$(python3 -c "import json;print(json.load(open('$RAW/metrics.json')).get('url',''))")
SHA=$(python3 -c "import json;print(json.load(open('$RAW/metrics.json')).get('sha',''))")
[ -n "$SHA" ] || { echo "metrics.json carries no sha; artifact predates the self-contained rule"; exit 2; }

# Snapshot the committed outputs, then re-run from the lab root.
SNAP=$(mktemp -d)
cp -R "$RAW" "$SNAP/committed"

if [ ! -d "workdir/$NAME" ]; then
  [ -n "$URL" ] || { echo "no clone present and metrics.json carries no url"; exit 2; }
  git clone --filter=blob:none "$URL" "workdir/$NAME"
fi
git -C "workdir/$NAME" checkout --quiet "$SHA"

bash "$RAW/commands.sh"

echo "--- diff committed vs regenerated (empty means reproduced) ---"
if diff -u "$SNAP/committed/metrics.json" "$RAW/metrics.json"; then
  echo "REPRODUCED: $NAME metrics are identical"
  status=0
else
  echo "MISMATCH: $NAME regenerated metrics differ (tool versions? see scripts/ENVIRONMENT.md)"
  status=1
fi
echo "committed snapshot kept at: $SNAP/committed"
exit $status
