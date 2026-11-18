# ISI sample: netbox-community/netbox

- URL: https://github.com/netbox-community/netbox.git
- SHA: 5d05fcc9832b6e039c174ab8afbaa2a9b1ad3579
- Clone date: 2026-07-17
- Role: held-out replication subject (analysis/EXTENSION-PLAN.md, E1), group B.
- Sampling: fixed two-stage design (protocol step 9), seed 20261118, drawn by
  `data/raw/netbox/isi_draw.py` from `data/raw/netbox/sites.jsonl` (1,824 grimp
  cross-module import sites over 100 module pairs; tests/ and migrations/ excluded
  at graph build). Module pairs drawn with probability proportional to
  reference-site weight, then one uniform-random site within the pair; duplicate
  sites redrawn. Drawn sites frozen in `data/raw/netbox/isi-drawn.json`.
- Classification: decision tree of `analysis/ISI_Classification_Rulebook.md`
  Section 2 (Q1 intrusive, Q2 functional, Q3 model, Q4/Q4a contract with the depth
  tie-break), including the Section 4 shared-utility convention. LLM first pass
  only; no researcher verification (`verified_share` 0.0). Provisional by
  construction.

## How the tree was applied on this repository (logged before classifying)

- **Q3 model**: the consumer imports another app's Django ORM models or the choice
  constants that are part of that app's domain model.
- **Q2 functional**: the consumer shares business behavior with another domain
  app: writes its rows under a business rule, or inherits a mixin whose content is
  a specific domain feature.
- **Q4 contract**: (a) the base classes and components that the project publishes
  as its plugin development API under `docs/plugins/development/` (a dedicated,
  documented integration surface; the docs trail is cited per site); (b) API
  schema types (DRF serializers in nested/brief form, GraphQL enums) that are a
  model of the model; (c) domain-free helpers and framework plumbing with no
  business rule (Section 4 convention; Q4 default leaf).
- **Q4a demotion**: an API type that mirrors the ORM model one to one is model
  coupling, not contract.
- **Q1 intrusive**: private or underscored internals, monkeypatching.

## Tally

| Level | Sites | Site numbers |
|---|---|---|
| contract | 14 | 2, 4, 5, 6, 7, 8, 9, 11, 12, 13, 14, 16, 17, 20 |
| model | 4 | 1, 15, 18, 19 |
| functional | 2 | 3, 10 |
| intrusive | 0 | |

ISI = contract / total = **14/20 = 0.70**.

Composition note: 12 of the 20 drawn sites (60%) target the residual
`netbox_project` kernel (its share of the site weight is 663 of 1,824 sites, 36%);
11 of those 12 are contract-level, 7 of them through the documented plugin API
(5, 11, 12, 13, 14, 16, 17). Among the 8 sites whose target is a named app (1, 2,
9, 10, 15, 18, 19, 20), 3 are contract (2, 9, 20). Sensitivity: if the five
contract calls that rest on the Section 4 convention or the Q4 default leaf rather
than on a documented surface (6, 7, 8, 9, 20) were read as functional,
ISI would be 9/20 = 0.45. Section 4 convention sites proper: 7, 9, 20.

## Sites

### 1. vpn -> dcim | netbox/vpn/forms/bulk_import.py:4 | MODEL
```python
from dcim.models import Device, Interface
# use (L86, L125): queryset=Device.objects.all(); Interface.objects.filter(...)
```
Q3: queries another app's ORM models directly (connascence of name/type).

### 2. extras -> core | netbox/extras/api/serializers_/configcontexts.py:3 | CONTRACT
```python
from core.api.serializers_.data import DataFileSerializer, DataSourceSerializer
# use (L25-L32): data_source = DataSourceSerializer(nested=True, required=False)
```
Q4/Q4a: consumes core's REST serializer in nested form, which exposes only
`brief_fields = ('id', 'url', 'display', 'name', 'description')` of 20 fields: an
integration model that hides the implementation model.

