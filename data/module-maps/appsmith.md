# Module map: appsmithorg/appsmith

- Clone URL: https://github.com/appsmithorg/appsmith.git
- Pinned SHA: 098e53694ee104fa3d7e38f78898d6b69bf0145e
- Clone date: 2026-07-17
- Group: B (large production app, modularity claim to verify)
- Ecosystem: jvm (Spring Boot 3 reactive backend, Maven multi-module) with a large
  TypeScript React client and a Node RTS inside the same deployable (scope decision
  below)
- Frozen at screening (Phase 2). Machine-readable twin: data/module-maps/appsmith.json

## Chosen method

`explicit-config` (playbook §2 first priority). The boundary artifact is the Maven
multi-module build: `app/server/pom.xml` declares five modules
(`reactive-caching`, `appsmith-interfaces`, `appsmith-plugins`, `appsmith-server`,
`appsmith-git`), and the `appsmith-plugins` aggregator pom declares 25 leaf plugin
modules (one per datasource/AI integration). Leaf Maven modules are the named
modules: 29 total (the `appsmith-plugins` aggregator is a parent pom with no code
and is not counted). Inter-module `<dependency>` elements on the project's own
groupId form a declared dependency graph (Study B input, not computed at
screening): e.g. `appsmith-server` depends on `appsmith-git`, `interfaces`,
`reactiveCaching`; plugin modules depend on `interfaces`.

The plugin modules are additionally runtime-loaded through PF4J
(`org.pf4j` `@Extension` in each plugin, e.g.
`app/server/appsmith-plugins/postgresPlugin/src/main/java/com/external/plugins/PostgresPlugin.java`;
host wiring in
`app/server/appsmith-server/src/main/java/com/appsmith/server/configurations/PluginConfiguration.java`),
so the plugin boundary is both a compile-time (Maven) and a runtime (classloader)
boundary.

No dedicated boundary checker exists: no ArchUnit, no Spring Modulith (grep over
all server poms), no packwerk-analogue. Client-side, the only structural check is a
dpdm cyclic-dependency ratchet (`.github/workflows/ci-client-cyclic-deps-check.yml`),
which is a cycle budget, not a boundary rule; the custom
`app/client/packages/eslint-plugin` rules are style/bundle-size rules.

## Module list (name -> path globs, main-source .java file counts at SHA)

| Module | Role | .java files (src/main) |
|---|---|---|
| appsmith-server | Spring Boot host application (all domain services) | 1250 |
| appsmith-interfaces | shared contracts: models, DTOs, plugin SPI (`com.appsmith.external`) | 241 |
| appsmith-git | git-sync subsystem | 25 |
| reactive-caching | caching infrastructure | 10 |
| googleSheetsPlugin / appsmithAiPlugin | largest plugins | 29 each |
| openAiPlugin | | 23 |
| mongoPlugin | | 18 |
| anthropicPlugin | | 14 |
| mysqlPlugin | | 11 |
| googleAiPlugin | | 10 |
| amazons3Plugin / graphqlPlugin | | 9 each |
| snowflakePlugin | | 8 |
| postgresPlugin | | 7 |
| oraclePlugin / mssqlPlugin / firestorePlugin / arangoDBPlugin | | 6 each |
| redisPlugin / saasPlugin | | 5 each |
| elasticSearchPlugin / redshiftPlugin | | 4 each |
| restApiPlugin / dynamoPlugin / smtpPlugin / databricksPlugin | | 3 each |
| jsPlugin / awsLambdaPlugin | | 1 each |

- Named modules: 29. Residual: none (every server source file lives in a Maven
  module); **module_map_coverage = 1.0** over the mapped (server) scope,
  1749 main-source Java files.
