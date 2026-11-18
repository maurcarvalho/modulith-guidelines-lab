# ISI sample: getsentry/sentry

- Clone URL: https://github.com/getsentry/sentry
- Pinned SHA: cd97a3d139ee7bbd1f8c983824435d574fd0d578
- Clone date: 2026-07-17
- Design: protocol step 9 two-stage sample, 20 sites. Stage 1 draws a module pair with probability proportional to its import-site weight (13336 cross-module sites over 276 pairs, residual pairs included); stage 2 draws one uniform-random non-test site in the pair. Seed 20261118 (`scripts/sentry_isi_sample.py`, draw in `data/raw/sentry/isi-drawn.json`).
- Classification: decision tree of `analysis/ISI_Classification_Rulebook.md` Section 2, with the Section 4 shared-utility convention. LLM first pass; the import line and its usage lines in the importer were read for every site. No author verification (`verified_share` 0.0); provisional.

## Result

| Level | Count |
|---|---|
| contract | 9 |
| model | 9 |
| functional | 2 |
| intrusive | 0 |

**ISI = contract / total = 9 / 20 = 0.45**

Six of the nine contract sites are utility-convention sites (2, 3, 9, 10, 14, 16); without the convention they would be functional and ISI would be 3 / 20 = 0.15. 17 of 20 sites have the residual `sentry_core` on one side.

## Sites

1. **uptime -> sentry_core** (pair weight 242) | `src/sentry/uptime/models.py:9`
   `from sentry.backup.scopes import RelocationScope` (imported file `src/sentry/backup/scopes.py`)
   Usage: `RelocationScope.Excluded` set as `__relocation_scope__` on three models: an enum of the backup domain model; Q3. **model**
2. **integrations -> sentry_core** (pair weight 1584) | `src/sentry/integrations/api/endpoints/organization_coding_agents.py:10`
   `from sentry.api.base import cell_silo_endpoint` (imported file `src/sentry/api/base.py`)
   Usage: `@cell_silo_endpoint` decorator on the endpoint class: domain-free platform helper; Section 4 utility convention. **contract**
3. **explore -> sentry_core** (pair weight 88) | `src/sentry/explore/endpoints/explore_saved_queries.py:11`
   `from sentry import features` (imported file `src/sentry/features/__init__.py`)
   Usage: `features.has(...)` with a flag name and organization: feature-flag helper; Section 4 utility convention. **contract**
4. **integrations -> sentry_core** (pair weight 1584) | `src/sentry/integrations/github/webhook.py:78`
   `from sentry.pr_metrics.webhooks import handle_review as pr_metrics_handle_review` (imported file `src/sentry/pr_metrics/webhooks.py`)
   Usage: `handle_review` wired into `WEBHOOK_EVENT_PROCESSORS`: another area's business handler runs inside the webhook flow in a set order; Q2 sequential. **functional**
5. **releases -> sentry_core** (pair weight 288) | `src/sentry/releases/endpoints/project_releases.py:29`
   `from sentry.apidocs.examples.release_examples import ReleaseExamples` (imported file `src/sentry/apidocs/examples/release_examples.py`)
   Usage: `ReleaseExamples.LIST_PROJECT_RELEASES` passed to the OpenAPI schema decorator: a documentation example object of the public API, not the implementation model; Q4. **contract**
6. **sentry_core -> hybridcloud** (pair weight 168) | `src/sentry/middleware/integrations/parsers/vercel.py:7`
   `from sentry.hybridcloud.outbox.category import WebhookProviderIdentifier` (imported file `src/sentry/hybridcloud/outbox/category.py`)
   Usage: `WebhookProviderIdentifier.VERCEL`: an enum of the outbox domain model; Q3. **model**
7. **sentry_apps -> sentry_core** (pair weight 430) | `src/sentry/sentry_apps/api/bases/sentryapps.py:13`
   `from sentry.api.authentication import ClientIdSecretAuthentication, JWTClientSecretAuthentication` (imported file `src/sentry/api/authentication.py`)
   Usage: `authentication_classes = (JWTClientSecretAuthentication, ClientIdSecretAuthentication)`: reuses core authentication rules as behavior; Q2. **functional**
8. **integrations -> sentry_core** (pair weight 1584) | `src/sentry/integrations/services/repository/impl.py:22`
   `from sentry.models.projectcodeowners import ProjectCodeOwners` (imported file `src/sentry/models/projectcodeowners.py`)
   Usage: `ProjectCodeOwners.objects.filter(...)`: direct ORM query on a core model; Q3. **model**
