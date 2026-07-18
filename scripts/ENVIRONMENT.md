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
| dependency-cruiser | 18.1.0 (npm, workdir-local install with typescript 5.8.2) | 2026-07-18 (vendure) | TS/JS import graphs (modular-monolith-nodejs eval earlier used 16.10.4 via npx cache; version recorded in its metrics.json) |
| Apache Maven | 3.9.16 (tarball from dlcdn.apache.org, temp-dir install) | 2026-07-17 (spring-modulith-with-ddd) | executing Spring Modulith verify()/Documenter tests |
| OpenJDK | 25.0.1 (Homebrew) | 2026-07-17 (spring-modulith-with-ddd) | JVM for Maven test runs |
| Spring Modulith | 2.0.5 (repo-pinned via pom.xml BOM) | 2026-07-17 (spring-modulith-with-ddd) | ground-truth verification + framework-resolved module graph |
| madge | (pin at first use) | | TS/JS fallback |
| pydeps | (pin at first use) | | Python fallback |
| packwerk / packs | (pin at first use) | | Ruby boundary graphs (constant-scan fallback: scripts/solidus_graph.py pattern) |
| deptrac | (pin at first use) | | PHP graphs |
| jdeps (JDK) / dotnet SDK | (pin at first use) | | JVM graphs / .NET architecture tests |
| dotnet SDK | NOT AVAILABLE on measurement machine | 2026-07-17 (modular-monolith-with-ddd) | .NET arch tests recorded present-but-not-executed (tooling-failed: no-dotnet-sdk) |
| go | (pin at first use) | | Go graphs |

**Deviation (booking-modular-monolith, 2026-07-17):** python3 3.9.4 (pyenv) used instead of the python3.13 pin; all three per-repo scripts (graph.py, cci.py, surface_q.py under data/raw/booking-modular-monolith/) are stdlib-only and version-insensitive. dotnet SDK not installed on the measurement host (repo has no architecture tests to run; declared graph parsed from csproj directly).

**Deviation (abp, 2026-07-17):** python3 3.9.4 (pyenv) used instead of the python3.13 pin; scripts/csproj_graph.py, scripts/abp_dependson.py, scripts/cci.py, scripts/abp_using_sites.py are stdlib-only and version-insensitive. dotnet SDK not available (abp has no NetArchTest/ArchUnitNET tests to execute; declared graph parsed from [DependsOn] attributes and csproj ProjectReferences directly). Blobless-clone quirk: `git log --name-only` required `-c core.commitGraph=false --no-renames` to avoid promisor fetch failures.
**Deviation (calcom screening, 2026-07-17):** python3 3.9.4 (pyenv) used instead of the python3.13 pin for module-map generation and coverage counting (stdlib-only: json/os/glob/fnmatch; version-insensitive). git 2.50.1, cloc 2.10 per pins. Screening only: no graph/CCI tooling invoked.
**Deviation (twenty screening, 2026-07-17):** python3 3.9.4 used for module-map generation and coverage counting (stdlib-only: os/json; version-insensitive). git 2.50.1, cloc 2.10 per pins. Screening only: no graph/CCI tooling invoked.
**Deviation (odoo screening, 2026-07-17):** python3 3.9.4 (pyenv) used instead of the python3.13 pin for manifest parsing and module-map/coverage generation (stdlib-only: ast/json/os/re/subprocess; version-insensitive). git 2.50.1, cloc 2.10 per pins. Screening only: no graph/CCI tooling invoked.
**Deviation (shopware screening, 2026-07-17):** python3 3.9.4 (pyenv) used instead of the python3.13 pin for module-map coverage counting (stdlib-only: os/re/collections; version-insensitive). git 2.50.1, cloc 2.10 per pins. Screening only: no graph/CCI tooling invoked.
**Deviation (nextcloud screening, 2026-07-17):** python3 3.9.4 used for cloc-JSON summarization and module-map JSON generation (stdlib-only: json/os; version-insensitive). git 2.50.1, cloc 2.10 per pins. Screening only: no graph/CCI tooling invoked.
**Deviation (dolibarr screening, 2026-07-17):** python3 3.9.4 used for module-map generation and coverage counting (stdlib-only: os/re/json; version-insensitive). git 2.50.1, cloc 2.10 per pins. Screening only: no graph/CCI tooling invoked.
**Deviation (moodle screening, 2026-07-17):** python3 3.9.4 (pyenv) used for vendored-list extraction (xml.etree), module-map generation, and coverage counting (stdlib-only; version-insensitive). git 2.50.1, cloc 2.10 per pins (list-file method instead of --not-match-d: 124 vendored locations from thirdpartylibs.xml made a single regex impractical; file lists frozen in data/raw/moodle/files_{total,app}.txt). Screening only: no graph/CCI tooling invoked.
**Deviation (nopcommerce screening, 2026-07-17):** system python3 3.9.4 used instead of the python3.13 pin for cloc JSON summing only (stdlib json; version-insensitive). git 2.x, cloc 2.10 per pins. Screening only: no graph/CCI tooling invoked.
**Deviation (metabase screening, 2026-07-17):** python3 3.9.4 (pyenv) used instead of the python3.13 pin for module-map generation and reconciliation (stdlib-only: re/os/json; version-insensitive). git 2.50.1, cloc 2.10 per pins. Screening only: no graph/CCI tooling invoked.
**Deviation (liferay screening, 2026-07-17):** python3 3.9.4 (pyenv) used instead of the python3.13 pin for bnd.bnd census, module-map generation, coverage counting, and cloc-JSON summing (stdlib-only: os/re/json/glob/bisect; version-insensitive). git 2.50.1, cloc 2.10 per pins (list-file method: exclusion set spans 20+ locations, single regex impractical; lists regenerable deterministically from the git ls-files + grep pipeline recorded in data/raw/liferay/commands.sh). Clone is --depth 1 (invocation-directed: 42.5 GB full history); history and activity gates measured via GitHub API (gh 2.96.0, Link-header pagination count + 400-commit stratified sample audit), method logged in commands.sh. Screening only: no graph/CCI tooling invoked.
**Deviation (forem, 2026-07-18):** python3 3.9.4 (system) used instead of the python3.13 pin; scripts/forem_graph.py, scripts/forem_isi_sample.py, scripts/git_cci.py are stdlib-only and version-insensitive. git 2.50.1, cloc 2.10, ripgrep 14.1.1 per pins.

