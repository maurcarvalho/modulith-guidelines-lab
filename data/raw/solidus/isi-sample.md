# ISI sample: solidusio/solidus

- Clone URL: https://github.com/solidusio/solidus.git
- Pinned SHA: d4463ad0109036caf507624ad521dd9879406bd9
- Clone date: 2026-07-17
- Sampling design (protocol step 9): two-stage; stage 1 draws a module pair with
  probability proportional to its cross-module reference-site count (19 edges,
  1790 sites from `data/raw/solidus/xmodule-sites.jsonl`), stage 2 draws one
  uniform-random site within the pair; duplicates redrawn. Seed: 20260717
  (python3.13 `random.Random`). Spec/test dirs were excluded at scan time, so all
  sites are non-test by construction.
- Classification: Khononov four-level integration strength (contract / model /
  functional / intrusive). First pass by the evaluator agent (LLM-assisted per
  the lab's AI-use controls); researcher verification pending, verified_share 0.0.
- ISI = contract-level / total = **2/20 = 0.10**.

## Sites

1. `backend/app/controllers/spree/admin/orders/customer_details_controller.rb:69` [backend->core] — **model**
   ```ruby
   def model_class
     Spree::Order
   end
   ```
   Backend admin controller binds directly to core's ActiveRecord aggregate as its
   resource model. Shared domain model, no purpose-built contract.

2. `backend/app/views/spree/admin/payments/show.html.erb:14` [backend->core] — **model**
   ```erb
   <h5><%= label_tag nil, Spree::Payment.human_attribute_name(:amount) %>: ...</h5>
   ```
   View reads core AR class metadata (attribute i18n) directly.

3. `backend/app/views/spree/admin/users/items.html.erb:32` [backend->core] — **model**
   ```erb
   <th><%= Spree::Order.human_attribute_name(:total) %></th>
   ```
   Same pattern: core domain-model metadata in backend views.

4. `backend/app/views/spree/admin/shared/_settings_checkout_tabs.html.erb:4` [backend->core] — **model**
   ```erb
   <% if can?(:show, Spree::RefundReason) %>
   ```
   CanCanCan authorization keyed on core's AR class object.

5. `backend/app/views/spree/admin/users/addresses.html.erb:3` [backend->core] — **model**
   ```erb
   <% admin_breadcrumb(plural_resource_name(Spree::Address)) %>
   ```
   Core model class passed to naming helper.

6. `admin/app/components/solidus_admin/tax_rates/index/component.rb:83` [admin->core] — **model**
   ```ruby
   header: Spree::Calculator.model_name.human,
   ```
   Admin component reads core model naming metadata.

7. `backend/app/views/spree/admin/customer_returns/_return_item_selection.html.erb:9` [backend->core] — **model**
   ```erb
   <th class="wrap-text"><%= Spree::ReturnItem.human_attribute_name(:inventory_unit_state) %></th>
   ```
   Core AR metadata in backend view.

8. `backend/app/views/spree/admin/adjustment_reasons/index.html.erb:9` [backend->core] — **model**
   ```erb
   <% if can?(:create, Spree::AdjustmentReason) %>
   ```
   Authorization against core AR class.

9. `api/app/controllers/spree/api/stock_movements_controller.rb:3` [api->core] — **model**
   ```ruby
   module Spree
     module Api
       class StockMovementsController < Spree::Api::BaseController
   ```
   Namespace reopening: api defines its constants inside core-owned `Spree`.
   Rails-engine convention; classified model (shares core's namespace/domain
   model space; nothing private accessed, no purpose-built contract either).

10. `backend/app/views/spree/admin/payment_methods/index.html.erb:33` [backend->core] — **model**
    ```erb
    <th><%= Spree::PaymentMethod.human_attribute_name(:state) %></th>
    ```
    Core AR metadata in backend view.

11. `admin/app/components/solidus_admin/users/items/component.rb:49` [admin->core] — **model**
    ```ruby
    header: tag.span("aria-label": Spree::Image.model_name.human, role: "text"),
    ```
    Admin component reads core model naming metadata.

12. `backend/app/views/spree/admin/payment_methods/_form.html.erb:35` [backend->core] — **contract**
    ```erb
    [["#{t('spree.use_app_default')} (#{Spree::Config[:auto_capture] ? t('spree.say_yes') : t('spree.say_no')})", ''],
    ```
    Reads core's `Spree::Config` preference interface: a purpose-built,
    documented configuration contract for extensions and sibling engines.

13. `backend/app/controllers/spree/admin/users_controller.rb:130` [backend->core] — **model**
    ```ruby
    @roles = Spree::Role.accessible_by(current_ability)
    ```
    Direct AR query on core's model.

14. `api/app/controllers/spree/api/classifications_controller.rb:3` [api->core] — **model**
    ```ruby
    module Spree
      module Api
        class ClassificationsController < Spree::Api::BaseController
    ```
    Namespace reopening, as site 9.

15. `promotions/lib/solidus_promotions/promotion_map.rb:74` [promotions->legacy_promotions] — **model**
    ```ruby
    Spree::Promotion::Actions::CreateItemAdjustments => ->(old_action) {
      preferences = old_action.calculator.preferences
      calculator = case old_action.calculator
      when Spree::Calculator::FlatRate
    ```
    Migration tooling maps legacy_promotions' domain classes (and reads their
    calculators/preferences) into the new model. Deep shared-model knowledge;
    lazy-loaded (require-on-demand), but model-level when active.

16. `promotions/app/models/solidus_promotions/conditions/item_total.rb:15` [promotions->core] — **contract**
    ```ruby
    preference :currency, :string, default: -> { Spree::Config[:currency] }
    ```
    Reads core's `Spree::Config` preference contract.

17. `backend/app/views/spree/admin/shared/_order_submenu.html.erb:49` [backend->core] — **model**
    ```erb
    <% if can? :show, Spree::CustomerReturn %>
    ```
    Authorization against core AR class.

18. `backend/app/views/spree/admin/payments/_capture_events.html.erb:5` [backend->core] — **model**
    ```erb
    <th class="text-right"><%= Spree::PaymentCaptureEvent.human_attribute_name(:amount) %></th>
    ```
    Core AR metadata in backend view.

19. `api/app/controllers/spree/api/option_values_controller.rb:21` [api->core] — **model**
    ```ruby
    authorize! :create, Spree::OptionValue
    ```
    Authorization against core AR class.

20. `admin/app/controllers/solidus_admin/store_credits_controller.rb:132` [admin->core] — **model**
    ```ruby
    def resource_class = Spree::StoreCredit
    ```
    Admin controller binds core's AR aggregate as its resource.

## Summary

| Level | Count |
|---|---|
| contract | 2 |
| model | 18 |
| functional | 0 |
| intrusive | 0 |

ISI = 2/20 = **0.10** (paper default gate: >= 0.8). The sample saturates at
model-level coupling: Solidus engines integrate by directly sharing core's
ActiveRecord domain model (queries, authorization on model classes, AR metadata
in views, resource-controller bindings). This saturation is a finding about the
Rails-engine integration style, not a sampling artifact: the two contract-level
sites are both reads of the `Spree::Config` preference interface, the one
mechanism in the sample purpose-built for integration. PPS sampling concentrates
on the heavy backend->core edge (876 sites) by design; lighter guarded edges
(admin/backend wiring from the promotion gems) are under-represented
proportionally to their true mass.
