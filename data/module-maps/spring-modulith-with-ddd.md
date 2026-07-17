# Module map: xsreality/spring-modulith-with-ddd

- URL: https://github.com/xsreality/spring-modulith-with-ddd.git
- SHA: bbbabe06d3af9ddd78c5699ca7b4dab36792ee8c
- Clone date: 2026-07-17
- Group: D (calibration; expected HIGH score)

## Chosen method

**explicit-config** (playbook §2 top priority). The repo uses Spring Modulith: application
modules are the direct subpackages of the main application package `example`, and the
framework itself materializes this map. Evidence, in order of strength:

1. `src/test/java/example/SpringModulithTests.java` builds
   `ApplicationModules.of(LibraryApplication.class)` and calls `modules.verify()`; the test
   was EXECUTED for this measurement (Maven 3.9.16, JDK 25) and PASSED (1 test, 0 failures).
2. Running the repo's own `Documenter` test generated `target/spring-modulith-docs/` with
   exactly three modules: `borrow`, `catalog`, `useraccount` (components.puml).
3. `src/main/java/example/useraccount/package-info.java` carries
   `@ApplicationModule(displayName = "User Account")`;
   `src/main/java/example/useraccount/web/package-info.java` carries
   `@NamedInterface("web")`; `LibraryApplication.java` carries
   `@Modulithic(sharedModules = {"useraccount"})`.
4. README "Bounded Contexts" section documents the same partition.

## Module list

| Module | Path globs | Notes |
|---|---|---|
| borrow | `src/main/java/example/borrow/**`, `src/test/java/example/borrow/**` | onion architecture (jMolecules rings) |
| catalog | `src/main/java/example/catalog/**`, `src/test/java/example/catalog/**` | layered architecture (jMolecules layers) |
| useraccount | `src/main/java/example/useraccount/**`, `src/test/java/example/useraccount/**` | declared shared module via `@Modulithic(sharedModules)`; named interface `web` |
| app-root (RESIDUAL) | `src/main/java/example/*.java`, `src/test/java/example/*.java` | composition root: `LibraryApplication`, `LibraryWebSecurityConfiguration`, `SpringModulithTests` |

3 named modules (meets the minimum); `app-root` is the residual and does not count toward
the minimum. Metrics involving `app-root` describe the composition-root remainder, not a
designed module.

`module_map_coverage` = 33 named-module files / 36 mapped source files = **0.9167**
(main 28 + test 8 Java files; the 3 residual files are the app entry point, the security
configuration, and the modulith verification test).

## Canonical exclusions (shared by LOC, graph, CCI)

`target/**`, `.github/**`, `keycloak-realm/**` (Keycloak realm JSON fixture),
`docker-compose.yml`, `pom.xml`, `README.md`, `LICENSE`, `.gitignore`,
`src/main/resources/**` (application.yaml config), `src/test/resources/**` (SQL test
fixtures). Tests policy: module-owned test files ARE mapped (they count for CCI per
protocol §7); they are excluded from `loc_application`.

## Declared graph semantics

Spring Modulith here declares module IDENTITY and an encapsulation contract (only base
packages and `@NamedInterface` packages are accessible cross-module; no cycles), but NO
`allowedDependencies` whitelist: any module may reference any other module's API. Therefore
`edges_declared` and `declared_unused_edges` are n/c `no-declared-graph` while
`ground_truth_found` is true and `modules_declared` = 3. `@Modulithic(sharedModules =
{"useraccount"})` additionally marks `useraccount` as globally allowed, which is a
declaration about a module, not an edge list. Violations are counted against the executed
`verify()` contract: it passed, so violations = 0.

## Actual graph (two independent extractors, agreeing)

1. Spring Modulith Documenter (tool-resolved, bytecode-level via ArchUnit):
   `borrow -> catalog` ("listens to" `BookAddedToCatalog`), `borrow -> useraccount`
   ("depends on").
2. Source-level import scan (`scripts/jvm_import_graph.py`): identical named-module edges
   (borrow->catalog 1 site, borrow->useraccount 2 sites), plus the residual edge
   `app-root -> useraccount` (1 site: `KeycloakJwtAuthenticationConverter` wired in the
   security configuration).

`edges_actual` = 2 (named modules only; the residual edge is reported here, not in the
module-graph metrics). All 4 cross-module reference sites land on API packages
(base package or named interface): `api_boundary_ratio` = 1.0.

## Guarded-edge annotations

None. No conditional/optional cross-module references (no `defined?`-style idioms exist in
Java; no reflective `Class.forName` sites found). `guarded_violations` = 0.

## Channel-merging rules

None merged. Event coupling (`@ApplicationModuleListener` on `BookAddedToCatalog`) is
already visible as the import edge borrow->catalog; runtime channels are counted in
`string_reference_channels` and never added as extra graph edges.

## Adapter deltas from the paper's metric definitions

- Public surface per module = Spring Modulith API packages (module base package types +
  named-interface packages), the ecosystem-exact convention. Surfaces: useraccount 3
  public types, catalog 1, borrow 0 (borrow keeps everything in internal subpackages and
  exposes nothing; it is the top of the dependency chain).
- `newman_q` file graph adds same-package sibling references detected by identifier scan
  (Java requires no import within a package); packages align with modules, so this only
  adds intra-module edges.
