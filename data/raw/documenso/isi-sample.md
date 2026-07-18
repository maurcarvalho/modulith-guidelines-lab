# ISI sample: documenso/documenso

- Repo: documenso/documenso
- Clone URL: https://github.com/documenso/documenso.git
- Pinned SHA: 40472bc26c1a78f4c77507e967253a0b2a68d3e7
- Clone date: 2026-07-17
- Group: B (turborepo/npm-workspaces packages, declared-but-unenforced boundaries)
- Design: protocol step 9 fixed two-stage sampling. Stage 1: module pairs drawn with
  probability proportional to cross-module import-site weight (with replacement).
  Stage 2: one uniform-random non-test site within the drawn pair (graph scope
  already excludes tests/stories/translations, so every site is non-test by
  construction). Seed 20260718, n=20, 5189 sites over 39 pairs
  (`scripts/documenso_isi_sample.py`, command in commands.sh).
- Classification: Khononov four levels. Rules applied uniformly: **contract** =
  reference limited to a deliberately published integration surface with an
  integration-specific interface (here: the ui component library's per-component
  primitives, whose props/type schemas are integration DTOs for consumers);
  **model** = direct use of another module's canonical domain/data model, its
  generated Prisma model schemas, its shared constants, or the shared Prisma ORM
  client; **functional** = invocation of another module's business operation or
  behavioral helper (server-only service functions, mailer, crypto, hooks);
  **intrusive** = reliance on implementation details beyond the published object
  API (raw SQL over another module's tables).
- First pass: LLM evaluator (this agent), per lab AI-use controls; researcher
  verification of a 10% subsample pending at FINDINGS stage (verified_share 0.0 at
  time of writing).

## Tally

| Level | Sites |
|---|---|
| contract | 3 |
| model | 8 |
| functional | 8 |
| intrusive | 1 |

ISI = contract / total = **3/20 = 0.15**. The sample concentrates at model and
functional coupling: the shared Prisma client/model schemas (every server-side
module queries the one database through `@documenso/prisma`) and direct invocation
of `lib`'s server-only business functions. The only contract-level sites are ui
component consumptions. Deep imports dominate (bare-barrel specifier share of all
cross-module sites: 7.4%), so integration is not mediated by the packages' nominal
index.ts entrypoints.

## Sites and classifications

### Site 01: ui -> lib (packages/ui/primitives/document-flow/field-content.tsx:3) — functional
```ts
import { fromCheckboxValue } from '@documenso/lib/universal/field-checkbox';
```
UI primitive invokes lib's field-value transformation helper. Behavioral use of
another module's operation.

### Site 02: trpc -> lib (packages/trpc/server/embedding-router/create-embedding-document.types.ts:5-13) — model
```ts
import {
  ZDocumentMetaDrawSignatureEnabledSchema,
  ...
  ZDocumentMetaUploadSignatureEnabledSchema,
} from '@documenso/lib/types/document-meta';
```
tRPC input types compose lib's canonical DocumentMeta zod schemas, which mirror the
shared Prisma domain model. Shared-model coupling, not an integration-specific DTO.

### Site 03: remix -> lib (apps/remix/app/routes/embed+/_v0+/sign.$token.tsx:5) — functional
```ts
import { getDocumentAndSenderByToken } from '@documenso/lib/server-only/document/get-document-by-token';
```
Route loader calls lib's server-only business operation directly.

### Site 04: lib -> email (packages/lib/jobs/definitions/emails/send-rejection-emails.handler.ts:1) — functional
```ts
import { mailer } from '@documenso/email/mailer';
```
Job handler invokes the email module's mailer service (deep import bypassing the
email barrel).

### Site 05: ee -> lib (packages/ee/server-only/signing/csc/ciphers.ts:1) — functional
```ts
import { symmetricDecrypt, symmetricEncrypt } from '@documenso/lib/universal/crypto';
```
Enterprise signing invokes lib's crypto helpers.

