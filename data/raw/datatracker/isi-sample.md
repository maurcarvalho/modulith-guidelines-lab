# ISI sample: ietf-tools/datatracker

- URL: https://github.com/ietf-tools/datatracker.git
- SHA: a828b395dd0c275ae2b1e9ab6ac4e0343f7708d0
- Clone date: 2026-07-17
- Sampling: fixed two-stage design (protocol step 9), seed 20260718, drawn by
  `data/raw/datatracker/isi_draw.py` from `data/raw/datatracker/sites.jsonl`
  (1,221 grimp cross-module import sites; tests and migrations excluded at
  graph build). Module pairs drawn with probability proportional to
  reference-site weight, then one uniform-random site within the pair;
  duplicate sites redrawn.
- Classification: Khononov's four levels (contract / model / functional /
  intrusive). LLM first pass (this log); every snippet verified line-by-line
  against the pinned tree by the evaluator; researcher spot-verification per
  the lab's AI-use controls.

## Classification rule for this ecosystem (logged before classifying)

- **model**: importing/querying another app's Django ORM models (shared
  persistent business model; schema changes ripple).
- **functional**: importing another domain app's business functions, forms,
  views, or template tags (shared business behavior).
- **contract**: importing a stable, integration-intended, domain-free surface:
  the ietf.api tastypie base classes and per-app `resources.py` serializer
  resources (serialization contracts), and ietf.utils infrastructure helpers
  (no business knowledge, implementation-hiding).
- **intrusive**: reaching into private/underscored internals or monkeypatching.

## Sites

### 1. utils -> doc — ietf/utils/markdown.py:14 — FUNCTIONAL
```python
from ietf.doc.templatetags.ietf_filters import urlize_ietf_docs
# use (line 36): return urlize_ietf_docs(linkify(text))
```
The shared utility library reaches back into the doc app's template-tag
business logic (inverted infra->domain dependency; this import puts utils in
the 24-module SCC).

### 2. submit -> doc — ietf/submit/views.py:24 — FUNCTIONAL
```python
from ietf.doc.forms import ExtResourceForm
# use (line 419): extresources_form = ExtResourceForm(...)
```
Reuses doc's form (validation + behavior), not just data.

### 3. group -> person — ietf/group/resources.py:171 — CONTRACT
```python
from ietf.person.resources import PersonResource
# use (line 25): ad = ToOneField(PersonResource, 'ad', null=True)
```
Tastypie serializer resource wiring: integration through the API-resource
contract layer.

### 4. dbtemplate -> utils — ietf/dbtemplate/models.py:11 — CONTRACT
```python
from ietf.utils.models import ForeignKey
# use (line 25): type = ForeignKey( DBTemplateTypeName, )
```
Shared FK wrapper (utils' stable infra abstraction over django's ForeignKey).

### 5. community -> utils — ietf/community/models.py:10 — CONTRACT
```python
from ietf.utils.models import ForeignKey
# use (line 14): person = ForeignKey(Person, blank=True, null=True)
```
Same shared FK wrapper.

### 6. submit -> utils — ietf/submit/parsers/base.py:13 — CONTRACT
```python
from ietf.utils.timezone import date_today
# use (line 64): self.parsed_info.metadata.submission_date = date_today()
```
Domain-free timezone helper.

### 7. community -> doc — ietf/community/models.py:7 — MODEL
```python
from ietf.doc.models import Document, State
# use (line 16): added_docs = models.ManyToManyField(Document)
```
Schema-level coupling: community's tables FK/M2M into doc's models.

### 8. doc -> mailtrigger — ietf/doc/utils_charter.py:26 — FUNCTIONAL
```python
from ietf.mailtrigger.utils import gather_address_lists
# use (line 188): addrs = gather_address_lists('ballot_approved_charter', doc=charter, group=group).as_strings(...)
```
Business function of the mailtrigger subsystem, dispatched by string slug
(the slug channel is counted in string_reference_channels).

