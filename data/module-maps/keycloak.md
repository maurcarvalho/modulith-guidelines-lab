# Module map: keycloak/keycloak

- Clone URL: https://github.com/keycloak/keycloak.git
- Pinned SHA: 33695405ea86a5741dbe07f406b10a02aacb5a4b
- Clone date: 2026-07-17
- Group: B (claimed mechanism: SPI (service provider interfaces); ground truth: Maven modules + SPIs)
- Evaluator agent: JVM modularity evaluator
- Frozen at screening (Phase 2, blind: no Study B metrics computed)

## Chosen method

Explicit boundary config (playbook §2 priority 1): the Maven multi-module reactor.
The root `pom.xml` `<modules>` list declares the build modules; each module's
`pom.xml` declares its inter-module edges as `<dependency>` entries on the
`org.keycloak` groupId. This is a machine-readable declared graph maintained by the
project itself and enforced at compile time (a module can only reference classes on
its declared classpath).

The claimed mechanism (SPI) is present exactly as described in repos.json and is
LAYERED ON TOP of the Maven map rather than replacing it: the SPI contract surface
is split into dedicated Maven modules (`server-spi` = public provider interfaces,
`server-spi-private` = internal provider interfaces), and implementations register
via `META-INF/services/*` files (288 files under `*/src/main/resources/META-INF/services/`
in the mapped scope at the pinned SHA). These service registrations are declared
SPI edges and will be parsed as such in the measurement phase; they do not define
the path partition, the Maven modules do.

## Module list (name -> path globs)

19 named modules = the top-level Maven module trees of the server platform (several
are aggregator trees containing leaf artifacts; 57 leaf poms total in the mapped
scope; leaf-level splits noted below for the measurement phase).

