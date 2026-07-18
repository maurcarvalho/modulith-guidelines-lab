# ISI sample: strapi/strapi

- Clone URL: https://github.com/strapi/strapi.git
- Pinned SHA: 878314aff3a80bfd0671ab10875193bf4def82ca
- Clone date: 2026-07-17 (measured 2026-07-18)
- Sampling frame: `data/raw/strapi/sites.jsonl` (1,388 cross-module import sites
  from `scripts/strapi_graph.py` on the dependency-cruiser parse; test dirs and
  scaffold template assets excluded per the frozen map + logged adapter delta)
- Design: fixed two-stage (protocol step 9): 20 draws; each draw picks a module
  pair with probability proportional to its reference-site count, then one
  uniform-random site within the pair (without replacement inside a pair).
  Seed 20260718 (`random.Random(20260718)`, `rng.choices` for the pair,
  `rng.choice` for the site). Command in commands.sh; drawn set in
  `data/raw/strapi/isi-drawn.json`.
- Population note: traffic concentrates on four hub targets: admin (plugin-SDK
  barrel), types, utils, database. 4 of 20 drawn sites land on the single
  heaviest pair (content-manager -> admin); that is the mass, not an artifact.
- Classification: Khononov four levels (contract / model / functional /
  intrusive), LLM first pass (this evaluation), every snippet inspected in
  context (verified_share 1.0). Rules used consistently for this workspace:
  - **contract**: the site consumes a purpose-built, published integration
    surface declaratively: type-only imports from `@strapi/types` (the dedicated
    shared type-contract package) or published type surfaces (`Migration`,
    `Database` from `@strapi/database`); published error-contract classes
    (`@strapi/utils` `errors` used for cross-boundary signaling); admin-panel
    plugin-SDK hooks/components exported through the documented
    `@strapi/admin/strapi-admin` entry (`Layouts`, `Form`, `useNotification`,
    `useTracking`, `useAIAvailability`); facade re-exports of a published entry.
  - **model**: the site imports another module's internal data shapes not
    published as an integration contract. None drawn.
  - **functional**: the site invokes another module's implementation to perform
    work (constructing a logger from `@strapi/logger` internals, invoking
    `renderAdmin`, running `@strapi/utils` content-type schema business helpers,
    calling admin's internal RTK-Query data-access hook).
  - **intrusive**: deep imports bypassing the exports map or relative
    cross-package reaches. None drawn (only 1 bypass site exists in the frame).

## Result

- Valid sites: 20 of 20.
- contract 16 / model 0 / functional 4 / intrusive 0.
- **ISI = 16/20 = 0.80** (exactly at the paper's proposed >= 0.8 default).
- Texture: the workspace saturates near the contract level because every
  cross-module reference must flow through a published package barrel; the
  functional residue is the framework facade (`@strapi/strapi` re-exporting and
  bootstrapping admin) and shared-utility invocation.

## Sites

| # | Pair | Site | Import | Level |
|---|------|------|--------|-------|
| S01 | upload -> utils | packages/core/upload/shared/contracts/folders.ts:1 | `import { errors } from '@strapi/utils'` (error-contract types in a contracts file) | contract |
| S02 | strapi -> logger | packages/core/strapi/src/cli/utils/data-transfer.ts:5 | `import { configs, createLogger, type winston, formats } from '@strapi/logger'` (builds a logger from implementation pieces) | functional |
| S03 | content-type-builder -> admin | packages/core/content-type-builder/admin/src/components/AIChat/providers/ChatProvider.tsx:13 | `import { useAIAvailability } from '@strapi/admin/strapi-admin/ee'` (published ee hook) | contract |
| S04 | plugin-i18n -> admin | packages/plugins/i18n/admin/src/components/CMHeaderActions.tsx:10 | plugin-SDK barrel imports incl. `useAIAvailability` | contract |
| S05 | content-manager -> admin | packages/core/content-manager/admin/src/history/components/VersionHeader.tsx:11 | plugin-SDK barrel imports (Layouts et al.) | contract |
| S06 | upload -> admin | packages/core/upload/admin/src/future/pages/Assets/AssetsPage.tsx:4 | `import { Layouts, useElementOnScreen, usePersistentState } from '@strapi/admin/strapi-admin'` | contract |
| S07 | admin -> types | packages/core/admin/server/src/domain/permission/index.ts:1 | `import type { Utils } from '@strapi/types'` | contract |
| S08 | content-manager -> admin | packages/core/content-manager/admin/src/history/components/VersionContent.tsx:3 | `import { Form, Layouts, createRulesEngine, useForm, useIsMobile } from '@strapi/admin/strapi-admin'` | contract |
| S09 | content-manager -> admin | packages/core/content-manager/admin/src/components/Widgets.tsx:3 | `import { Widget, useTracking, useGetCountDocumentsQuery } from '@strapi/admin/strapi-admin'`: `useGetCountDocumentsQuery` executes admin's internal RTK-Query service (barrel-exported, but data-access behavior of another module) | functional |
| S10 | strapi -> admin | packages/core/strapi/src/admin.ts:1,29 | `import { RenderAdminArgs, renderAdmin }` + `export * from '@strapi/admin/strapi-admin'` (facade invokes admin bootstrap) | functional |
| S11 | plugin-graphql -> types | packages/plugins/graphql/server/src/services/content-api/register-functions/filters.ts:1 | `import type { Core, Struct } from '@strapi/types'` | contract |
| S12 | plugin-users-permissions -> utils | packages/plugins/users-permissions/server/controllers/settings.js:4 | `const { ValidationError } = require('@strapi/utils').errors` (thrown across boundary) | contract |
| S13 | content-manager -> types | packages/core/content-manager/shared/contracts/relations.ts:1 | `import type { Modules, Data } from '@strapi/types'` | contract |
| S14 | admin -> types | packages/core/admin/server/src/services/user.ts:5 | `import type { Data } from '@strapi/types'` | contract |
| S15 | core -> types | packages/core/core/src/services/content-api/permissions/index.ts:2 | `import type { Core } from '@strapi/types'` | contract |
| S16 | content-releases -> database | packages/core/content-releases/server/src/migrations/database/5.0.0-document-id-in-actions.ts:3 | `import type { Migration, Database } from '@strapi/database'` (published migration interface) | contract |
| S17 | plugin-i18n -> utils | packages/plugins/i18n/server/src/graphql.ts:2 | `import { errors } from '@strapi/utils'` | contract |
| S18 | strapi -> admin | packages/core/strapi/src/admin-test.ts:1 | `export * from '@strapi/admin/strapi-admin/test'` (facade re-export of the published test-utils entry) | contract |
| S19 | core -> utils | packages/core/core/src/migrations/database/5.0.0-discard-drafts.ts:33 | `import { contentTypes } from '@strapi/utils'` (runs schema business helpers) | functional |
| S20 | content-manager -> admin | packages/core/content-manager/admin/src/pages/ListConfiguration/components/EditFieldForm.tsx:1 | `import { Form, useField, InputRenderer, useNotification } from '@strapi/admin/strapi-admin'` | contract |

## Notes

- S09 is the borderline call of the sample: the hook is deliberately exported
  through the plugin-SDK barrel (packages/core/admin/admin/src/index.ts:78), but
  what it exposes is admin's internal homepage data-access layer; classified
  functional rather than contract. Moving it to contract would give ISI 0.85.
- 50% of all frame sites are type-only imports (vanish at runtime); 8 of the 20
  drawn sites are type-only or type-dominant, which pushes the sample toward
  contract-level by construction of the @strapi/types hub.
