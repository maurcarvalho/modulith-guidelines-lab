# ISI sample: saleor/saleor

- URL: https://github.com/saleor/saleor.git
- SHA: 5656e26e190fd42a022145591e01edec264ae398
- Clone date: 2026-07-17
- Sampling: fixed two-stage design (protocol step 9), seed 20261118, drawn by
  `data/raw/saleor/isi_draw.py` from `data/raw/saleor/sites.jsonl` (4,148 grimp
  cross-module import sites over the frozen 27-module map plus residual; tests
  excluded at graph build). Module pairs drawn with probability proportional to
  reference-site weight, then one uniform-random site within the pair; duplicate
  sites redrawn. Drawn sites frozen in `data/raw/saleor/isi-drawn.json`.
- Classification: decision tree of `analysis/ISI_Classification_Rulebook.md`
  (Q1 to Q4a), including the Section 4 shared-utility convention. LLM first
  pass only; `verified_share` 0.0 (held-out set, provisional by construction).
  Every snippet was read at the pinned tree (import line plus the use lines
  quoted below).

## How the tree lands in this codebase (logged before classifying)

- Q3 **model**: importing another app's Django ORM models or its domain enums
  (the data definition of that app's business model), whether queried, bound
  in a mutation `Meta.model`, or used as a type.
- Q2 **functional**: calling another domain app's business behavior where a
  change in that behavior's rules forces a coordinated change in the caller.
- Q4 **contract**: a vocabulary published for integration (webhook event-name
  registry, API error-code enums), or a domain-free helper passing plain
  values (Section 4 utility convention, marked `utility`).
- Q1 **intrusive**: underscored internals, monkeypatching, reflection.

## Sites

### 1. plugins -> project: saleor/plugins/avatax/tasks.py:4: CONTRACT (name; utility)
```python
from ...celeryconf import app
# use (line 15): @app.task(autoretry_for=(TaxError,), retry_backoff=30, ...)
```
Q1 no, Q2 no, Q3 no. The Celery application handle is domain-free framework
configuration; registering a task on it shares no business rule. Section 4
convention: contract at connascence of name.

### 2. graphql -> core: saleor/graphql/account/mutations/authentication/request_password_reset.py:9: CONTRACT (name; utility)
```python
from .....core.utils.url import validate_storefront_url
# use (line 67): validate_storefront_url(redirect_url)
```
Domain-free URL and allowed-host validation helper taking a string and raising
a generic validation error. Section 4 convention.

### 3. graphql -> webhook: saleor/graphql/checkout/mutations/checkout_billing_address_update.py:8: CONTRACT (name)
```python
from ....webhook.event_types import WebhookEventAsyncType
# use (line 62):  type=WebhookEventAsyncType.CHECKOUT_UPDATED,
# use (line 118): event_name=WebhookEventAsyncType.CHECKOUT_UPDATED,
```
Q1 to Q3 no. The event-type registry is a published vocabulary of event names
intended for cross-module use; the consumer references one name. Q4 dedicated
integration model, connascence of name.

### 4. graphql -> discount: saleor/graphql/translations/mutations/promotion_rule_translate.py:3: MODEL (type)
```python
from ....discount import models as discount_models
# use (line 36): model = discount_models.PromotionRule
```
Q3: the mutation binds discount's ORM entity directly.

### 5. graphql -> tax: saleor/graphql/tax/mutations/tax_country_configuration_delete.py:7: MODEL (type)
```python
from ....tax import error_codes, models
# use (line 16): error_codes.TaxCountryConfigurationDeleteErrorCode
# use (line 50): rates = models.TaxClassCountryRate.objects.filter(country=country_code)
```
Q3: queries tax's ORM table. The error-code enum alone would be contract; the
site carries the stronger reference.

### 6. graphql -> account: saleor/graphql/account/bulk_mutations/customer_bulk_delete.py:4: MODEL (type)
```python
from ....account import models
# use (line 39): model = models.User
```
Q3: ORM entity bound in the mutation Meta.

### 7. graphql -> attribute: saleor/graphql/page/mutations/page_attribute_assign.py:6: MODEL (meaning)
```python
from ....attribute import AttributeType, models
# use (line 50): invalid_attributes = models.Attribute.objects.filter(pk__in=attr_pks).exclude(
# use (line 51):     type=AttributeType.PAGE_TYPE
# use (line 67): assigned_attrs = models.Attribute.objects.get_assigned_page_type_attributes(
```
Q3: queries attribute's ORM model and interprets its `type` field values.

### 8. checkout -> discount: saleor/checkout/base_calculations.py:15: MODEL (meaning)
```python
from ..discount import VoucherType
# use (line 100): checkout_info.voucher.type == VoucherType.SHIPPING
# use (line 245): or voucher.type in [VoucherType.SHIPPING, VoucherType.SPECIFIC_PRODUCT]
```
Q2 considered: the checkout calculation branches on voucher kinds, so a new
voucher kind would reach this file. The reference itself is to discount's data
definition (an enum of its model's field values), not to shared behavior, so
the data-versus-behavior line (rulebook Section 4) places it at Q3, connascence
of meaning. Borderline with functional; logged as such.

### 9. graphql -> app: saleor/graphql/app/mutations/app_update.py:5: CONTRACT (name)
```python
from ....app.error_codes import AppErrorCode
# use (line 56): code = AppErrorCode.OUT_OF_SCOPE_APP.value
```
Q3 no (not the app's entity model). The error-code enum is a vocabulary
published for the API error surface; Q4, connascence of name.

### 10. graphql -> webhook: saleor/graphql/order/mutations/order_fulfill.py:13: CONTRACT (name)
```python
from ....webhook.event_types import WebhookEventAsyncType
# use (lines 110-122): type=WebhookEventAsyncType.FULFILLMENT_CREATED, ORDER_FULFILLED, ...
```
Same reading as site 3: published event-name registry.

### 11. shipping -> webhook: saleor/shipping/webhooks/shared.py:15: FUNCTIONAL (sequential)
```python
from ...webhook.transport.synchronous.transport import (
    trigger_webhook_sync_promise,
    trigger_webhook_sync_promise_if_not_cached,
)
# use (line 106): response_promise = trigger_webhook_sync_promise_if_not_cached(
#     event_type=event_type, static_payload=static_payload, webhook=webhook,
#     cache_data=cache_data, ..., cache_timeout=CACHE_EXCLUDED_SHIPPING_TIME, requestor=requestor)
# use (line 118): response_promise = trigger_webhook_sync_promise(...)
```
Q2 yes: the caller chooses between the cached and the denormalized delivery
flow and passes webhook ORM instances, cache data, and timeouts; a change in
the transport's delivery or caching rules must be made in both places.

### 12. graphql -> app: saleor/graphql/app/mutations/app_delete_failed_installation.py:4: MODEL (type)
```python
from ....app import models
# use (line 22): model = models.AppInstallation
```
Q3: ORM entity bound in the mutation Meta.

### 13. graphql -> attribute: saleor/graphql/attribute/mutations/attribute_value_create.py:4: MODEL (meaning)
```python
from ....attribute import AttributeInputType
# use (line 66): is_swatch_attr = input_type == AttributeInputType.SWATCH
```
Q3: enum of the attribute model's field values, interpreted by the consumer.

### 14. core -> permission: saleor/core/jwt.py:16: MODEL (type)
```python
from ..permission.models import Permission
# use (line 173): permissions: Iterable["Permission"],
# use (line 177): app_permission_enums = get_permission_names(permissions)
```
Q3: the shared infrastructure module takes permission's ORM entity as a
parameter type.

### 15. graphql -> attribute: saleor/graphql/translations/mutations/attribute_bulk_translate.py:5: MODEL (type)
```python
from ....attribute import models
# use (line 73): base_model = models.Attribute
# use (line 74): translation_model = models.AttributeTranslation
```
Q3: ORM entities bound as the mutation's base and translation models.

### 16. plugins -> product: saleor/plugins/avatax/plugin.py:22: MODEL (type)
```python
from ...product.models import ProductType
# use (line 893): if isinstance(obj, ProductType):
```
Q3: type test against product's ORM entity.

### 17. webhook -> core: saleor/webhook/transport/synchronous/transport.py:19: CONTRACT (name; utility)
```python
from ....core.utils.events import call_event
# use (line 512): call_event(
# definition: runs the callable now, or on transaction commit inside an atomic block
```
Domain-free on-commit dispatch helper taking a callable and its arguments.
Section 4 convention.

### 18. graphql -> channel: saleor/graphql/payment/mutations/payment/payment_initialize.py:4: MODEL (type)
```python
from .....channel.models import Channel
# use (line 45): channel = Channel.objects.get(slug=channel_slug)
# use (line 46): except Channel.DoesNotExist as e:
```
Q3: queries channel's ORM table.

### 19. giftcard -> order: saleor/giftcard/utils.py:20: FUNCTIONAL (transactional)
```python
from ..order.actions import OrderFulfillmentLineInfo, create_fulfillments
# use (line 262): return create_fulfillments(requestor_user, app, order,
#     dict(lines_for_warehouses), manager, settings, notify_customer=True, auto=True)
```
Q2 yes: gift-card fulfillment drives order's fulfillment action with order
lines and stock it selected itself; fulfillment rules are shared behavior.

### 20. plugins -> account: saleor/plugins/webhook/plugin.py:129: MODEL (type)
```python
if TYPE_CHECKING:
    from ...account.models import Address, Group, User
# use (line 251): def account_confirmed(self, user: "User", previous_value: None) -> None:
```
Q3: account's ORM entities as hook parameter types (type-checking import; the
hook bodies read the entities' fields to build payloads).

## Tally

| Level | Sites | Count |
|---|---|---|
| contract | 1, 2, 3, 9, 10, 17 | 6 |
| model | 4, 5, 6, 7, 8, 12, 13, 14, 15, 16, 18, 20 | 12 |
| functional | 11, 19 | 2 |
| intrusive | none | 0 |

ISI = 6 / 20 = 0.30. Utility-convention sites: 1, 2, 17 (3). Without the
convention (utility read as functional) the value would be 3 / 20 = 0.15.
Borderline calls logged: site 8 (model versus functional), sites 3, 9, 10
(published vocabulary read as contract; a model reading would give 0.15).
