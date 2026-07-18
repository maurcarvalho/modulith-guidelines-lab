# ISI sample: outline/outline

- Clone URL: https://github.com/outline/outline.git
- Pinned SHA: 452961ee6b48e42a79c88307683276e74169dbfe
- Clone date: 2026-07-17
- Group: C (control)
- Sampling frame: 524 cross-module import sites (data/raw/outline/sites.jsonl) across
  25 module pairs, extracted by scripts/outline_graph.py from the frozen map
  (data/module-maps/outline.json). Two-stage draw per protocol step 9: pair drawn with
  probability proportional to its reference-site weight, then one uniform non-test
  site within the pair. Seed 20260718, draw script data/raw/outline/isi_draw.py,
  drawn set data/raw/outline/isi-drawn.json.
- Frame composition: 520/524 sites are plugin -> core (the residual); 4 are
  core -> plugin. All 20 drawn sites landed on plugin -> core pairs, which mirrors the
  frame's mass.
- Classification: Khononov four levels (contract / model / functional / intrusive).
  First pass by the evaluator agent (LLM-assisted per lab ground rule 5); every
  snippet logged below; verified_share 1.0 (all 20 re-read in file context).
- Note on `intrusive`: outline has no public/private convention anywhere in core
  (no barrel entrypoints, no @internal, no exports field for internal trees), so no
  site can be graded intrusive relative to a declared private surface; deep imports
  into core implementation grade as functional. This absence is itself the control
  finding.

## Sites

### 1. webhooks -> core — functional
`plugins/webhooks/server/tasks/DeliverWebhookTask.ts:5`
```ts
import WebhookDisabledEmail from "@server/emails/templates/WebhookDisabledEmail";
```
Plugin invokes core's email-template class to send a transactional email: coupling to
core business functionality, no dedicated contract.

### 2. storage -> core — functional
`plugins/storage/server/api/files.ts:13`
```ts
import auth from "@server/middlewares/authentication";
```
Plugin route mounts core's authentication middleware implementation.

### 3. google -> core — functional
`plugins/google/server/auth/google.ts:14` (spec `@server/errors`)
```ts
import {
  GmailAccountCreationError,
  TeamDomainRequiredError,
} from "@server/errors";
```
Plugin raises core's error constructors: shared implementation, not an
integration-specific contract.

### 4. discord -> core — functional
`plugins/discord/server/auth/discord.ts:18`
```ts
import { InvalidRequestError, TeamDomainRequiredError } from "@server/errors";
```
Same channel as site 3: core error implementation.

### 5. diagrams -> core — model
`plugins/diagrams/client/Settings.tsx:8`
```ts
import { IntegrationType, IntegrationService } from "@shared/types";
```
Plugin consumes the shared domain enums (IntegrationService/IntegrationType): shared
domain model coupling.

### 6. webhooks -> core — functional
`plugins/webhooks/server/api/webhookSubscriptions.ts:9`
```ts
import { authorize } from "@server/policies";
```
Plugin calls core's authorization logic (policy engine): business-functionality
coupling.

### 7. azure -> core — model
`plugins/azure/server/auth/azure.ts:31`
```ts
import { UserFlag } from "@server/models/User";
```
Plugin binds to the core User Sequelize model file (flag enum on the live AR class):
domain-model coupling.

### 8. passkeys -> core — functional
`plugins/passkeys/server/api/passkeys.ts:8`
```ts
import { transaction } from "@server/middlewares/transaction";
```
Core DB-transaction middleware implementation.

### 9. email -> core — functional
`plugins/email/server/auth/email.ts:10`
```ts
import Logger from "@server/logging/Logger";
```
Core logging implementation.

### 10. email -> core — functional
`plugins/email/server/auth/email.ts:18`
```ts
import { getUserForEmailSigninToken } from "@server/utils/jwt";
```
Plugin depends on core's JWT token verification function: functionality coupling.

### 11. slack -> core — model (type-only)
`plugins/slack/server/presenters/messageAttachment.ts:1`
```ts
import type { Document, Collection, Team } from "@server/models";
```
Type-only import of three core domain AR models to shape a presenter: domain-model
coupling (erased at runtime; counted per protocol).

### 12. slack -> core — functional
`plugins/slack/server/api/hooks.ts:13` (spec `@server/errors`)
```ts
import {
  AuthenticationError,
  InvalidRequestError,
  ValidationError,
} from "@server/errors";
```
Core error implementation.

### 13. github -> core — functional
`plugins/github/server/index.ts:1`
```ts
import { Minute } from "@shared/utils/time";
```
Shared utility implementation (time constants).

### 14. figma -> core — functional
`plugins/figma/server/env.ts:3`
```ts
import environment from "@server/utils/environment";
```
Core environment-parsing utility.

### 15. webhooks -> core — functional
`plugins/webhooks/server/api/webhookSubscriptions.ts:7`
```ts
import validate from "@server/middlewares/validate";
```
Core request-validation middleware.

### 16. github -> core — functional
`plugins/github/server/GitHubIssueProvider.ts:12`
```ts
import { sequelize } from "@server/storage/database";
```
Plugin imports core's raw Sequelize connection handle to run its own transactions.
Intrusive-leaning (reaches the DB infrastructure of the counterpart), but graded
functional because core declares no private surface to violate (see header note).

### 17. github -> core — model
`plugins/github/server/api/github.ts:11`
```ts
import { IntegrationAuthentication, Integration } from "@server/models";
```
Live core AR domain models queried directly by the plugin route.

### 18. gitlab -> core — model
`plugins/gitlab/server/api/gitlab.ts:4` (spec `@shared/types`)
```ts
import { IntegrationService, IntegrationType } from "@shared/types";
```
Shared domain enums.

### 19. slack -> core — model (type-only)
`plugins/slack/client/components/SlackListItem.tsx:8`
```ts
import type { IntegrationType } from "@shared/types";
```
Shared domain enum type.

### 20. notion -> core — functional
`plugins/notion/client/Imports.tsx:6`
```ts
import env from "@shared/env";
```
Shared runtime environment object (implementation).

## Tally

| Level | Count |
|---|---|
| contract | 0 |
| model | 6 (sites 5, 7, 11, 17, 18, 19) |
| functional | 14 |
| intrusive | 0 |

ISI = contract / total = 0 / 20 = **0.0** (sample_size 20, verified_share 1.0).
The sample saturates at model/functional coupling into the residual core: plugins
integrate by importing core's AR models, middlewares, policies, error classes, and
utilities directly. Zero contract-level sites is the control finding (protocol step
9), not a sampling artifact: outline exposes no integration-specific contracts
between plugins and core; the only contract-like surface (the PluginManager Hook
registry) is wired in the plugin->core direction through the same direct imports and
is counted as a string/registry channel, not sampled edges.