| Module | Globs | Source files (screening count: java/ts/tsx/ftl, src/test excluded) | Leaf artifacts of note |
|---|---|---|---|
| core | core/** | 333 | single artifact (representations, JOSE, constants) |
| common | common/** | 76 | single artifact (shared util) |
| crypto | crypto/** | 34 | default, elytron, fips1402 |
| server-spi | server-spi/** | 226 | public SPI contract surface |
| server-spi-private | server-spi-private/** | 644 | internal SPI contract surface |
| saml-core-api | saml-core-api/** | 273 | SAML protocol API |
| saml-core | saml-core/** | 166 | SAML protocol impl |
| model | model/** | 869 | jpa, infinispan, storage, storage-private, storage-services |
| services | services/** | 1571 | single artifact (the server's application logic) |
| federation | federation/** | 129 | ldap, kerberos, sssd, ipatuura |
| authz | authz/** | 52 | client, policy |
| rest | rest/** | 104 | admin-ui-ext, admin-v2 |
| integration | integration/** | 190 | admin-client, client-cli (kcadm/kcreg ship in the distribution), client-registration |
| themes | themes/** | 123 | login/account/email FreeMarker themes |
| util | util/** | 4 | embedded-ldap |
| quarkus | quarkus/** | 225 | runtime, deployment, server, config-api, dist (quarkus/tests excluded) |
| scim | scim/** | 72 | SCIM extension module |
| ssf | ssf/** | 146 | Shared Signals Framework module |
| authzen | authzen/** | 12 | AuthZEN module |

Residual: none. module_map_coverage = 1.0 over the mapped scope (every file in the
19 globs, minus the canonical exclusions, belongs to exactly one named module; the
trees are disjoint top-level directories).

## Scope decisions (logged per protocol)

- **js/ workspace scoped OUT of the module graph, IN for loc_application.** The
  `js/` Maven module wraps a pnpm workspace (apps: admin-ui, account-ui,
  keycloak-server dev harness, create-keycloak-theme; libs: keycloak-admin-client,
  ui-shared). Admin and account consoles are compiled into and served by the single
  Keycloak server deployable, so their TypeScript counts toward loc_application
  (protocol step 2); the module graph is the JVM Maven graph, where js appears only
  as one opaque build module, so it is excluded from the map. Decision logged here.
- **adapters/ and operator/ excluded entirely**: separate deliverables (client-side
  SAML adapters for external app servers; Kubernetes operator image), not part of
  the single server deployable; both are profile-gated in the root pom (lines
  1646-1777), not default reactor members.
- **tests/, testsuite/, test-framework/, quarkus/tests/ excluded** (test code);
  module-owned `src/test/` trees excluded from LOC and graph but re-enter for CCI
  per protocol step 7 (co-change is co-change).
- **boms/, dependencies/ excluded**: pom-only dependency-management artifacts, no
  source.
- **docs/, distribution/, misc/ excluded**: documentation, assembly/packaging
  descriptors, and auxiliary verifier tools.
- **js/themes-vendor/ excluded**: vendored frontend assets.

Layer-vs-domain note: several modules are horizontal (core, common, util, crypto)
and two are contract tiers (server-spi, server-spi-private); this is the project's
own declared decomposition (SPI-centric kernel architecture), not an evaluator
convention. The domain-oriented partitions (federation, authz, saml-core*, scim,
ssf, authzen, themes, rest, model) exceed the 3-named minimum on their own.

## Boundary enforcement facts (stratification)

- boundary_decl: Maven multi-module reactor poms with inter-module `<dependency>`
  edges, plus `META-INF/services` SPI registrations (recorded as `other` in the
  closed enum: Maven poms are neither OSGi `manifest` nor `archunit`).
- boundary_enforcement: structural (Maven compile: cross-module references resolve
  only against declared dependencies; an undeclared reference fails the reactor
  build). No dedicated boundary checker found: no ArchUnit usage in the repo
  (rg over the tree at the pinned SHA returns none), no Spring Modulith, no
  enforcer-based import rules for module boundaries.
- boundary_ci_blocking: true. `.github/workflows/ci.yml` job `build` ("Build
  Keycloak") runs the Maven build on every PR; the final gate job aggregates all
  jobs through `./.github/actions/status-check`, so a failed build fails the
  pipeline.

## Bot / service accounts (Amendment 2 audit)

24-month window, non-merge: 6086 total commits. Pattern hits: dependabot[bot]
(869). Per-repo service accounts found by author audit and excluded: "Weblate
(bot)" (151) and "Hosted Weblate" (3), the hosted-translation service (matches
neither `[bot]` nor the standard pattern). Bot-excluded total: 5063.

## Known invisible channels (measurement phase, named not measured here)

- `META-INF/services` ServiceLoader/KeycloakSessionFactory SPI wiring (288 files):
  declared SPI edges, to be parsed, not import-visible.
- Provider lookup by string SPI id (`session.getProvider(X.class, "id")`).
- Quarkus build-time DI (CDI synthetic beans in quarkus/deployment).
- FreeMarker theme templates referencing beans by name (themes/).
- Reflection (`Class.forName`) and JPA entity discovery via persistence.xml.
- Admin/account console -> server REST API coupling (crosses the scoped-out js
  boundary).

## Measurement-phase annotations (Phase 3, 2026-07-18)

- **Graph extractor**: scripts/keycloak_graph.py (scan-verified). Two Keycloak
  adaptations beyond scripts/jvm_import_graph.py, both required by the layout:
  nested `src/main/java` roots per Maven tree, and a same-package cross-module
  scan (Keycloak splits packages such as org.keycloak.models and
  org.keycloak.services.clientpolicy across server-spi, server-spi-private,
  model, and services; Java needs no import inside a package, so imports alone
  undercount). The scan carries a JLS 7.5.1 import-shadowing guard, added after
  one verified false positive (javax.net.ssl.SSLSocketFactory shadowing the
  services-owned type of the same name in TruststoreProvider).
- **Declared-graph scope rule**: `<scope>test</scope>` pom edges are excluded
  from the main declared graph (not on the main compile classpath); 3 such
  edges recorded separately (saml-core->crypto, services->crypto, ssf->crypto,
  all via the profile property `${keycloak.crypto.artifactId}`, aliased to the
  crypto tree in the parser).
- **External-artifact alias**: org.keycloak:keycloak-admin-client is now built
  in the separate keycloak/keycloak-client repository; its FQCNs also exist
  in-tree under integration/admin-client (artifact keycloak-admin-client-tests).
  The single scim->integration actual edge (1 site,
  scim/tests/scim-client/.../ScimClientSupplier.java) resolves to the in-tree
  copy but is satisfied at build time by the external artifact: counted as a
  violation per the mapping rules, annotated as a mapping artifact. Note also
  that scim/tests/ sits INSIDE the frozen scim glob (the frozen exclude
  `tests/**` matches only the top-level tests/ dir); left as frozen.
- **Guarded violations**: none. Java has no defined?()-style conditional-load
  idiom; all 14 violation edges are unconditional compile-time references. 13
  of 14 are transitively satisfied (Maven transitive compile classpath); the
  transitive-closure violation count is 0.
- **Cycle granularity**: the single actual-graph SCC {federation, model,
  quarkus, services} exists only at the 19-tree granularity; the 57-artifact
  leaf graph is acyclic by Maven-reactor construction. Tree-level declared
  edges model->services and services->model (e.g. model/storage-services ->
  keycloak-services vs keycloak-services -> keycloak-model-jpa) illustrate the
  collapse artifact.
- **api_boundary_ratio adapter delta**: no symbol-level public/internal
  convention exists; the ratio uses the project's contract-tier modules
  {server-spi, server-spi-private, core, common, saml-core-api} as the public
  surface (module-tier operationalization, per the server-developer docs'
  supported-API framing).
- **SPI channel merging rule**: META-INF/services edges (25) are NEVER merged
  into declared or actual edges; 23/25 coincide with declared pom edges, 2
  (authz->common, crypto->common) ride the transitively-satisfied undeclared
  '->common' edges already counted as violations.
- **CCI author exclusions**: standard Amendment 2 pattern plus `weblate`
  (covers "Weblate (bot)" and "Hosted Weblate", the service accounts logged at
  screening).