9. **feedback -> sentry_core** (pair weight 125) | `src/sentry/feedback/endpoints/error_page_embed.py:17`
   `from sentry import options as sentry_options` (imported file `src/sentry/options/__init__.py`)
   Usage: `sentry_options.get("system.url-prefix")`: config helper passing a primitive key; Section 4 utility convention. **contract**
10. **integrations -> sentry_core** (pair weight 1584) | `src/sentry/integrations/gitlab/webhooks.py:19`
   `from sentry.api.api_owners import ApiOwner` (imported file `src/sentry/api/api_owners.py`)
   Usage: `owner = ApiOwner.CODING_WORKFLOWS`: ownership-tag enum, domain-free metadata; Section 4 utility convention. **contract**
11. **sentry_core -> issues** (pair weight 182) | `src/sentry/tasks/llm_issue_detection/detection.py:17`
   `from sentry.issues.grouptype import (` (imported file `src/sentry/issues/grouptype.py`)
   Usage: seven `AIDetected*GroupType` classes mapped in `TITLE_TO_GROUP_TYPE`: the issues app's internal type model; Q3. **model**
12. **workflow_engine -> notifications** (pair weight 11) | `src/sentry/workflow_engine/migration_helpers/issue_alert_conditions.py:5`
   `from sentry.notifications.types import AssigneeTargetType` (imported file `src/sentry/notifications/types.py`)
   Usage: `AssigneeTargetType.UNASSIGNED` comparison: a domain enum of notifications; Q3. **model**
13. **integrations -> sentry_core** (pair weight 1584) | `src/sentry/integrations/api/endpoints/organization_repository_settings.py:12`
   `from sentry.models.organization import Organization` (imported file `src/sentry/models/organization.py`)
   Usage: `organization: Organization` parameter type: core ORM entity; Q3. **model**
14. **integrations -> sentry_core** (pair weight 1584) | `src/sentry/integrations/datadog/integration.py:42`
   `from sentry.shared_integrations.exceptions import IntegrationConfigurationError` (imported file `src/sentry/shared_integrations/exceptions/__init__.py`)
   Usage: `raise IntegrationConfigurationError(...)`: generic error type; Section 4 utility convention. **contract**
15. **incidents -> users** (pair weight 23) | `src/sentry/incidents/endpoints/serializers/workflow_engine_combined.py:18`
   `from sentry.users.services.user import RpcUser` (imported file `src/sentry/users/services/user/__init__.py`)
   Usage: `RpcUser` in type annotations: the users service's dedicated RPC DTO, a curated subset of the User model; Q4/Q4a encapsulates. **contract**
16. **integrations -> sentry_core** (pair weight 1584) | `src/sentry/integrations/msteams/actions/form.py:11`
   `from sentry.utils.forms import set_field_choices` (imported file `src/sentry/utils/forms.py`)
   Usage: `set_field_choices(field, choices)`: generic form helper; Section 4 utility convention. **contract**
17. **integrations -> sentry_core** (pair weight 1584) | `src/sentry/integrations/slack/message_builder/issues.py:63`
   `from sentry.services.eventstore.models import Event, GroupEvent` (imported file `src/sentry/services/eventstore/models.py`)
   Usage: `Event | GroupEvent` parameter types: eventstore's internal entities; Q3. **model**
18. **integrations -> sentry_core** (pair weight 1584) | `src/sentry/integrations/slack/utils/users.py:17`
   `from sentry.models.organization import Organization` (imported file `src/sentry/models/organization.py`)
   Usage: `Organization | RpcOrganization` parameter type; the imported name is the core ORM entity; Q3. **model**
19. **integrations -> sentry_core** (pair weight 1584) | `src/sentry/integrations/jira_server/client.py:13`
   `from sentry.identity.services.identity.model import RpcIdentity` (imported file `src/sentry/identity/services/identity/model.py`)
   Usage: `identity: RpcIdentity`: the identity service's dedicated RPC DTO; Q4/Q4a encapsulates. **contract**
20. **snuba -> incidents** (pair weight 7) | `src/sentry/snuba/tasks.py:179`
   `from sentry.incidents.models.alert_rule import AlertRule` (imported file `src/sentry/incidents/models/alert_rule.py`)
   Usage: `AlertRule.objects_with_snapshots.filter(...)`: direct ORM query on another app's model through a specific manager; Q3. **model**
