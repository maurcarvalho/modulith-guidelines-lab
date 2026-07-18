# ISI sample: wagtail/wagtail

- Repo: wagtail/wagtail
- Clone URL: https://github.com/wagtail/wagtail.git
- Pinned SHA: af68909d2ee1408c1035ac028e7d552d51a605fd
- Clone date: 2026-07-17
- Group: B (app-modular Django CMS; ground truth = Django AppConfig app packages)
- Design: protocol step 9 fixed two-stage sampling. Stage 1: module pairs drawn with
  probability proportional to reference-site weight (grimp import-site counts,
  `pair_site_weights` in data/raw/wagtail/graph.json). Stage 2: one uniform-random
  site within the drawn pair. Sites come from `data/raw/wagtail/graph_sites.json`
  (graph scope already excludes tests/migrations/locale, so every site is non-test
  by construction; residual `shared` pairs excluded). Seed 20260718, n=20 (inline
  sampler recorded in commands.sh; drawn sites frozen in
  data/raw/wagtail/isi_sample_sites.json).
- Classification: Khononov four levels. Rules applied uniformly for this repo:
  **contract** = import of a surface wagtail's own documentation publishes as an
  integration/extension point (the `wagtail.hooks` registry, docs/reference/hooks.md;
  the versioned `wagtail.api.v2` endpoint/serializer framework; imports shown
  verbatim in docs such as `register_form_field_override` in
  docs/advanced_topics/customization/page_editing_interface.md). **model** = direct
  import of another app's ORM models or model mixins. **functional** = invocation of
  another app's helpers, permission policies, or view machinery not published as an
  extension surface. **intrusive** = deep import of an internal implementation
  namespace with no documentation trail.
- First pass: LLM evaluator (this agent), per lab AI-use controls; researcher
  verification of a 10% subsample pending at FINDINGS stage (verified_share 0.0 at
  time of writing).

## Tally

| Level | Sites |
|---|---|
| contract | 4 |
| model | 6 |
| functional | 9 |
| intrusive | 1 |

ISI = contract / total = **4/20 = 0.20**. The sample is dominated by model coupling
to `core` (direct `wagtail.models` imports: Page, Collection, Task, Workflow, the
DraftState/Lockable/Workflow mixins) and functional coupling to core/admin helper
namespaces (`wagtail.coreutils`, `wagtail.permissions`, `wagtail.permission_policies`,
admin generic-view machinery). The deliberately published integration surfaces
(hooks registry, versioned api/v2 framework, documented form-field override
registration) appear but carry a minority of the reference mass: inside the
platform, apps integrate against each other's models and helpers, not against the
extension contract wagtail publishes to third-party code.

## Sites and classifications

### Site 1: users -> core (wagtail/users/permission_order.py:3) — functional
`from wagtail.coreutils import resolve_model_string`
Helper-function invocation; `coreutils` is core's utility namespace, not a
documented surface (no docs/ hits). Functional.

### Site 2: snippets -> admin (wagtail/snippets/views/snippets.py:27) — functional
`from wagtail.admin.views.generic.preview import (PreviewOnCreate, PreviewOnEdit, ...)`
Direct reuse of admin's generic preview view classes. The documented extension route
is the viewset layer (docs/extending/generic_views.md documents
`wagtail.admin.viewsets.model`); the underlying `views.generic.preview` classes have
only a release-note mention. Behavior reuse below the published surface: functional.

### Site 3: admin -> users (wagtail/admin/templatetags/wagtailadmin_tags.py:61) — functional
`from wagtail.users.utils import get_gravatar_url`
Undocumented helper invocation across the app boundary. Functional.

### Site 4: admin -> core (wagtail/admin/views/pages/choose_parent.py:14) — model
`from wagtail.models import Page`
Direct use of core's central ORM model. Model.

