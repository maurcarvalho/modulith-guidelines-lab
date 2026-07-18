# ISI sample: zulip/zulip

- Clone URL: https://github.com/zulip/zulip.git
- Pinned SHA: 7b3d58146f52c752c5d8cde3bd4e9ed0cd6daed0
- Clone date: 2026-07-17
- Design: protocol step 9 two-stage sample; 20 sites; stage 1 draws module pairs
  with probability proportional to import-site weight (weights in
  `data/raw/zulip/graph.json` / `isi-drawn.json`, 399 cross-module sites total),
  stage 2 uniform-random non-test site within the pair (without replacement
  within a pair). Seed 20260718 (`data/raw/zulip/isi_draw.py`).
- Classification: Khononov's four integration-strength levels. Rubric applied
  uniformly: **contract** = import of an integration-purposed, stability-managed
  interface (versioned schema/DTO defined for cross-module use); **model** =
  direct import of another module's Django ORM models, domain accessors, or
  domain constants; **functional** = import of another module's business
  actions or shared functionality/utilities (callable behavior); **intrusive** =
  import of internals not meant for cross-module use (another module's view
  layer, middleware, logger objects, private state). Every site's usage was
  opened and read in the importer file (verified_share 1.0).

## Result

| Level | Count |
|---|---|
| contract | 0 |
| model | 6 |
| functional | 11 |
| intrusive | 3 |

**ISI = contract / total = 0 / 20 = 0.0**

## Sites

1. **zilencer -> zerver-core** | `zilencer/management/commands/profile_request.py:14`
   `from zerver.middleware import LogRequests`; usage L37: `response = LogRequests(get_response)(request)`
   (instantiates the core's request-logging middleware to simulate the middleware
   stack in a profiling command). Middleware is core-internal plumbing, not an
   integration surface. **intrusive**
2. **zilencer -> zerver-core** | `zilencer/views.py:61`
   `from zerver.lib.outgoing_http import OutgoingSession`; usage L341 subclasses it
   (`class RegistrationTransferVerificationSession(OutgoingSession)`). Designed
   shared base class for outbound HTTP; cross-module implementation inheritance
   noted. **functional**
3. **corporate -> zerver-core** | `corporate/views/portico.py:20`
   `from zerver.lib.github import (InvalidPlatformError, get_latest_github_release_download_link_for_platform)`;
   usage L54/L56 calls the function and catches the exception. Shared behavior.
   **functional**
4. **analytics -> zerver-core** | `analytics/views/stats.py:36`
   `from zerver.lib.timestamp import convert_to_UTC`; usage L430. Shared utility
   behavior. **functional**
5. **analytics -> zerver-core** | `analytics/management/commands/populate_analytics_db.py:25`
   `from zerver.lib.stream_subscription import create_stream_subscription`; usage
   L133 invokes the core business action. **functional**
6. **zilencer -> zerver-core** | `zilencer/management/commands/populate_db.py:45`
   `from zerver.lib.bulk_create import bulk_create_streams`; usage L728. Core
   business action. **functional**
7. **analytics -> zerver-core** | `analytics/management/commands/populate_analytics_db.py:23`
   `from zerver.lib.storage import static_path`; usage L149. Shared utility.
   **functional**
8. **corporate -> analytics** | `corporate/lib/activity.py:135`
   `from analytics.views.stats import stats_for_realm`; usage L137
   `reverse(stats_for_realm, ...)`: imports another app's VIEW callable (for URL
   reversal). Presentation-layer internals of another module used as a reference
   token; not a designed integration point. **intrusive**
9. **corporate -> confirmation** | `corporate/views/remote_billing_page.py:19`
   `from confirmation.models import (Confirmation, ConfirmationKeyError, ...)`;
   usage L415/L457 passes `Confirmation.REMOTE_REALM_BILLING_LEGACY_LOGIN` type
   constants and ORM helpers. Direct domain-model sharing. **model**
10. **zilencer -> zerver-core** | `zilencer/management/commands/populate_db.py:55`
    `from zerver.lib.stream_color import STREAM_ASSIGNMENT_COLORS`; usage L184.
    Domain constant of the core. **model**
11. **zilencer -> zerver-core** | `zilencer/management/commands/populate_db.py:83`
    `from zerver.models.clients import get_client`; usage L918/L928: cached domain
    accessor returning core ORM entities. **model**
12. **zilencer -> zerver-core** | `zilencer/management/commands/populate_db.py:28`
    `from zerver.actions.custom_profile_fields import (do_update_user_custom_profile_data_if_changed, try_add_realm_custom_profile_field)`;
    usage L835. Core business actions. **functional**
13. **corporate -> zerver-core** | `corporate/lib/stripe.py:46`
    `from zerver.lib.cache import cache_with_key, get_realm_seat_count_cache_key`;
    usage L148 decorates a corporate function with the core's cache-key scheme.
    Shared infrastructure functionality (the key scheme is exported by the core's
    cache lib); borderline with intrusive, classified by dominant use. **functional**
14. **corporate -> zerver-core** | `corporate/lib/stripe.py:4491`
    `from zerver.actions.realm_settings import do_change_realm_plan_type` (lazy,
    function-local); usage L4509 invokes the core business action. **functional**
15. **zilencer -> zerver-core** | `zilencer/management/commands/populate_db.py:51`
    `from zerver.lib.push_notifications import logger as push_notifications_logger`;
    usage L369/L1275 MUTATES the core module's logger state
    (`push_notifications_logger.disabled = True/False`). Private internal state.
    **intrusive**
16. **corporate -> zerver-core** | `corporate/views/upgrade.py:17`
    `from zerver.lib.response import json_success`; usage L57. Shared response
    helper. **functional**
17. **corporate -> zerver-core** | `corporate/lib/activity.py:21`
    `from zerver.models import Realm`; used throughout for ORM queries. Direct
    domain-model coupling. **model**
18. **zerver-core -> confirmation** | `zerver/views/development/registration.py:7`
    `from confirmation.models import Confirmation, create_confirmation_link`; usage
    L49/L69. Direct domain-model coupling (dev-only view; the file is in the
    non-test source tree). **model**
19. **corporate -> zilencer** | `corporate/views/billing_page.py:23`
    `from zilencer.models import RemoteRealm, RemoteZulipServer`; usage L97+ type
    positions and ORM access. Cross-satellite domain-model coupling. **model**
20. **zilencer -> zerver-core** | `zilencer/management/commands/populate_db.py:53`
    `from zerver.lib.server_initialization import create_internal_realm, create_users`;
    usage L401/L586. Core business actions. **functional**

## Reading

Zero contract-level sites: no cross-app dependency in the sample goes through an
integration-purposed interface; satellites consume the core's domain model,
business actions, and in three cases its internals directly. The saturation at
model/functional (17/20) with intrusive present (3/20) is the finding: the Django
app boundary carries no contract discipline in this codebase. Zulip's genuinely
versioned contract (API feature level 507, `zerver/lib/event_schema.py`) faces
external clients, not the inter-app seams, and no drawn site touches it.