### Site 06: trpc -> prisma (packages/trpc/server/envelope-router/update-envelope-items.types.ts:1) — model
```ts
import EnvelopeItemSchema from '@documenso/prisma/generated/zod/modelSchema/EnvelopeItemSchema';
```
Generated Prisma model schema imported into the API layer's input types. Direct
shared-data-model coupling (codegen target, resolves after `prisma generate`).

### Site 07: ee -> lib (packages/ee/server-only/signing/csc/execute-tsp-sign.ts:7) — model
```ts
import type { RequestMetadata } from '@documenso/lib/universal/extract-request-metadata';
```
Type-only import of lib's shared request-metadata model type.

### Site 08: remix -> ui (apps/remix/app/components/general/document-signing/document-signing-form.tsx:11) — contract
```ts
import { RadioGroup, RadioGroupItem } from '@documenso/ui/primitives/radio-group';
```
Consumption of the component library's published primitive through its stable props
interface; no reach into ui internals beyond the per-component path convention.

### Site 09: lib -> prisma (packages/lib/server-only/folder/create-folder.ts:1) — model
```ts
import { prisma } from '@documenso/prisma';
```
Shared ORM client over the single database: canonical model coupling channel of
this codebase.

### Site 10: lib -> prisma (packages/lib/server-only/template/search-templates-with-keyword.ts:2) — model
```ts
import { prisma } from '@documenso/prisma';
```
Same shared-ORM-client channel as site 09.

### Site 11: remix -> ui (apps/remix/app/components/general/document/document-edit-form.tsx:12) — contract
```ts
import type { TAddFieldsFormSchema } from '@documenso/ui/primitives/document-flow/add-fields.types';
```
Type-only import of the form-output schema ui publishes for its add-fields
component: an integration-specific DTO.

### Site 12: trpc -> lib (packages/trpc/server/organisation-router/resend-organisation-member-invite.ts:5) — functional
```ts
import { buildOrganisationWhereQuery, isOrganisationRoleWithinUserHierarchy } from '@documenso/lib/utils/organisations';
```
Invokes lib's organisation authorization/query-building behavior.

### Site 13: remix -> lib (apps/remix/app/components/general/document-signing/document-signing-page-view-v2.tsx:2) — model
```ts
import { PDF_VIEWER_ERROR_MESSAGES } from '@documenso/lib/constants/pdf-viewer-i18n';
```
Shared constants read (rubric: constants = model).

### Site 14: openpage-api -> prisma (apps/openpage-api/lib/growth/get-monthly-completed-document.ts:1) — intrusive
```ts
import { kyselyPrisma, sql } from '@documenso/prisma';
```
The analytics sidecar runs raw SQL (kysely + sql template) over the main
application's tables, relying on schema implementation details beyond the ORM API.

### Site 15: trpc -> prisma (packages/trpc/server/envelope-router/get-envelope-items.types.ts:2) — model
```ts
import EnvelopeItemSchema from '@documenso/prisma/generated/zod/modelSchema/EnvelopeItemSchema';
```
Same generated-model-schema channel as site 06.

### Site 16: remix -> lib (apps/remix/app/components/general/envelope/envelope-upload-button.tsx:3) — functional
```ts
import { useSession } from '@documenso/lib/client-only/providers/session';
```
Invokes lib's client-side session provider hook (behavioral).

### Site 17: remix -> lib (apps/remix/app/routes/_unauthenticated+/signup.tsx:4-6) — model
```ts
} from '@documenso/lib/constants/auth';
```
Shared auth constants read.

### Site 18: remix -> lib (apps/remix/app/components/tables/user-organisations-table.tsx:4) — functional
```ts
import { formatAvatarUrl } from '@documenso/lib/utils/avatars';
```
Invokes lib's avatar URL helper.

### Site 19: trpc -> lib (packages/trpc/server/envelope-router/set-envelope-fields.ts:2) — functional
```ts
import { setFieldsForTemplate } from '@documenso/lib/server-only/field/set-fields-for-template';
```
tRPC mutation delegates to lib's server-only business operation.

### Site 20: remix -> ui (apps/remix/app/routes/_authenticated+/t.$teamUrl+/settings.members.tsx:2) — contract
```ts
import { Input } from '@documenso/ui/primitives/input';
```
Published ui primitive consumed through its props contract.
