# ISI sample — solidusio/solidus (PILOT)

10 cross-module dependency sites, one per module pair, pairs chosen as the 10
heaviest by reference-site count from `graph.json`. Classified on Khononov's four
integration-strength levels (contract / model / functional / intrusive). LLM first
pass (this evaluator); researcher verification pending (verified_share = 0.0 in the
pilot). ISI = contract-level / total.

| # | Pair (src -> dst) | Site | Snippet | Level |
|---|---|---|---|---|
| 1 | backend -> core | backend/app/controllers/spree/admin/orders_controller.rb:10 | `rescue_from Spree::Order::InsufficientStock, with: :insufficient_stock_error` | model |
| 2 | promotions -> core | promotions/app/models/solidus_promotions/promotion.rb:4,7 | `class Promotion < Spree::Base` / `include Spree::SoftDeletable` | model |
| 3 | legacy_promotions -> core | legacy_promotions/app/models/spree/promotion.rb:17 | `has_many :order_promotions, class_name: "Spree::OrderPromotion", inverse_of: :promotion` | model |
| 4 | admin -> core | admin/app/components/solidus_admin/orders/index/component.rb:50 | `Spree::Order.state_machines[:state].states.map` | functional |
| 5 | api -> core | api/app/controllers/spree/api/orders_controller.rb:35 | `@order = Spree::Core::Importer::Order.import(determine_order_user, order_params)` | functional |
| 6 | promotions -> legacy_promotions | promotions/lib/solidus_promotions/promotion_migrator.rb:23 | `Spree::Promotion.all.find_each do \|promotion\|` | model |
| 7 | legacy_promotions -> admin | legacy_promotions/app/patches/controllers/.../solidus_admin_adjustments_controller_patch.rb:17 | `SolidusAdmin::AdjustmentsController.prepend self` (guarded by `Object.const_defined?`) | intrusive |
| 8 | promotions -> admin | promotions/lib/solidus_promotions/engine.rb:59 | `SolidusAdmin::Config.components["orders/index"] = "SolidusPromotions::Orders::Index::Component"` | contract |
| 9 | legacy_promotions -> backend | legacy_promotions/lib/controllers/backend/spree/admin/promotion_rules_controller.rb:3 | `class Spree::Admin::PromotionRulesController < Spree::Admin::BaseController` (defines constants inside backend's namespace) | intrusive |
| 10 | core -> backend | core/lib/spree/core.rb:51 | `Spree::Backend::Config.load_defaults(version) if defined?(Spree::Backend::Config)` | contract |

## Classification notes

- #2: `Spree::Base` is core's shared ActiveRecord base class; inheriting it plus a core
  concern means promotions shares core's persistence model wholesale -> model, not contract.
- #4: reads the state-machine metadata of a core model (implementation-adjacent
  behavior); functional, leaning intrusive.
- #5: `Spree::Core::Importer::Order` is a documented service entry point, but it
  executes core business logic in-process -> functional.
- #7: `prepend` into another gem's controller class is a monkey patch -> intrusive,
  even though it is `const_defined?`-guarded.
- #8: `SolidusAdmin::Config.components` is admin's published component-registry
  extension point -> contract.
- #9: subclassing `Spree::Admin::BaseController` is the sanctioned engine-extension
  style, but the gem plants constants inside backend's `Spree::Admin` namespace;
  classified intrusive (namespace intrusion). Most debatable call of the sample.
- #10: `defined?()`-guarded optional read of a configuration contract -> contract.

## Result

ISI = 2 contract / 10 total = **0.2** (paper default >= 0.8: fails by a wide margin;
the dominant integration style between these gems is shared-model coupling over a
single database plus in-process calls).
sample_size = 10, verified_share = 0.0 (pilot; researcher pass pending).
