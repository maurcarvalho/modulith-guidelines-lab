# Module map: apache/ofbiz-framework

- Clone URL: https://github.com/apache/ofbiz-framework.git
- Pinned SHA: 2bc6eefafc91857d2de72c968e1b197790f5451d
- Clone date: 2026-07-17
- Group: B (20-year-old Apache ERP platform with an explicit in-house component architecture)
- Ecosystem: jvm (Java + Groovy + OFBiz XML DSLs, single Gradle build)
- Frozen at screening (Phase 2). Machine-readable twin: data/module-maps/ofbiz-framework.json

## Chosen method

`explicit-config` (playbook §2 first priority). The boundary artifact is OFBiz's own
component system: one `ofbiz-component.xml` descriptor per component directory,
declaring identity (`name`), classpath entries, entity resources (entitydef),
service resources (servicedef), and webapps. 32 real descriptors exist at the pinned
SHA (12 under applications/, 14 under framework/, 6 under themes/); 3 additional
descriptor files are NOT components and are excluded from the count:
`framework/base/src/test/resources/.../testsdata/**` (2 test fixtures) and
`framework/resources/templates/ofbiz-component.xml` (a scaffolding template).
This matches the roster ground-truth claim ("ofbiz-component.xml per component"):
ground truth FOUND.

Load order is declared centrally in `applications/component-load.xml` and
`framework/component-load.xml` (themes are auto-discovered). IMPORTANT for Study B:
at this HEAD no descriptor contains a `<depends-on>` element (grep across all 32
descriptors = 0 hits); the component-load files declare an ordered load SEQUENCE,
not a dependency graph. Whether the load order can serve as a (transitively
permissive) declared graph is a Phase 3 decision; screening records the fact only.

## Named modules: 32

Names are the component directory names, which equal the descriptor `name`
attributes. Path globs in the JSON twin are `<parent>/<name>/**`.

- applications (12, the domain modules): accounting, commonext, content, datamodel,
  humanres, manufacturing, marketing, order, party, product, securityext, workeffort
- framework (14, platform components with the same descriptor mechanism): base,
  catalina, common, datafile, entity, entityext, minilang, rest-api, security,
  service, testtools, webapp, webtools, widget
- themes (6, UI theme components): bluelight, common-theme, flatgrey, helveticus,
  rainbowstone, tomahawk

