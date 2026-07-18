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

## Phase 3 full evaluation additions (2026-07-18, jvm-modularity-evaluator)

### Declared graph: two layers, compared

1. **Gradle layer (violation baseline, per repos.json ground truth)**: production
   configurations (api, implementation, compileOnly, runtimeOnly) of every
   build.gradle inside a module directory (nested subprojects fold into the
   top-level module; qa/, examples/, src/ paths skipped), plus two implicit
   idioms parsed from the build logic itself:
   - root build.gradle line 317 injects `compileOnly project(':server')` into
     every project applying BaseInternalPluginBuildPlugin: all 139 in-tree
     esplugin modules get an implicit declared edge to server (98 of them had
     no explicit server dependency);
   - `esplugin { extendedPlugins = [...] }` resolved through esplugin names
     (e.g., 'x-pack-core' -> xpack:core): 123 guarded SPI/classloader
     extension edges, counted as declared-guarded.
   Result: 465 direct declared edges (data/raw/elasticsearch/declared.json).
2. **JPMS layer**: 103 production module-info.java descriptors resolve into map
   modules; `requires` clauses yield 366 edges, of which 205 coincide with the
   Gradle direct layer and 161 are JPMS-only. The JPMS-only edges are almost
   all module -> libs:* (libs:core, libs:x-content, libs:logging): the Gradle
   build supplies these transitively through server's `api` dependencies, so
   the finer-grained JPMS layer declares what the coarser Gradle layer leaks.
   The JPMS layer is the stricter of the two declaration systems and is
   compiler-enforced for the 103 covered descriptors.

### Violation interpretation (Enforcement Gap)

Actual graph: 660 module edges from 77,421 cross-module import sites (16,760
production Java files; src/main/java plus checked-in src/main/generated*).
Violations vs the DIRECT Gradle declared graph: 278 (rate 0.42). But 275 of
the 278 lie inside the declared graph's transitive closure: they are imports
of shared libs that Gradle legitimately places on the compile classpath via
`api` transitivity (top targets: libs:core 111, libs:x-content 88,
libs:logging 36). Only 3 edges are outside even the transitive closure
(libs:native -> libs:foreign-library, server -> libs:foreign-library: both
declared in the JPMS layer; xpack:ml -> modules:lang-mustache). The measured
Enforcement Gap is therefore a transitive-leak gap, not a rogue-dependency
gap. `guarded_violations` = 132 = violation edges that ARE declared in the
JPMS layer (compiler-checked there, undeclared in Gradle-direct).

### Public surface and adapters

- api_boundary_ratio uses the JPMS `exports` convention: 96.4% of
  cross-module sites target JPMS-covered modules; ratio 0.9906 (qualified
  `exports ... to` honored against the importer's JPMS module name). The
  largest non-public residue is xpack:esql's datasources SPI packages.
- complexity_concentration uses public top-level type counts per module as
  the uniform surface proxy (JPMS exports cover only 103 descriptors, x-pack
  largely unmodularized). Adapter delta: server's 4,440 public types vs
  average 82.5 gives 53.8; with JPMS exported-package counts instead the
  concentration is of the same order (server dominates either way).
- contract_stability from JPMS `exports` clauses between v9.3.0 and v9.4.0
  (two latest repo-global minors at the pinned SHA): 776/782 retained =
  0.9923.

### Split packages and ambiguity

3 split packages (a package name spanning >1 module) detected; 0 ambiguous
import sites actually skipped (FQCN-level resolution disambiguated them all).
0 duplicate FQCNs.

### Sampling (near-giant rule, criteria logged)

182 modules / 2.21M LOC sit just under the giant thresholds (>200 modules or
>3M LOC). Full-graph metrics (declared, actual, degrees, cycles, Newman Q,
surfaces, CCI) are computed on ALL 182 modules (scripted, cheap). Per-module
qualitative deep analysis (guarded-edge audit, ISI context reading) is
limited to 10 most central + 10 random modules, seed 20260718:
- central (fan_in+fan_out): server, libs:core, libs:x-content, xpack:core,
  libs:logging, xpack:esql, modules:lang-painless, libs:logstash-bridge,
  libs:cli, libs:cli-terminal
- random: libs:lz4, libs:plugin-analysis-api, libs:plugin-api,
  modules:percolator, plugins:discovery-azure-classic, xpack:analytics,
  xpack:ccr, xpack:downsample, xpack:ent-search, xpack:redact

### Invisible channels (counted, never merged into edges)

meta_inf_services 95, named_writeable_registry_entries 914,
named_xcontent_registry_entries 232, class_forname 30, serviceloader_load 15,
esplugin_extended_plugins 123. The NamedWriteable/NamedXContent registries
are the dominant runtime wiring channel (plugin-contributed serialization
entries resolved by string name at runtime); plugin classloader isolation
plus extendedPlugins is the SPI channel. None of these counts were added to
the import graph.

### God-module gate note

fan_in median is 0.0 (most of the 182 modules are leaves nobody imports), so
the fan-in clause of the god-module rule is degenerate at 3x-median = 0 and
was not applied; the reported god modules (server, xpack:esql, xpack:ml,
xpack:sql, libs:logstash-bridge) come from the fan-out clause
(median fan-out 3, threshold > 9).
