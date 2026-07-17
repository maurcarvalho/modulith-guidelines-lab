# ISI sample: wagtail/wagtail (PILOT)

SHA `af68909d2ee1408c1035ac028e7d552d51a605fd`. Sampling frame: the 67 module edges in
`graph.json`; 10 module pairs drawn with `random.seed(42)`, `random.sample(pairs, 10)`
(command in commands.sh). One dependency site classified per pair (the first
non-test import site found via ripgrep). Levels per Khononov: contract (published
integration-specific interface) / model (shared domain model or types) / functional
(shared behavior or business logic across the boundary) / intrusive (dependency on
implementation internals). LLM first pass (this agent); researcher verification
pending per protocol (pilot: 0% verified).

| # | Pair | Site | Snippet | Level |
|---|---|---|---|---|
| 1 | contrib.forms -> api | `wagtail/contrib/forms/models.py:13` | `from wagtail.api import APIField` (used to declare API-exposed fields; APIField is the documented API-integration contract class) | contract |
| 2 | admin -> snippets | `wagtail/admin/views/workflows.py:54,69` | `from wagtail.snippets.models import get_workflow_enabled_models` ... `context["workflow_enabled_models"] = get_workflow_enabled_models()` (internal registry helper, not a published integration interface) | functional |
| 3 | contrib.styleguide -> snippets | `wagtail/contrib/styleguide/views.py:29-50` | `class FakeAdminSnippetChooser(AdminSnippetChooser):` with comment "AdminSnippetChooser can't be used on non-snippet models (because it fails when constructing the...": subclassing to work around the widget's internal constructor behavior | intrusive |
| 4 | contrib.styleguide -> admin | `wagtail/contrib/styleguide/views.py:12-14` | `from wagtail.admin import messages` / `from wagtail.admin.forms.search import SearchForm` / `from wagtail.admin.rich_text import get_rich_text_editor_widget` (reuse of admin's internal forms/widgets as shared types) | model |
| 5 | utils -> core | `wagtail/utils/registry.py:4,71` | `from wagtail.coreutils import resolve_model_string` ... `self.values_by_fk_related_model[resolve_model_string(to)] = value` (behavioral helper shared across the boundary) | functional |
| 6 | api -> documents | `wagtail/api/v2/signal_handlers.py:5,38` | `from wagtail.documents import get_document_model` ... `Document = get_document_model()` (documented swappable-model accessor, published API in docs/advanced_topics/documents) | contract |
| 7 | documents -> core | `wagtail/documents/forms.py:19,30` | `from wagtail.models import Collection` ... `queryset=Collection.objects.all()` (direct shared domain model + ORM queryset) | model |
| 8 | api -> contrib.frontend_cache | `wagtail/api/v2/signal_handlers.py:4,15` | `from wagtail.contrib.frontend_cache.utils import purge_url_from_cache` ... `purge_url_from_cache(...)` (documented public utility API, docs/releases + reference) | contract |
| 9 | sites -> core | `wagtail/sites/views.py:6` | `from wagtail.models import Site` (views/forms operate directly on core's Site domain model) | model |
| 10 | core -> users | `wagtail/models/audit_log.py:22,306` | `from wagtail.users.utils import get_deleted_user_display_name` ... `return get_deleted_user_display_name(self.user_id)` (core reaching into a satellite app's undocumented utils; behavior sharing, reverse direction) | functional |

## Result

- contract: 3 (sites 1, 6, 8)
- model: 3 (sites 4, 7, 9)
- functional: 3 (sites 2, 5, 10)
- intrusive: 1 (site 3)

**ISI = contract / total = 3/10 = 0.30** (paper default gate: >= 0.8). Small pilot
sample (10 of a planned up-to-20); no sampling CI computed at n=10 per pair-first
draw; researcher verification share = 0 (pilot).
