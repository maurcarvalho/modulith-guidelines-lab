# Pipeline entry points. Each target maps to a stage in docs/HOWTO-REPLICATE.md.
# Stages are implemented in scripts/ as the study proceeds; a target whose script
# does not exist yet fails loudly rather than pretending.

.PHONY: env-check validate calibrate screen measure aggregate figures smells-gate smells-values artifact check-anon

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

# Smell study eligibility gate (analysis/SMELL-RULEBOOKS.md, Part 1). The
# per-repository gate commands are in data/raw/<repo>/commands.sh; this target
# runs the script self-checks and joins the per-repository files.
smells-gate:
	python3.13 scripts/smells_gate_dotnet_elixir.py --selftest
	python3.13 scripts/smells_gate_jvm.py --selftest
	python3.13 scripts/smells_gate_php.py --selftest
	python3.13 scripts/smells_gate_python.py --selftest
	python3.13 scripts/smells_gate_rails.py --selftest
	python3.13 scripts/smells_gate_tsjs_a.py --self-check
	python3.13 scripts/smells_gate_tsjs_b.py --self-check
	python3.13 scripts/smells_gate.py aggregate
	python3 scripts/validate.py

# Collects the smell values already computed per repository (frozen-based and
# data-family) into data/derived/smells_long.csv.
smells-values:
	python3.13 scripts/smells_frozen.py --selftest
	python3.13 scripts/smells_data.py --selftest
	python3.13 scripts/smells_data_django.py --selftest
	python3.13 scripts/smells_data_dotnet_elixir.py --selftest
	python3.13 scripts/smells_data_jvm.py --selftest
	python3.13 scripts/smells_data_magento.py --selftest
	python3.13 scripts/smells_data_php_orm.py --selftest
	python3.13 scripts/smells_data_rails.py --selftest
	python3.13 scripts/smells_data_shopware.py --selftest
	python3.13 scripts/smells_data_strapi_knex.py --selftest
	python3.13 scripts/smells_data_typeorm.py --selftest
	python3.13 scripts/smells_frozen.py
	@# data-family rates: values_data.json is recomputed per repository with
	@# scripts/smells_data.py after its extractor; commands are in data/raw/<repo>/commands.sh
	python3.13 scripts/smells_symbols.py --selftest
	python3.13 scripts/smells_symbols.py
	python3.13 scripts/smells_long.py
	python3 scripts/validate.py

# ---- maintainer-only targets (excluded from the public artifact) ----

artifact:
	scripts/build_artifact.sh

check-anon:
	scripts/check_anonymization.sh

sync-agents:
	cp .claude/agents/*.md agents/
	@echo "agents/ mirror synced (EVALUATION-PROTOCOL.md lives only in agents/)"