### 3. users -> netbox_project | netbox/users/forms/filtersets.py:5 | FUNCTIONAL
```python
from netbox.forms.mixins import SavedFiltersMixin
# use (L113): class TokenFilterForm(SavedFiltersMixin, FilterForm)
```
Q2: the mixin is not in the plugin docs and carries a domain feature (a
`filter_id` field bound to `extras.SavedFilter` querysets); the form inherits the
saved-filter behavior rather than calling an interface.

### 4. extras -> netbox_project | netbox/extras/graphql/filters.py:26 | CONTRACT
```python
    from netbox.graphql.enums import ColorEnum      # under TYPE_CHECKING
# use (L376): color: BaseFilterLookup[Annotated['ColorEnum', strawberry.lazy('netbox.graphql.enums')]]
```
Q4: a GraphQL schema enum (`strawberry.enum(ColorChoices.as_enum(prefix='color'))`),
exported in `__all__`; an API-schema type, connascence of name.

### 5. tenancy -> netbox_project | netbox/tenancy/forms/bulk_edit.py:4 | CONTRACT
```python
from netbox.forms import (
    NestedGroupModelBulkEditForm, NetBoxModelBulkEditForm,
    OrganizationalModelBulkEditForm, PrimaryModelBulkEditForm,
)
# use (L31, L42, ...): class TenantGroupBulkEditForm(NestedGroupModelBulkEditForm)
```
Q4: documented plugin API base classes (docs/plugins/development/forms.md).

### 6. dcim -> netbox_project | netbox/dcim/views.py:21 | CONTRACT
```python
from netbox.object_actions import *
# use (L81): actions = (EditObject, DeleteObject, BulkEdit, BulkRename, BulkDelete)
```
Q4: declarative action descriptors with an explicit `__all__`, announced as a
registration point in docs/release-notes/version-4.4.md (#19735). Not in the
plugin development docs; wildcard import. Borderline, moderate confidence.

### 7. account -> netbox_project | netbox/account/views.py:27 | CONTRACT
```python
from netbox.authentication import get_auth_backend_display, get_saml_idps
# use (L55, L74): display_name, icon_source = get_auth_backend_display(name); get_saml_idps()
```
Section 4 convention: configuration lookups passing and returning plain values
(a string in, a name/icon tuple out); no business rule.

### 8. extras -> netbox_project | netbox/extras/api/serializers_/notifications.py:5 | CONTRACT
```python
from netbox.api.serializers import ChangeLogMessageSerializer, ValidatedModelSerializer
# use (L16, L31): class NotificationSerializer(ValidatedModelSerializer)
```
Q4 default leaf: kernel serializer bases (full_clean enforcement, a write-only
changelog message field); framework plumbing without a business rule. These two
bases are not named in the plugin docs (their sibling `NetBoxModelSerializer` is),
and the coupling is implementation inheritance. Borderline, moderate confidence.

### 9. dcim -> utilities | netbox/dcim/forms/bulk_create.py:9 | CONTRACT
```python
from utilities.forms.mixins import BackgroundJobMixin
# use (L31): class DeviceBulkAddComponentForm(BackgroundJobMixin, ChangelogMessageMixin, ...)
```
Section 4 convention: a domain-free form mixin that adds one boolean
`background_job` field; no business rule. Inheritance rather than a call, so
borderline.

### 10. ipam -> virtualization | netbox/ipam/signals.py:5 | FUNCTIONAL
```python
from virtualization.models import VirtualMachine
# use (L63-L66, in a pre_delete receiver on IPAddress):
#   if virtualmachine := VirtualMachine.objects.filter(**{field_name: instance}).first():
#       virtualmachine.snapshot(); setattr(virtualmachine, field_name, None); virtualmachine.save()
```
Q2: ipam writes virtualization's rows to uphold a shared invariant (a deleted IP
must stop being a VM's primary IP); transactional degree.

### 11. dcim -> netbox_project | netbox/dcim/api/serializers_/platforms.py:5 | CONTRACT
```python
from netbox.api.serializers import NestedGroupModelSerializer
# use (L15): class PlatformSerializer(NestedGroupModelSerializer)
```
Q4: documented plugin API base class (docs/plugins/development/rest-api.md).

### 12. dcim -> netbox_project | netbox/dcim/api/serializers_/sites.py:9 | CONTRACT
```python
from netbox.api.serializers import NestedGroupModelSerializer, PrimaryModelSerializer
# use (L22, L50): class RegionSerializer(NestedGroupModelSerializer); class SiteSerializer(PrimaryModelSerializer)
```
Q4: documented plugin API base classes (docs/plugins/development/rest-api.md).

### 13. core -> netbox_project | netbox/core/models/object_types.py:13 | CONTRACT
```python
from netbox.plugins import PluginConfig
# use (L238): return isinstance(model._meta.app_config, PluginConfig)
```
Q4: type check against the documented plugin entry-point class
(docs/plugins/development/index.md); connascence of type.

### 14. dcim -> netbox_project | netbox/dcim/ui/panels.py:4 | CONTRACT
```python
from netbox.ui import actions, attrs, panels
# use (L7-L10): class SitePanel(panels.ObjectAttributesPanel): name = attrs.TextAttr('name')
```
Q4: documented declarative UI component API
(docs/plugins/development/ui-components.md).

### 15. vpn -> core | netbox/vpn/filtersets.py:5 | MODEL
```python
from core.models import ObjectType
# use (L474): queryset=ObjectType.objects.all()
```
Q3: queries core's ORM model directly (Q3 precedes Q4, so the fact that plugins
may also use ObjectType does not lift it).