The 12 applications/* components comfortably satisfy the >= 3 named DOMAIN modules
gate (accounting, order, party, product, manufacturing, humanres, marketing,
content, workeffort are all domain-oriented partitions, not layers).

Composition note: themes/common-theme is the largest component by file count (1,437
files, mostly JS/CSS/FTL assets); applications/datamodel is entitydef XML plus seed
data only (no Java). Neither skews the domain-module count.

## Exclusions (canonical list, JSON twin `exclude`)

Vendored / generated / non-source, excluded from ALL downstream computations:

- `runtime/**` (runtime working data, not source)
- `docs/**`, `lib/**`, `gradle/**`, `spotbugs/**`, `docker/**`, `.github/**`

Tests policy: component-owned tests (`*/src/test/**`, `*/testdef/**`) are NOT in the
canonical exclude list because they count as module files for the CCI (protocol
step 7). They ARE excluded from `loc_application` (LOC-scope-only filter, below).

LOC-scope-only filters (applied on top of the canonical list for the size gate, per
protocol step 2; logged here, not in the JSON exclude):

- tests: `*/src/test/**`, `*/testdef/**`
- i18n data: files matching `(UiLabels|Labels)\.xml$` (OFBiz label bundles)
- data fixtures: any `data/` directory (seed/demo XML)
- data-asset languages dropped from the sum: SVG, JSON, YAML, Markdown, AsciiDoc,
  Properties, shell/batch, Dockerfile, make, HTML stubs, Ruby/Clojure snippets
- `buildSrc/**` (Gradle build plumbing, not application code)

loc_application = 568,872 = Java 239,785 + XML 191,569 (entitydef/servicedef/widget
screens/forms/controller DSL: executable application definitions, NOT data; data XML
sits in the excluded `data/` dirs and label files) + Freemarker 54,226 + Groovy
40,079 + CSS 16,068 + XSD 12,659 + JavaScript 9,555 + LESS 3,112 + SQL 1,381 +
JSP 438. Scope decision logged: counting the OFBiz XML DSL as application code is
deliberate (screens, services, and entities are defined in it); the strict
compiled-language view (Java+Groovy = 279,864) also clears the 50k gate.

loc_total = 863,997 (repo minus `runtime/`, `lib/`, `gradle/`, `.git`).

## Residual module and coverage

Residual `root` (marked residual in the JSON, does not count toward the named
minimum): root-level build files (build.gradle, common.gradle, settings.gradle,
Dockerfile, VERSION, etc.), `config/**` (instance configuration), `buildSrc/**`,
`framework/start/**` (bootstrap launcher, Java but no descriptor),
`framework/resources/**` (scaffolding templates), the two component-load.xml files,
and `themes/docs`/`themes/README.adoc`.

module_map_coverage = 6,251 / 6,332 mapped files in named components = 0.987
(git ls-files minus canonical excludes; residual holds 81 files).

## Guarded-edge annotations

None recorded at screening (no `<depends-on>` edges exist to guard; conditional
component loading via `depends-on`/`enabled` attributes was not observed at HEAD).

## Boundary enforcement observed (Study A stratification facts)

- boundary_decl = `manifest` (ofbiz-component.xml per component).
- boundary_enforcement = `none`: build.gradle merges every active component's
  `src/main/java` and `src/main/groovy` into ONE Gradle sourceSet
  (`getDirectoryInActiveComponentsIfExists`, build.gradle lines 286-313), so all
  components compile on a single classpath with no inter-component visibility rule;
  no ArchUnit anywhere (grep = 0); component-load.xml only sequences startup.
- boundary_ci_blocking = null (no enforcement to block; .github/workflows/gradle.yml
  runs `./gradlew check javadoc`, which is checkstyle/spotbugs code quality, not
  boundary checking).

## Adapter deltas from the paper's metric definitions

None at screening. Phase 3 note: OFBiz's dominant coupling channels are string-based
and invisible to a Java import graph: service invocations by name
(`dispatcher.runSync("serviceName", ...)` and `<service ... location= invoke=>`),
entity access by name (`delegator.findOne("EntityName", ...)`), screen/form widget
includes by `component://` location URLs, and controller.xml request mappings. These
must be counted in `string_reference_channels`; the Java/Groovy import graph alone
will understate inter-component coupling.

## Bot / service-account audit (Amendment 2)

Author scan over the last 24 months (top-100 + bot-pattern grep): only
`dependabot[bot]` (106 commits). No Apache service accounts (no svn-sync or
jenkins/buildbot authors in the window). Merge convention: 0 merge commits in the
24-month window; 198/714 human commits carry a squash `(#NNNN)` suffix, the rest are
direct trunk commits by committers -> classified `mixed`.

## Phase 3 addendum (full evaluation, 2026-07-18): measurement decisions

The frozen map above is unchanged. Decisions taken at evaluation time:

- **Declared graph**: confirmed n/c `no-declared-graph`. The 32 descriptors carry
  identity only (zero `<depends-on>` at HEAD); the component-load.xml SEQUENCE is
  recorded as a separate permissive variant in metrics.json
  (`declared_load_order_variant`: 24 of 159 actual import edges invert the load
  order), never as edges_declared.
- **Graph vertex set**: import-graph metrics cover the 26 modules with JVM source
  (25 named + residual root); datamodel and the 6 themes have no Java/Groovy and
  are invisible to this channel. dependency_attraction is reported on both
  denominators (25/26 = 0.9615 headline; 25/32 = 0.7813 variant).
- **Channel merging rule**: string channels (service names, entity names,
  component:// URLs, controller events) are counted and resolved through the
  servicedef/entitydef registries but NEVER merged into edges_actual. The ISI
  sampling frame is the union of import sites and resolved channel sites
  (decision and rationale logged in data/raw/ofbiz-framework/isi-sample.md).
- **Guarded-edge annotations**: none; with no declared edges there is nothing to
  guard, and no `enabled="false"`/conditional component loading is present at HEAD.
