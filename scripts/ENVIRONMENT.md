# Pinned Tool Versions

Versions used to produce the published numbers. Update this file the moment a tool is
first used or upgraded; the reproduction target is SHA + commands.sh + this file.

**Toolchain unification (decided after the pilot; enforce at Phase 1 start):** the
pilot ran divergent toolchains (python 3.9.4 vs 3.13.0, cloc 2.06/npx vs 2.10/brew).
The real run standardizes ONE toolchain: python 3.13 (Homebrew; grimp needs >= 3.11),
cloc 2.10 (Homebrew), a real ripgrep binary on PATH (brew install ripgrep; the `rg`
shell function shadow found in the pilot must not be relied on: scripts call the
pinned binary path or plain grep). The pilot rows below are historical; replace them
with the unified pins when Phase 1 begins.

| Tool | Version | Pinned on | Used for |
|---|---|---|---|
| git | 2.50.1 (Apple Git-155) | 2026-07-17 (pilot: solidus) | cloning, CCI, co-change |
| python3 | 3.9.4 | 2026-07-17 (pilot: solidus) | aggregation, analysis, validation; pilot graph/CCI scripts |
| python3 (wagtail pilot) | 3.13.0 (Homebrew) | 2026-07-17 (pilot: wagtail) | grimp graph, CCI scripts (grimp 3.15 requires >= 3.11 features; VERSION DIVERGENCE with solidus pilot, unify in real run) |
| matplotlib | (pin at first figure) | | figures (loads scripts/ieee-access.mplstyle) |
| cloc or tokei | cloc 2.06 (via npx --yes cloc) | 2026-07-17 (pilot: solidus) | LOC size gates |
| cloc (wagtail pilot) | cloc 2.10 (Homebrew) | 2026-07-17 (pilot: wagtail) | LOC; VERSION DIVERGENCE with solidus pilot, unify in real run |
| dependency-cruiser | (pin at first use) | | TS/JS import graphs |
| madge | (pin at first use) | | TS/JS fallback |
| grimp / import-linter | grimp 3.15 / import-linter 2.13 | 2026-07-17 (pilot: wagtail) | Python import graphs |
| pydeps | (pin at first use) | | Python fallback |
| packwerk / packs | not used (solidus has no packwerk; constant scan via scripts/solidus_graph.py) | 2026-07-17 | Ruby boundary graphs |
| deptrac | (pin at first use) | | PHP graphs |
| jdeps (JDK) | (pin at first use) | | JVM graphs |
| go | (pin at first use) | | Go graphs |
| networkx | 3.6.1 | 2026-07-17 (pilot) | graph metrics (SCC, modularity) |
| ripgrep | 14.1.1 | 2026-07-17 (pilot) | string-reference channel counts, adoption greps |