### 16. wireless -> netbox_project | netbox/wireless/forms/filtersets.py:7 | CONTRACT
```python
from netbox.forms import NestedGroupModelFilterSetForm, PrimaryModelFilterSetForm
# use (L22, L37): class WirelessLANGroupFilterForm(NestedGroupModelFilterSetForm)
```
Q4: documented plugin API base classes (docs/plugins/development/forms.md).

### 17. vpn -> netbox_project | netbox/vpn/api/views.py:3 | CONTRACT
```python
from netbox.api.viewsets import NetBoxModelViewSet
# use (L36): class TunnelGroupViewSet(NetBoxModelViewSet)
```
Q4: documented plugin API base class (docs/plugins/development/rest-api.md).

### 18. virtualization -> ipam | netbox/virtualization/graphql/types.py:7 | MODEL
```python
from ipam.graphql.mixins import IPAddressesMixin, VLANGroupsMixin
# use (L55, L140): class ClusterType(ContactsMixin, VLANGroupsMixin, PrimaryObjectType)
# mixin body: ip_addresses: list[Annotated["IPAddressType", strawberry.lazy('ipam.graphql.types')]]
```
Q4a demotion: the mixins embed ipam's GraphQL types, which are generated from the
ORM models with two or three fields excluded
(`@strawberry_django.type(models.IPAddress, exclude=[...])`): a near one-to-one
mirror of the implementation model. Borderline with contract.

### 19. utilities -> core | netbox/utilities/testing/api.py:38 | MODEL
```python
from core.choices import ObjectChangeActionChoices
# use (L332): action=ObjectChangeActionChoices.ACTION_CREATE
```
Q3: the shared helper library reads the choice constants of core's ObjectChange
model (connascence of meaning). The file is a shipped test-support helper under
`utilities/testing/`, inside the frozen map scope (only `tests/` dirs are excluded).

### 20. circuits -> utilities | netbox/circuits/views.py:14 | CONTRACT
```python
from utilities.query import count_related
# use (L29): count_circuits=count_related(Circuit, 'provider')
```
Section 4 convention: a domain-free ORM helper (builds a counting subquery from a
model class and a field name); no business rule.
