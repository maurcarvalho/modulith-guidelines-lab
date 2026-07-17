# Pipeline entry points. Each target maps to a stage in docs/HOWTO-REPLICATE.md.
# Stages are implemented in scripts/ as the study proceeds; a target whose script
# does not exist yet fails loudly rather than pretending.

.PHONY: env-check validate calibrate screen measure aggregate figures artifact check-anon

validate:
	python3 scripts/validate.py

env-check:
	@command -v git >/dev/null || { echo "MISSING: git"; exit 1; }
	@command -v python3 >/dev/null || { echo "MISSING: python3"; exit 1; }
	@command -v cloc >/dev/null || command -v tokei >/dev/null || { echo "MISSING: cloc or tokei"; exit 1; }
	@git --version && python3 --version
	@echo "env-check: ok (per-ecosystem extractors are checked at the measure stage)"

calibrate:
	scripts/calibrate.sh

screen:
	scripts/screen.sh
	python3 scripts/validate.py

measure:
	scripts/measure.sh $(REPO)

aggregate:
	scripts/aggregate.py
	python3 scripts/validate.py

figures:
	scripts/figures.py

reproduce:
	scripts/reproduce.sh $(REPO)

# ---- maintainer-only targets (excluded from the public artifact) ----

artifact:
	scripts/build_artifact.sh

check-anon:
	scripts/check_anonymization.sh

sync-agents:
	cp .claude/agents/*.md agents/
	@echo "agents/ mirror synced (EVALUATION-PROTOCOL.md lives only in agents/)"