**Deviation (discourse, 2026-07-18):** python3 3.9.4 (system) instead of the
python3.13 pin; scripts/discourse_graph.py, scripts/discourse_channels.py,
scripts/discourse_contract_stability.py, scripts/git_cci.py are stdlib-only and
version-insensitive. git 2.50.1, cloc 2.10 (with --force-lang for .gjs/.gts,
see data/raw/discourse/commands.sh step 16), ripgrep 14.1.1 per pins.
**Deviation (canvas-lms full evaluation, 2026-07-18):** python3 3.9.4 (pyenv) used instead of the python3.13 pin; scripts/canvas_graph.py, scripts/canvas_isi_sample.py, and scripts/git_cci.py are stdlib-only and version-insensitive. git 2.50.1, cloc 2.10 per pins. Blobless clone posed no issues for `git log --name-only` on this repo.
**Deviation (gitlabhq evaluation, 2026-07-18):** python3 3.9.4 (pyenv) used instead of the python3.13 pin; scripts/gitlabhq_graph.py and scripts/gitlabhq_cci.py are stdlib-only (json/os/re/sys/collections/argparse/datetime/subprocess) and version-insensitive. git 2.50.1, cloc 2.10 per pins. gitlab.com note: during the evaluation window gitlab.com rejected expensive fetch shapes ("GitLab is currently unable to handle this request due to load") for about an hour; the CCI window clone required patient retries (commands.sh section 17).
**Deviation (vendure full evaluation, 2026-07-18):** python3 3.9.4 (pyenv) used instead of the python3.13 pin; scripts/vendure_graph.py and scripts/git_cci.py are stdlib-only (json/re/fnmatch/collections/argparse/subprocess/datetime/random/csv) and version-insensitive. node v22.9.0 with dependency-cruiser 18.1.0 + typescript 5.8.2 installed under workdir/tools (repo-relative, per anonymization rule); scripts/vendure_exports.cjs runs with NODE_PATH=workdir/tools/node_modules. git 2.50.1, cloc 2.10 per pins. Blobless clone: worktrees at v3.6.0/v3.7.0 fetched blobs on demand for the contract-stability diff.
**Deviation (documenso full evaluation, 2026-07-18):** python3 3.9.4 (pyenv) used instead of the python3.13 pin; scripts/documenso_graph.py, scripts/documenso_isi_sample.py, scripts/git_cci.py are stdlib-only and version-insensitive. dependency-cruiser 18.1.0 run from the GLOBAL npm prefix (not workdir-local as in the vendure pin row) with typescript 5.6.2 installed globally to match the repo-pinned compiler version; resolution via a workspace symlink farm + two minimal alias tsconfigs (data/raw/documenso/commands.sh steps 11-13). git 2.50.1, cloc 2.10, ripgrep 14.1.1 per pins.
**Deviation (strapi full evaluation, 2026-07-18):** python3 3.9.4 (pyenv) used instead of the python3.13 pin; scripts/strapi_graph.py, scripts/strapi_surface.py, scripts/git_cci.py, data/raw/strapi/cci_perpr.py are stdlib-only and version-insensitive. node v22.9.0 with dependency-cruiser 18.1.0 + typescript 5.9.3 installed under workdir/.depcruise-tools (repo-relative prefix; the machine-global typescript is 7.0.2, unsupported by dependency-cruiser 18). Cross-workspace imports intentionally left unresolved by depcruise (no yarn install) and resolved by scripts/strapi_graph.py against the closed set of workspace manifest names + exports/source maps. git 2.50.1, cloc 2.10 per pins. Blobless clone: sparse worktrees at v5.49.0/v5.50.0 fetched blobs on demand for the contract-stability diff.
**Deviation (kibana full evaluation, 2026-07-18):** scripts/git_cci.py received two behavior-preserving performance amendments needed at kibana scale (106k commits, 1,230-glob map): (1) the git log subprocess is now streamed line-by-line instead of fully buffered; (2) match_module memoizes per unique path. Output semantics unchanged (verified by code review; same denominator and window rules). Kibana runs used `GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.commitGraph GIT_CONFIG_VALUE_0=false` (blobless-clone quirk, as documented for abp). scripts/kibana_graph.py and scripts/kibana_sampled.py are stdlib-only python3.13 per the unified pin; BSD grep used for site enumeration (rg unavailable as a real binary in the harness shell).
**Deviation (backstage evaluation, 2026-07-18):** python3 3.9.4 (pyenv) used instead of the python3.13 pin; scripts/backstage_graph.py, scripts/backstage_metrics.py, and scripts/git_cci.py are stdlib-only and version-insensitive. dependency-cruiser NOT used for the graph: backstage cross-package imports are bare workspace package specifiers (no tsconfig path aliases), so a longest-package-name specifier scan resolves them exactly without the multi-GB yarn install depcruise would need; edges spot-verified (graph_precision scan-verified). git 2.50.1, cloc 2.10 per pins (screening cloc reused, same SHA).
**Deviation (ghost full evaluation, 2026-07-18):** python3 3.9.4 (pyenv) used instead of the python3.13 pin; scripts/ghost_graph.py, scripts/ghost_depcruise_collapse.py, scripts/ghost_metrics.py, scripts/ghost_contract_stability.py, scripts/ghost_cci_per_pr.py, scripts/ghost_isi_sample.py, scripts/git_cci.py are stdlib-only and version-insensitive. git 2.50.1, cloc 2.10 per pins. Node toolchain: the repo pins node ^22.23.1 + pnpm 11.13.1 (packageManager); system node v22.9.0 is below pnpm 11's floor, so a standalone node v22.23.1 (official darwin-arm64 tarball) ran pnpm 11.13.1 for `pnpm install --ignore-scripts --frozen-lockfile`; dependency-cruiser 18.0.0 came from the repo's own lockfile. Blobless clone posed no issues for `git log --name-only` or for the two release-tag worktrees (v6.52.0, v6.53.0).
**Deviation + pins (n8n full evaluation, 2026-07-18):** dependency-cruiser 18.1.0
(global npm) PINNED at first use, with typescript 5.9.3 pinned alongside it:
`npm i -g typescript` resolves to the typescript@7 native preview whose missing JS
API makes depcruise silently cruise 0 TS files; 5.9.3 restores parsing. node
22.9.0; pnpm 10.32.1 + turbo 2.9.15 via `pnpm dlx` (repo-pinned version) for the
boundaries cross-validation only. python3 3.9.4 (pyenv) used instead of the
python3.13 pin; scripts/n8n_graph.py, scripts/n8n_metrics.py,
scripts/n8n_contract_stability.py, scripts/git_cci.py are stdlib-only and
version-insensitive. git 2.50.1, cloc 2.10, ripgrep 14.1.1 per pins.
