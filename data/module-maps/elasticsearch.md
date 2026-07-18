# Module map: elastic/elasticsearch

- Repo: elastic/elasticsearch
- Clone URL: https://github.com/elastic/elasticsearch.git
- Pinned SHA: 1ced785cfb634fcaa70eaf653b82b380a70fd837
- Clone date: 2026-07-17
- Evaluator agent: jvm-modularity-evaluator (Phase 2 screening, group A)
- Protocol state: lab tree at screening time (EVALUATION-PROTOCOL.md + MEASUREMENT_PLAYBOOK.md as of 2026-07-17)
- Frozen at screening (blind rule respected: no Study B metric computed; no
  dependency graph, no co-change, no ISI)

## Chosen method

Explicit boundary config (playbook §2 priority 1), realized by the build
system: Elasticsearch is a Gradle multi-project build whose subprojects are
enumerated mechanically by `settings.gradle` (`addSubProjects` over `libs/`,
`modules/`, `plugins/`, `x-pack/`, lines 161-168). Each unit carries its own
`build.gradle` with declared inter-project dependencies, and shipped
modules/plugins additionally carry an `esplugin { name/description/classname }`
descriptor (generated into `plugin-descriptor.properties`). 115
`module-info.java` JPMS descriptors under production `src/main` add a second,
compiler-enforced declaration layer (requires/exports) for server and libs.
This matches the repos.json ground-truth claim ("modules/*, plugins/*,
per-module build.gradle").

The map is derived MECHANICALLY, not hand-enumerated: a named module is any
directory with its own `build.gradle` directly under the seven production
scopes below, plus `server`. Command sequence in
`data/raw/elasticsearch/commands.sh`.

## Module list (182 named modules; full list in elasticsearch.json)

| Scope | Prefix | Count | Character |
|---|---|---|---|
| `server/` | `server` | 1 | core engine (single Gradle project) |
| `libs/*` | `libs:` | 32 | shared infrastructure libraries (core, x-content, grok, ssl-config, entitlement, ...) |
| `modules/*` | `modules:` | 33 | bundled feature modules, always shipped in the distribution (data-streams, aggregations, ingest-*, lang-painless, reindex, transport-netty4, repository-{s3,gcs,azure}, ...) |
| `plugins/*` | `plugins:` | 15 | optional installable plugins in-tree (analysis-*, discovery-*, mapper-*, repository-hdfs, store-smb); `plugins/examples` excluded |
| `x-pack/plugin/*` | `xpack:` | 91 | X-Pack feature modules bundled in the default distribution (security, ml, esql + esql-datasource-*, sql, ccr, ilm, ...) |
| `x-pack/libs/*` | `xpack-libs:` | 1 | es-opensaml-security-api |
| `distribution/tools/*` | `tools:` | 9 | CLI tools shipped inside the distribution (server-cli, plugin-cli, keystore-cli, ...) |

The >= 3 named DOMAIN modules gate is satisfied overwhelmingly: the 33
bundled modules and 91 x-pack plugins are domain-oriented feature units.

Nested Gradle subprojects inside a unit (e.g. `x-pack/plugin/esql/compute`,
`x-pack/plugin/core`, `libs/native/native-libraries`; 148 nested
`build.gradle` under `x-pack/plugin/*`, 13 under `libs/*`, 12 under
`modules/*`, mostly `qa/` test harnesses) FOLD INTO their top-level unit:
module = top-level unit directory. Logged as a granularity decision; the
Study B graph stage may sub-split esql if warranted, but the frozen map is
the top-level unit.

## Residual module

None (`residual: null`). Every file inside the mapped production scope
belongs to exactly one named module by construction (the scopes are disjoint
directory trees). `module_map_coverage` over the deployable scope = 1.0.

Transparency figure: 17,019 of 18,351 repo-wide `src/main` Java files (92.7%)
fall inside named modules. The remaining 7.3% is code explicitly excluded as
NOT part of the single deployable: `client/*` (separately published REST
client jars), `test/*` (published test framework artifacts), `benchmarks/`,
`qa/` fixtures, `distribution/` packaging (non-tools), `build-tools*`,
`x-pack/license-tools` (separate CLI zip), and
`x-pack/extras/plugins/microsoft-graph-authz` (optional extra outside the
default distribution). These are out-of-scope, not residual application code.

## Exclusions (one canonical list, in elasticsearch.json `exclude`)

- Tests: `**/src/test/**`, `**/src/internalClusterTest/**`,
  `**/src/javaRestTest/**`, `**/src/yamlRestTest/**`,
  `**/src/yamlRestCompatTest/**`, `**/src/javaRestCompatTest/**`,
  `**/src/testFixtures/**`, module-owned `**/qa/**` harnesses. Policy:
  excluded from map scope (LOC, graph) at screening; the CCI stage will
  re-include module-owned test files per protocol step 7 (test co-change is
  co-change).
- Non-deployable code: `client/**`, `test/**` (test framework),
  `benchmarks/**`, `qa/**`, `x-pack/qa/**`, `x-pack/test/**`,
  `x-pack/license-tools/**`, `x-pack/extras/**`, `x-pack/rest-resources-zip/**`,
  `plugins/examples/**`, `x-pack/plugin/src/**` (yaml-rest-test resources at
  the aggregate level).
- Build machinery: `build-conventions/**`, `build-tools/**`,
  `build-tools-internal/**`, `gradle/**`, `dev-tools/**`, `**/build/**`
  (generated), `**/.gradle/**`.
- Packaging: `distribution/archives/**`, `distribution/bwc/**`,
  `distribution/docker/**`, `distribution/packages/**`, `distribution/src/**`
  (distribution/tools/* stays IN as shipped modules).
- Docs/data: `docs/**`, `rest-api-spec/**` (YAML API specs), `licenses/**`.

## Scope decisions

- loc_application = code languages only over `src/main` of the mapped scopes
  (cloc 2.10, `--fullpath --match-d '/src/main/'`): Java 2,198,386;
  StringTemplate `.st` codegen templates (cloc labels them Smalltalk) 9,821;
  ANTLR grammars 2,546; XSD 1,499; SQL 285; Protocol Buffers 31; shell/batch
  65 = **2,212,673**. CSV (253,047: ESQL test/spec data shipped under
  src/main resources), JSON, YAML, Properties, TOML, Markdown, Text are
  data/config, excluded from the sum.
- loc_total = 5,996,061 (cloc `--git HEAD`, whole tree, all languages; no
  vendored directories are committed).
- License: AGPL-3.0 / Elastic-2.0 / SSPL-1.0 triple license at the pinned
  SHA (LICENSE.txt); source analysis permitted, no license gate issue.
- The measured system is the default distribution: server + libs + bundled
  modules/* + x-pack plugins + shipped CLI tools; optional in-tree plugins
  (`plugins/*`) are part of the platform codebase and stay in the map.

## Monolith-criterion judgment (gate c, logged reasoning)

Elasticsearch is a distributed search/analytics engine, but the unit of
deployment is ONE artifact: `distribution/archives/build.gradle` assembles a
single tar/zip per OS/arch containing the server, all libs, every bundled
module (`project(':modules').subprojects.each` at distribution/build.gradle
line 179, x-pack modules bundled at line 229) and the shipped CLI tools;
every cluster node runs this same artifact as a single JVM process. This is
the database-server pattern (one program, replicated), NOT the
orchestrator pattern of the kubernetes exclusion precedent (multiple distinct
binaries/services shipped from one repo). Client libraries (`client/*`) are
separately published jars and are excluded from scope without breaking the
criterion. Verdict: PASSES the monolith criterion.

## Guarded-edge annotations (for the later Study B stage)

- `esplugin { extendedPlugins = [...] }` declares optional/extension plugin
  relationships (SPI extension points); annotate as the guarded-edge idiom
  when the graph is extracted.
- Gradle `compileOnly` dependencies between projects are compile-visible but
  not runtime-bundled; annotate separately from `api`/`implementation`.
- Known invisible channels to quantify at Study B: `META-INF/services/*`
  ServiceLoader SPI files, NamedWriteable/NamedXContent registries, plugin
  classloader isolation with `Class.forName` reflection, Gradle
  `testArtifact` cross-project test fixtures.

## Bot/service accounts (Amendment 2 audit, 24-month window)

- `elasticsearchmachine <58790826+elasticsearchmachine@users.noreply.github.com>` (4,365 commits: backport/auto service account)
- `elasticsearchmachine <infra-root+elasticsearchmachine@elastic.co>` (330 commits, same account, second email)
- `elastic-renovate-prod[bot]` (65), `elastic-vault-github-plugin-prod[bot]` (21), `github-actions[bot]` (5)
