# ISI sample: spree/spree

- Clone URL: https://github.com/spree/spree.git
- Pinned SHA: 3b2a8625f1009f9ff9d12468c039702bf2697baf
- Clone date: 2026-07-17
- Sampling frame: `data/raw/spree/xmodule-sites.jsonl` (3,645 cross-module constant
  reference sites from `scripts/spree_graph.py`; spec/, vendor/ excluded at scan time,
  so every site is non-test by construction).
- Design (protocol §9, two-stage): stage 1 draws a module pair with probability
  proportional to its reference-site count; stage 2 draws one uniform-random site
  within the pair. Seed 20260718 (`random.Random(20260718)`), commands in
  `data/raw/spree/commands.sh`.
- Validity filter (logged deviation): 3 of the first 23 draws were scan artifacts,
  rejected and replaced by continuing the same seeded draw: 2 bare namespace-reopen
  lines (`module Spree` at file top, resolved to core because core owns the root
  namespace) and 1 regex hit inside a plain string (`'User-Agent' =>
  'Spree-Webhooks/1.0'`). They are dependency-scan noise, not integration sites; the
  rejects are listed at the end. Final sample: 20 valid sites, 23 draws.
- Classification: Khononov four levels (contract / model / functional / intrusive),
  LLM first pass (this log); researcher verification pending per playbook §4
  (verified_share 0.0 at time of writing).

## Classified sites

| # | Pair | Site | Reference | Level |
|---|---|---|---|---|
| 1 | emails->core | spree/emails/app/mailers/spree/reimbursement_mailer.rb:8 | `Spree::Store.default` | model |
| 2 | api->core | spree/api/app/serializers/spree/api/v3/admin/product_serializer.rb:42 | `Spree.api.admin_variant_serializer` | contract |
| 3 | admin->core | spree/admin/app/helpers/spree/admin/promotions_helper.rb:10 | `Spree.t(:inactive)` | contract |
| 4 | admin->core | spree/admin/app/views/spree/admin/promotions/_actions.html.erb:15 | `Spree::PromotionAction.new(promotion: @promotion)` | model |
| 5 | admin->core | spree/admin/app/views/spree/admin/orders/user/new.html.erb:26 | `Spree.t(:create_new)` + engine route helper | contract |
| 6 | api->core | spree/api/app/controllers/spree/api/v3/admin/invitations_controller.rb:31 | `Spree::Invitation` as `model_class` | model |
| 7 | admin->core | spree/admin/app/views/spree/admin/orders/_customer.html.erb:67 | `Spree.t(:same_as_shipping_address)` | contract |
| 8 | admin->core | spree/admin/app/views/spree/admin/orders/_refunds.html.erb:30 | `Spree.t('state_machine_states.pending')` | contract |
| 9 | admin->core | spree/admin/app/views/spree/admin/orders/user/new.html.erb:15 | `Spree.t('actions.discard')` | contract |
| 10 | api->core | spree/api/app/controllers/spree/api/v3/admin/stock_items_controller.rb:23 | `Spree::StockItem.arel_table[:id]` | model |
| 11 | admin->core | spree/admin/app/views/spree/admin/payments/source_views/_storecredit.html.erb:10 | `Spree.t(:amount)` | contract |
| 12 | admin->core | spree/admin/app/views/spree/admin/stores/form/_checkout.html.erb:13 | `Spree.t('admin.markets.list')` + admin route | contract |
| 13 | api->core | spree/api/app/controllers/spree/api/v3/admin/payment_methods_controller.rb:30 | `Spree::PaymentMethod` as `model_class` (+ `subclasses_with_preference_schema`) | model |
| 14 | admin->core | spree/admin/app/views/spree/admin/metafields/edit.html.erb:39 | `Spree.t(:add_one)` (sampled occurrence const=`Spree`) | contract |
| 15 | admin->core | spree/admin/app/views/spree/admin/orders/_shipment.html.erb:38 | `Spree.t(:total)` | contract |
| 16 | admin->core | spree/admin/app/controllers/spree/admin/invitations_controller.rb:29 | `authorize! :create, Spree::Invitation` | model |
| 17 | admin->core | spree/admin/app/views/spree/admin/stores/form/_checkout.html.erb:24 | `Spree.t('admin.checkout_settings...')` x2 | contract |
| 18 | admin->core | spree/admin/app/helpers/spree/admin/navigation_helper.rb:256 | `Spree.admin.navigation.send(context)&.visible_items(self)` | contract |
| 19 | admin->core | spree/admin/app/controllers/spree/admin/orders/shipping_address_controller.rb:69 | `Spree.t(:successfully_updated, ...)` | contract |
| 20 | api->core | spree/api/app/controllers/spree/api/v3/admin/store_controller.rb:30 | `Spree.api.admin_store_serializer` | contract |

## Classification rationale

- **contract (14/20)**: `Spree.t` is core's i18n facade, a stable public helper (11
  sites; its dominance mirrors the admin->core pair holding 2,422 of 3,645 frame
  sites, largely ERB label lookups). `Spree.api.*` / `Spree.admin.*` are the
  dependency-injection/registry facades (`spree/api/lib/spree/api/dependencies.rb`;
  serializers and navigation resolved through a named configuration contract, sites
  2, 18, 20). Site 8 carries implicit knowledge of core's state-machine state names
  through an i18n key and site 18 uses dynamic `send` on the registry: both kept at
  contract level but noted as weaker contracts.
- **model (6/20)**: direct use of core's ActiveRecord domain classes from another
  gem: instantiation (4), `model_class` binding in API controllers (6, 13),
  authorization subjects (16), a class-method read (1), and `arel_table` access
  (10, borderline intrusive: it reaches the model's query internals through a
  documented ActiveRecord API, kept at model).
- **functional / intrusive (0/20)**: none drawn. No monkey-patch or private-state
  access appeared in the sample.

## ISI

ISI = contract / total = 14 / 20 = **0.70** (paper default >= 0.8: below threshold).
Two-sided 95% Wilson interval for 14/20: [0.481, 0.856].

## Rejected draws (scan artifacts, logged)

| Draw | Site | Reason |
|---|---|---|
| r1 | spree/api/app/controllers/spree/api/v3/admin/orders/fulfillments_controller.rb:1 `module Spree` | namespace-reopen line, not a reference |
| r2 | spree/admin/app/helpers/spree/admin/bulk_operations_helper.rb:1 `module Spree` | namespace-reopen line, not a reference |
| r3 | spree/api/app/services/spree/webhooks/deliver_webhook.rb:53 `'Spree-Webhooks/1.0'` | regex hit inside a plain string literal |