### Site 5: admin -> core (wagtail/admin/views/workflows.py:41) — model
`from wagtail.models import (Page, Task, TaskState, Workflow, WorkflowState, ...)`
Bulk import of core's workflow domain models. Model.

### Site 6: snippets -> core (wagtail/snippets/action_menu.py:16) — model
`from wagtail.models import DraftStateMixin, LockableMixin, WorkflowMixin`
Model mixins from core's domain model composed into snippets behavior. Model.

### Site 7: admin -> core (wagtail/admin/views/reports/page_types_usage.py:9) — functional
`from wagtail.coreutils import get_content_languages`
Undocumented core helper. Functional.

### Site 8: documents -> api (wagtail/documents/api/v2/serializers.py:3) — contract
`from wagtail.api.v2.serializers import BaseSerializer`
The api module exists to provide the platform's versioned (v2/v3) endpoint and
serializer framework; documents extends the v2 surface exactly as the framework is
designed to be extended (the pattern docs/advanced_topics/api/ documents for API
construction). Contract. (Caveat: `BaseSerializer` itself is not named in docs; the
classification rests on the versioned-API framework being the designed surface.)

### Site 9: admin -> core (wagtail/admin/views/reports/aging_pages.py:11) — functional
`from wagtail.permissions import page_permission_policy`
Invocation of core's permission-policy object (business behavior), undocumented.
Functional.

### Site 10: admin -> core (wagtail/admin/api/actions/copy_for_translation.py:13) — model
`from wagtail.models.i18n import Locale`
Direct ORM model import, via the submodule path rather than the package facade.
Model.

### Site 11: locales -> core (wagtail/locales/views.py:10) — functional
`from wagtail.coreutils import get_content_languages`
Undocumented core helper. Functional.

### Site 12: documents -> core (wagtail/documents/permissions.py:2) — functional
`from wagtail.permission_policies.collections import CollectionOwnershipPermissionPolicy`
Reusable permission-policy class instantiated for documents; behavioral reuse of
core machinery, undocumented. Functional.

### Site 13: images -> admin (wagtail/images/apps.py:21) — contract
`from wagtail.admin.forms.models import register_form_field_override`
Registration function whose exact import is published verbatim in
docs/advanced_topics/customization/page_editing_interface.md ("Globally, via
`register_form_field_override`"). A documented registration surface used as
documented. Contract.

### Site 14: admin -> core (wagtail/admin/wagtail_hooks.py:57) — model
`from wagtail.models import Collection, Page, Task, Workflow`
Direct ORM model imports. Model.

### Site 15: admin -> core (wagtail/admin/filters.py:12) — functional
`from wagtail.coreutils import get_content_languages, get_content_type_label`
Undocumented core helpers. Functional.

### Site 16: snippets -> admin (wagtail/snippets/bulk_actions/delete.py:8) — functional
`from wagtail.admin.views.bulk_action.mixins import ReferenceIndexMixin`
Internal mixin of admin's bulk-action views (no docs/ hits; the documented bulk
action extension point is a different class). Behavior reuse of internals that are
at least package-visible: functional (borderline intrusive).

### Site 17: admin -> core (wagtail/admin/views/collections.py:5) — contract
`from wagtail import hooks`
The hooks registry is THE published integration mechanism of the platform
(docs/reference/hooks.md). Contract.

### Site 18: admin -> core (wagtail/admin/views/pages/revisions.py:21) — model
`from wagtail.models import Page`
Direct ORM model import. Model.

### Site 19: contrib_settings -> core (wagtail/contrib/settings/registry.py:6) — contract
`from wagtail import hooks`
Hooks registry consumption (registers settings menu items the documented way).
Contract.

### Site 20: images -> admin (wagtail/images/rich_text/contentstate.py:7) — intrusive
`from wagtail.admin.rich_text.converters.contentstate_models import Entity`
Deep import of admin's Draftail contentstate converter internals; the namespace has
zero documentation trail and models the converter's private wire format. Intrusive.
