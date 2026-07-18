# ISI sample: backstage/backstage

- Repo: backstage/backstage
- Clone URL: https://github.com/backstage/backstage.git
- Pinned SHA: 79c1d5836203d1876c6fde9b9a19c517236331d6
- Clone date: 2026-07-17
- Sampling: fixed two-stage design (protocol step 9) over the GIANT-SAMPLING frame
  (module count 229 > 200): reference sites whose IMPORTER is one of the 20 sampled
  modules (10 most central by total degree + 10 stratified random, 7 plugins/3
  packages; data/raw/backstage/sample20.json). Frame: 601 non-test cross-module
  sites over 196 module pairs. Stage 1: pair drawn proportional to site weight;
  stage 2: uniform-random site within pair. Seed 20260718 (in commands.sh).
  Draw log: data/raw/backstage/isi-draw.json.
- Classification: Khononov four levels (contract / model / functional / intrusive),
  evaluator-LLM first pass; researcher verification pending (verified_share 0.0).
- Result: contract 18, model 1, functional 0, intrusive 1 -> ISI = 18/20 = 0.90.
- Character note: the frame saturates near the contract level because almost all
  cross-package coupling flows through published, api-extractor-gated interface
  packages (backend-plugin-api, config, types, errors, core/frontend-plugin-api).
  This is the designed shape of the framework, a finding rather than a sampling
  artifact. The weight-proportional draw concentrates on @backstage/backend-defaults
  (highest site mass among sampled importers).

## Sites

1. `plugins/techdocs-addons-test-utils/src/test-utils.tsx` ->
   `@backstage/plugin-catalog-react`
   `import { catalogApiRef, EntityPresentationApi, entityPresentationApiRef, entityRouteRef } from '@backstage/plugin-catalog-react';`
   Imports published API refs (the cross-plugin composition contract of the
   frontend system). **contract**

2. `plugins/mcp-actions-backend/src/config.ts` -> `@backstage/config`
   `import { Config } from '@backstage/config';`
   Stable published configuration interface type. **contract**

3. `packages/backend-defaults/src/entrypoints/auth/plugin/keys/StaticConfigPluginKeySource.ts`
   -> `@backstage/types`
   `import { HumanDuration, durationToMilliseconds } from '@backstage/types';`
   Generic published utility types/functions from a contract package. **contract**

4. `packages/backend-defaults/src/entrypoints/scheduler/database/migrateBackendTasks.ts`
   -> `@backstage/backend-plugin-api`
   `import { resolvePackagePath } from '@backstage/backend-plugin-api';`
   Published framework API utility. **contract**

5. `packages/backend-defaults/src/entrypoints/rootHttpRouter/http/createHttpServer.ts`
   -> `@backstage/backend-plugin-api`
   `import { LoggerService } from '@backstage/backend-plugin-api';`
   Published service interface (integration-specific contract). **contract**

6. `plugins/notifications-backend/src/service/router.ts` -> `@backstage/config`
   `import { Config, readDurationFromConfig } from '@backstage/config';`
   Published configuration contract. **contract**

7. `plugins/notifications-backend/src/actions/index.ts` ->
   `@backstage/backend-plugin-api`
   `import { ActionsRegistryService } from '@backstage/backend-plugin-api/alpha';`
   Published contract via the versioned /alpha maturity subpath (declared exports
   surface; unstable channel, still a contract). **contract**

8. `packages/backend-defaults/src/entrypoints/scheduler/lib/DefaultSchedulerService.ts`
   -> `@backstage/backend-plugin-api`
   `import { DatabaseService, HttpRouterService, LoggerService, PluginMetadataService, RootLifecycleService, SchedulerService } from '@backstage/backend-plugin-api';`
   Service interfaces implemented by the default implementation package: the
   designed SPI contract. **contract**

9. `packages/backend-defaults/src/entrypoints/urlReader/lib/tree/ReadableArrayResponse.ts`
   -> `@backstage/backend-plugin-api`
   `import { resolveSafeChildPath, UrlReaderServiceReadTreeResponse, ... } from '@backstage/backend-plugin-api';`
   Published service response types. **contract**

10. `plugins/events-node/src/service.ts` -> `@backstage/backend-plugin-api`
    `import { coreServices, createServiceFactory, createServiceRef } from '@backstage/backend-plugin-api';`
    Framework DI contract (service refs/factories). **contract**

11. `packages/create-app/src/lib/versions.ts` ->
    `@backstage/plugin-search-backend-module-techdocs` (relative escape)
    `import { version } from '../../../../plugins/search-backend-module-techdocs/package.json'`
    (file-wide `eslint-disable @backstage/no-relative-monorepo-imports`). Reaches
    directly into another package's manifest, bypassing every declared surface;
    build-time metadata read whose file header states "This does not create an
    actual dependency... Rollup will extract the value of the version field at
    build time". Intrusive by mechanism, inert at runtime (annotated). **intrusive**

12. `packages/frontend-plugin-api/src/routing/ExternalRouteRef.ts` ->
    `@internal/frontend`
    `import { OpaqueExternalRouteRef } from '@internal/frontend';`
    Shares the internal (opaque) representation of public types across framework
    packages via the sanctioned backstage.inline channel: coupling to the shared
    internal model of the framework family. **model**

13. `packages/backend-defaults/src/entrypoints/database/connectors/mysql.ts` ->
    `@backstage/config`
    `import { Config, ConfigReader } from '@backstage/config';`
    Published configuration contract. **contract**

14. `packages/backend-defaults/src/entrypoints/auth/helpers.ts` ->
    `@backstage/backend-plugin-api`
    `import { BackstageCredentials, BackstageNonePrincipal, ... } from '@backstage/backend-plugin-api';`
    Published credential/principal types. **contract**

15. `plugins/notifications-backend/src/service/router.ts` ->
    `@backstage/backend-plugin-api`
    `import { AuthService, HttpAuthService, LoggerService, UserInfoService } from '@backstage/backend-plugin-api';`
    Published service interfaces. **contract**

16. `packages/backend-defaults/src/entrypoints/auth/external/helpers.ts` ->
    `@backstage/config`
    `import { Config } from '@backstage/config';`
    Published configuration contract. **contract**

17. `packages/backend-defaults/src/entrypoints/permissionsRegistry/permissionsRegistryServiceFactory.ts`
    -> `@backstage/errors`
    `import { NotAllowedError } from '@backstage/errors';`
    Published shared error contract. **contract**

18. `packages/backend-defaults/src/entrypoints/auth/plugin/PluginTokenHandler.ts`
    -> `@backstage/types`
    `import { HumanDuration, durationToMilliseconds } from '@backstage/types';`
    Generic published types/utilities. **contract**

19. `packages/frontend-plugin-api/src/analytics/AnalyticsContext.tsx` ->
    `@backstage/version-bridge`
    `import { createVersionedContext, createVersionedValueMap } from '@backstage/version-bridge';`
    Published cross-version compatibility contract (explicitly designed for
    multi-version coexistence). **contract**

20. `packages/core-plugin-api/src/apis/system/helpers.ts` ->
    `@backstage/frontend-plugin-api`
    `export { createApiFactory } from '@backstage/frontend-plugin-api';`
    Re-export of another package's public API as own surface (legacy-to-new
    frontend system aliasing); coupling is to the published export. **contract**
