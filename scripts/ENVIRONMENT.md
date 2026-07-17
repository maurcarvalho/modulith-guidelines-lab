# Pinned Tool Versions

Versions used to produce the published numbers. Update this file the moment a tool is
first used or upgraded; the reproduction target is SHA + commands.sh + this file.

**Unified toolchain (Phase 1 onward, decided after the pilot's version divergence):**
one toolchain for every measurement. Interpreter: python3.13 for all graph/CCI
scripts (`python3.13` binary; grimp needs >= 3.11). Agents MUST use these pins and
record any newly installed per-ecosystem tool here on first use.

| Tool | Version | Pinned on | Used for |
|---|---|---|---|
| git | 2.50.1 (Apple Git-155) | 2026-07-17 (unified) | cloning, CCI, co-change |
| python3.13 | 3.13.0 (Homebrew) | 2026-07-17 (unified) | all graph/CCI/aggregation scripts |
| cloc | 2.10 (Homebrew) | 2026-07-17 (unified) | LOC (with --fullpath --not-match-d) |
| ripgrep (rg) | 14.1.1 | 2026-07-17 (unified) | reference scans, channel counts, adoption greps |
| grimp / import-linter | grimp 3.15 / import-linter 2.13 | 2026-07-17 (pilot: wagtail) | Python import graphs |
| networkx | 3.6.1 | 2026-07-17 (pilot) | graph metrics (SCC, modularity) |
| matplotlib | (pin at first figure) | | figures (loads scripts/ieee-access.mplstyle) |
| dependency-cruiser | (pin at first use) | | TS/JS import graphs |
| madge | (pin at first use) | | TS/JS fallback |
| pydeps | (pin at first use) | | Python fallback |
| packwerk / packs | (pin at first use) | | Ruby boundary graphs (constant-scan fallback: scripts/solidus_graph.py pattern) |
| deptrac | (pin at first use) | | PHP graphs |
| jdeps (JDK) / dotnet SDK | (pin at first use) | | JVM graphs / .NET architecture tests |
| go | (pin at first use) | | Go graphs |
