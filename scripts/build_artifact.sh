#!/usr/bin/env bash
# Maintainer-only: export the anonymized replication artifact as a fresh tree
# (no git history; the working repo's history carries author identity).
# Output: dist/artifact/ + dist/modulith-guidelines-artifact.zip
set -euo pipefail
cd "$(dirname "$0")/.."

OUT="dist/artifact"
rm -rf "$OUT" && mkdir -p "$OUT"

# Whitelist (keep in sync with PUBLIC_PATHS in check_anonymization.sh).
# Internal, never shipped: CLAUDE.md, HISTORIC_CONTEXT.md, PAPER_INTEGRATION.md,
# .claude/, .anonblocklist, this script, check_anonymization.sh, dist/, workdir/.
# CITATION.cff is EXCLUDED (carries author identity)
SHIP=(README.md LICENSE Makefile EXPERIMENT_DESIGN.md MEASUREMENT_PLAYBOOK.md \
  ANALYSIS_PLAN.md REPO_CANDIDATES.md repos.json .gitignore)
SHIP_DIRS=(docs data analysis agents)

for f in "${SHIP[@]}"; do
  [ -e "$f" ] && cp "$f" "$OUT/"
done
for d in "${SHIP_DIRS[@]}"; do
  [ -d "$d" ] && rsync -a --exclude '.DS_Store' --exclude '__pycache__' --exclude '*.err' "$d" "$OUT/"
done
# scripts/ ships without the maintainer tooling
mkdir -p "$OUT/scripts"
rsync -a --exclude 'build_artifact.sh' --exclude 'check_anonymization.sh' \
  --exclude '.DS_Store' scripts/ "$OUT/scripts/"
# Strip maintainer-only targets from the shipped Makefile
sed '/---- maintainer-only/,$d' Makefile > "$OUT/Makefile"

scripts/check_anonymization.sh "$OUT"

mkdir -p dist
(cd dist && rm -f modulith-guidelines-artifact.zip \
  && zip -qr modulith-guidelines-artifact.zip artifact)
echo "artifact built: dist/modulith-guidelines-artifact.zip"