- Granularity finding (frozen at screening, will shape Study B reading):
  `appsmith-server` holds 1250/1749 = 71% of main-source Java files (98.8k of
  119.0k raw Java lines). The Maven partition is real and enforced, but it is a
  host-plus-plugins topology, not an even domain partition. Inside
  `appsmith-server`, `com.appsmith.server.*` is package-by-feature
  (applications, artifacts, datasources, git, themes, widgets, newactions,
  newpages, jslibs, onload, refactors, ...): a candidate secondary partition for a
  Phase 3 sensitivity view, NOT part of the frozen map (no declared boundaries at
  that level).

## Scope decisions and exclusions (canonical list, reused by LOC, graph, CCI)

- `app/client/**` — the React SPA (TypeScript, ~503k LOC) and the Yarn workspace
  packages (`ast`, `design-system`, `dsl`, `eslint-plugin`, `icons`, `rts`,
  `storybook`, `utils`). Frontend application code inside the deployable: counts
  toward loc_application, but is scoped OUT of the module graph (cross-language
  resolution against a Maven module map is not meaningful; the workspace packages
  are infrastructure/design-system packages, not domain modules). Logged scope
  decision per protocol. The Node RTS (`app/client/packages/rts`) ships in the
  same container and is likewise out of the graph scope.
- `node_modules`, `build/`, `dist/`, `target/` — vendored/generated.
- `app/client/cypress/` (366 MB), `app/client/playwright/`, `__tests__/`,
  `__mocks__/`, `mockResponses/`, `*.test.*`, `*.spec.*`, `*.stories.*` — tests
  and fixtures, excluded from loc_application and from the graph.
- Server test policy: `app/server/*/src/test/**` is excluded from loc_application
  and from the graph, but src/test lives inside each Maven module's glob and
  COUNTS as module files for CCI (module-owned test co-change is co-change, per
  protocol). The .json exclude list therefore does NOT list src/test; the LOC
  size-gate run excluded it explicitly (see commands.sh).
- `static/` (25 MB images), `deploy/`, `scripts/`, `contributions/`, `.github/`,
  `app/server/mongo-seed/`, root docs — ops/assets, out of all scopes.
- Data languages (JSON, YAML, Markdown, SVG, Text) excluded from loc_application
  by language filter.

## Known invisible channels (to quantify in Phase 3, named here)

- PF4J runtime plugin loading + Spring DI (`@Autowired` by interface): the host
  references plugins through the `com.appsmith.external.plugins.PluginExecutor`
  SPI in appsmith-interfaces; concrete plugin classes are resolved by classloader
  at runtime, invisible to import scans of the host.
- Plugin identity by database string: `Plugin` documents in MongoDB carry
  `packageName` strings (e.g. `postgres-plugin`) that select the PF4J plugin at
  runtime; string-reference channel.
- CE/EE overlay: `ce/` sub-packages throughout `appsmith-server`,
  `appsmith-interfaces`, `appsmith-git` (and `src/ce` / `src/ee` in the client)
  are extension points overridden in the separate private EE repo; the measured
  system is CE only.
- Reflection (`Class.forName`), Spring `@Value`/configuration wiring,
  `META-INF/services` (none found in server main resources at screening depth).

## Guarded-edge annotations

None recorded at screening (Phase 3 concern).

## Bot / service-account authors (Amendment 2 audit)

24-month author census (`git log --no-merges --since=2024-07-17`): the standard
pattern catches all three automation accounts; no service accounts outside the
pattern were found.

- `dependabot[bot] <49699333+dependabot[bot]@users.noreply.github.com>`
- `appsmith-smithes[bot] <297278169+appsmith-smithes[bot]@users.noreply.github.com>`
- `devin-ai-integration[bot] <158243242+devin-ai-integration[bot]@users.noreply.github.com>`

34 of 2306 non-merge commits in the window are bot-authored; 2272 remain.

## Merge convention

Squash-dominant: 200/200 of the most recent non-merge commit subjects end in a
`(#NNNN)` PR suffix; only 71 merge commits vs 2306 non-merge in 24 months, and the
merges are feature-branch sync merges (`Merge branch 'release' of ... into feat/...`),
not PR integration merges. Classified: `squash`.
