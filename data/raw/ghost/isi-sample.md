# ISI sample: TryGhost/Ghost

- Clone URL: https://github.com/TryGhost/Ghost.git
- Pinned SHA: 6e15b9d5bcceffcfef78e488f30692ce370ba928
- Clone date: 2026-07-17
- Sampling: protocol §9 two-stage design; module pairs drawn proportional to
  cross-module reference-site weight (1,602 sites over 53 edges from
  `data/raw/ghost/graph.json`), then one uniform-random non-test site within the
  drawn pair. Seed 20260718 (`scripts/ghost_isi_sample.py`, recorded in
  commands.sh). 20 unique sites; tests were already excluded by the module-map
  exclusion list.
- Classifier: LLM evaluator first pass (this file is the full log); researcher
  verification pending at FINDINGS stage (verified_share 0.0 in metrics.json).

## Rubric applied (Khononov's four levels, TS/JS workspace reading)

- **contract**: the site consumes an integration-purposed published surface:
  package-entry/exports-subpath components and hooks (shade,
  admin-x-design-system), framework routing/error/hook APIs, typed API-client
  hooks and their DTO types (admin-x-framework/api/*; DTOs are
  integration-specific models, hence contract per Khononov), adapter abstract
  base classes (packages/adapters/*), narrow conversion functions (kg-* pure
  transforms).
- **model**: the site consumes another module's shared domain model rather than
  an integration-specific one (lexical card/node model types from
  kg-default-nodes; shared domain catalogs like custom-field-types
  FIELD_TYPES).
- **functional**: shared business-rule knowledge split across modules (none
  drawn).
- **intrusive**: deep import bypassing a package's exports surface into
  internals (none drawn; only 3 of 1,602 sites repo-wide are non-entry).

## Sites and classifications

| # | Edge | Site | Level |
|---|------|------|-------|
| 1 | koenig-lexical -> kg-default-nodes | koenig/koenig-lexical/src/components/ui/CardWrapper.tsx:3 | model |
| 2 | admin-x-settings -> shade | apps/admin-x-settings/src/components/settings/growth/explore.tsx:7 | contract |
| 3 | admin -> shade | apps/admin/src/posts/analytics/components/post-analytics-header.tsx:3 | contract |
| 4 | activitypub -> shade | apps/activitypub/src/components/layout/sidebar/sidebar-menu-link.tsx:4 | contract |
| 5 | activitypub -> shade | apps/activitypub/src/views/feed/components/suggested-profiles.tsx:5 | contract |
| 6 | core -> kg-html-to-lexical | ghost/core/core/server/lib/lexical.js:158 | contract |
| 7 | core -> adapter-sso-base | ghost/core/core/server/services/adapter-manager/index.ts:3 | contract |
| 8 | admin-x-settings -> admin-x-framework | apps/admin-x-settings/src/components/settings/advanced/integrations/zapier-modal.tsx:7 | contract |
| 9 | admin-x-settings -> admin-x-framework | apps/admin-x-settings/src/components/settings/advanced/integrations/zapier-modal.tsx:10 | contract |
| 10 | admin-x-settings -> admin-x-framework | apps/admin-x-settings/src/components/settings/membership/custom-fields/custom-field-modal.tsx:6 | model |
| 11 | admin-x-settings -> admin-x-framework | apps/admin-x-settings/src/components/settings/membership/analytics.tsx:8 | contract |
| 12 | admin-x-settings -> admin-x-framework | apps/admin-x-settings/src/components/settings/site/design-and-theme-modal.tsx:7 | contract |
| 13 | admin -> admin-x-framework | apps/admin/src/automations/components/email-modal/use-sender-details.ts:6 | contract |
| 14 | admin -> admin-x-framework | apps/admin/src/comments/hooks/use-filter-state.ts:5 | contract |
| 15 | core -> custom-field-types | ghost/core/core/server/services/members-custom-fields/storage.ts:1 | model |
| 16 | admin -> admin-x-framework | apps/admin/src/members/components/members-actions.tsx:9 | contract |
| 17 | admin -> admin-x-framework | apps/admin/src/posts/analytics/hooks/use-post-feedback.ts:1 | contract |
| 18 | admin -> shade | apps/admin/src/members/detail/member-detail-sidebar.tsx:3 | contract |
| 19 | admin-x-settings -> admin-x-framework | apps/admin-x-settings/src/components/settings/membership/portal.tsx:6 | contract |
| 20 | admin-x-settings -> admin-x-design-system | apps/admin-x-settings/src/components/settings/advanced/integrations/webhook-event-options.tsx:1 | contract |

**ISI = 17/20 contract = 0.85.** Levels: contract 17, model 3, functional 0,
intrusive 0.

## Per-site snippets and rationale

### Site 1: koenig-lexical -> kg-default-nodes [model]
`koenig/koenig-lexical/src/components/ui/CardWrapper.tsx:3`
```ts
import type {CardWidth} from '@tryghost/kg-default-nodes';
const CARD_WIDTH_CLASSES: Partial<Record<CardWidth, string>> = { ... }
```
Type-only import of `CardWidth` from the lexical node package. kg-default-nodes
is the shared domain model of editor cards (node classes + their attributes)
consumed by editor and renderers alike; the editor UI keys its layout map on
that model. Shared domain model, not an integration-specific DTO: **model**.

### Site 2: admin-x-settings -> shade [contract]
`apps/admin-x-settings/src/components/settings/growth/explore.tsx:7`
```ts
import {Separator} from '@tryghost/shade/components';
```
UI component consumed through shade's `./components` exports subpath. Published
component API designed for consumers: **contract**.

### Site 3: admin -> shade [contract]
`apps/admin/src/posts/analytics/components/post-analytics-header.tsx:3`
```ts
import {AlertDialog, AlertDialogAction, ...} from '@tryghost/shade/components';
```
Design-system components via the exports subpath: **contract**.

### Site 4: activitypub -> shade [contract]
`apps/activitypub/src/components/layout/sidebar/sidebar-menu-link.tsx:4`
```ts
import {cn, formatNumber} from '@tryghost/shade/utils';
```
Published utility surface (`./utils` exports subpath): **contract**.

### Site 5: activitypub -> shade [contract]
`apps/activitypub/src/views/feed/components/suggested-profiles.tsx:5`
```ts
import {Button, Separator, Skeleton} from '@tryghost/shade/components';
```
Component API via exports subpath: **contract**.

### Site 6: core -> kg-html-to-lexical [contract]
`ghost/core/core/server/lib/lexical.js:158`
```js
const htmlToLexical = require('@tryghost/kg-html-to-lexical').htmlToLexical;
```
Lazy require of a single narrow conversion function through the package entry.
Integration through a minimal published function interface: **contract**.

### Site 7: core -> adapter-sso-base [contract]
`ghost/core/core/server/services/adapter-manager/index.ts:3`
```ts
import {SSOBase} from '@tryghost/adapter-base-sso';
```
The adapter-manager imports the abstract base class that third-party and
built-in adapters extend; the base class IS the declared integration contract
of the adapter seam: **contract**.

### Site 8: admin-x-settings -> admin-x-framework [contract]
`apps/admin-x-settings/src/components/settings/advanced/integrations/zapier-modal.tsx:7`
```ts
import {useBrowseIntegrations} from '@tryghost/admin-x-framework/api/integrations';
```
Typed API-client hook wrapping the versioned Admin API; DTO-mediated:
**contract**.

### Site 9: admin-x-settings -> admin-x-framework [contract]
Same file, line 10: `useHandleError` from `@tryghost/admin-x-framework/hooks`.
Framework hook via exports subpath: **contract**.

### Site 10: admin-x-settings -> admin-x-framework [model]
`.../custom-fields/custom-field-modal.tsx:6`
```ts
import {memberCustomFieldUserTypes, useCreateMemberCustomField, ...,
        userTypeForField} from '@tryghost/admin-x-framework/api/member-custom-fields';
```
Alongside CRUD hooks (contract-grade), the site consumes
`memberCustomFieldUserTypes`/`userTypeForField`: the shared catalog of
custom-field user types, business vocabulary shared across modules rather than
an integration-specific DTO. Dominant coupling of the site: **model**
(conservative call; the CRUD-hook half alone would be contract).

### Site 11: admin-x-settings -> admin-x-framework [contract]
`.../membership/analytics.tsx:8`: `useRouting` from `/routing`: **contract**.

### Site 12: admin-x-settings -> admin-x-framework [contract]
`.../design-and-theme-modal.tsx:7`: `RoutingModalProps, useRouting` from
`/routing`: **contract**.

### Site 13: admin -> admin-x-framework [contract]
`apps/admin/src/automations/components/email-modal/use-sender-details.ts:6`
```ts
import type {AutomatedEmail} from '@tryghost/admin-x-framework/api/automated-emails';
```
Type-only import of an API DTO; integration-specific model: **contract**.

### Site 14: admin -> admin-x-framework [contract]
`apps/admin/src/comments/hooks/use-filter-state.ts:5`: `useSearchParams` via
package entry: **contract**.

### Site 15: core -> custom-field-types [model]
`ghost/core/core/server/services/members-custom-fields/storage.ts:1`
```ts
import {FIELD_TYPES, type FieldType, type StorageType} from '@tryghost/custom-field-types';
// The backend half of the storage-type contract: the catalog says which storage
// type a field type routes to...
```
The package is a shared kernel: the same field-type catalog drives the UI
(settings app) and the DB storage mapping (core). The in-file comment calls it
a contract, but the shared artifact is a domain catalog whose semantics both
sides must know, not an integration-minimal DTO: **model** (defensible as
contract; logged as the argument).

### Site 16: admin -> admin-x-framework [contract]
`apps/admin/src/members/components/members-actions.tsx:9`:
`useBrowseNewsletters` API hook: **contract**.

### Site 17: admin -> admin-x-framework [contract]
`apps/admin/src/posts/analytics/hooks/use-post-feedback.ts:1`:
`getPostFeedback` API hook: **contract**.

### Site 18: admin -> shade [contract]
`apps/admin/src/members/detail/member-detail-sidebar.tsx:3`: `Avatar`
component via `/components`: **contract**.

### Site 19: admin-x-settings -> admin-x-framework [contract]
`.../membership/portal.tsx:6`: `getSettingValues` from `/api/settings`:
**contract**.

### Site 20: admin-x-settings -> admin-x-design-system [contract]
`.../webhook-event-options.tsx:1`: type-only `SelectOptionGroup` component
prop type from the design-system entry: **contract**.

## Reading

The sample concentrates where the reference mass is: feature apps consuming the
design-system (shade) and framework (admin-x-framework) surfaces. 17/20 sites
are contract-level; the 3 model-level sites are shared domain catalogs/types
(lexical card model, custom-field catalog), which is the deliberate
shared-kernel style of this codebase, not accidental leakage. Zero functional
and zero intrusive sites drawn; repo-wide only 3 of 1,602 cross-module sites
bypass an exports surface (api_boundary_ratio 0.998), so the absence of
intrusive sites in the sample reflects the population.