### 9. doc -> mailtrigger — ietf/doc/views_review.py:54 — FUNCTIONAL
```python
from ietf.mailtrigger.utils import gather_address_lists
# use (line 927): (to, cc) = gather_address_lists('review_notify_ad', review_req=assignment.review_request).as_strings()
```
Same slug-dispatched business function.

### 10. secr-telechat -> name — ietf/secr/telechat/forms.py:5 — MODEL
```python
from ietf.name.models import BallotPositionName, DocTagName
# use (line 22): position = forms.ModelChoiceField(queryset=BallotPositionName.objects.all(), ...)
```
Direct ORM querying of another app's reference-data models.

### 11. nomcom -> group — ietf/nomcom/views.py:29 — MODEL
```python
from ietf.group.models import Group, GroupEvent, Role
# use (line 56): nomcom_list = Group.objects.filter(type__slug='nomcom').order_by('acronym')
```
Direct ORM querying of group's business model.

### 12. review -> ietfauth — ietf/review/utils.py:28 — FUNCTIONAL
```python
from ietf.ietfauth.utils import has_role, is_authorized_in_doc_stream
# use (line 58): return (is_authorized_in_doc_stream(user, doc) ...)
```
Authorization business logic of the ietfauth app.

### 13. doc -> utils — ietf/doc/views_bofreq.py:28 — CONTRACT
```python
from ietf.utils.textupload import get_cleaned_text_file_content
# use (line 68): content = get_cleaned_text_file_content(self.cleaned_data["bofreq_file"])
```
Domain-free upload-sanitizing helper.

### 14. community -> person — ietf/community/models.py:9 — MODEL
```python
from ietf.person.models import Person, Email
# use (line 14): person = ForeignKey(Person, blank=True, null=True)
```
Schema-level FK into person's models.

### 15. ipr -> name — ietf/ipr/resources.py:242 — CONTRACT
```python
from ietf.name.resources import IprEventTypeNameResource
# use (line 244): type = ToOneField(IprEventTypeNameResource, 'type')
```
Serializer-resource contract wiring.

### 16. group -> doc — ietf/group/views.py:74 — FUNCTIONAL
```python
from ietf.doc.templatetags.ietf_filters import clean_whitespace
# use (line 550): rows.append("\t".join((d.prefix, name, clean_whitespace(d.title))))
```
Another domain app's template-tag helper used as a library function.

### 17. nomcom -> api — ietf/nomcom/resources.py:7 — CONTRACT
```python
from ietf.api import ToOneField
# use (line 19): group = ToOneField(GroupResource, 'group')
```
API framework base class (integration-intended surface).

### 18. redirects -> api — ietf/redirects/resources.py:6 — CONTRACT
```python
from ietf.api import ModelResource
# use (line 16): class RedirectResource(ModelResource):
```
API framework base class.

### 19. meeting -> group — ietf/meeting/forms.py:26 — FUNCTIONAL
```python
from ietf.group.utils import groups_managed_by
# use (line 219): queryset = groups_managed_by(...)
```
Business function of the group app.

### 20. doc -> name — ietf/doc/views_stats.py:16 — MODEL
```python
from ietf.name.models import DocTypeName
# use (line 64): alltypes = DocTypeName.objects.exclude(slug__in='draft').order_by('name')
```
Direct ORM querying of name's reference-data model.

## Tally

| Level | Count | Sites |
|---|---|---|
| contract | 8 | 3, 4, 5, 6, 13, 15, 17, 18 |
| model | 5 | 7, 10, 11, 14, 20 |
| functional | 7 | 1, 2, 8, 9, 12, 16, 19 |
| intrusive | 0 | — |

**ISI = 8/20 = 0.40** (paper default >= 0.8: fails).

Reading note: the contract-level hits split into two families, tastypie
serializer-resource wiring (3, 15, 17, 18) and utils infrastructure helpers
(4, 5, 6, 13). Every contract-level site that is not utils-infrastructure is
part of the auto-generated API layer; among domain-to-domain sites the sample
contains no dedicated integration contract at all, only model (5) and
functional (7) coupling. This saturation pattern is a control finding, not a
sampling problem.
