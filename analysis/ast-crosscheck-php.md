# Syntax-tree cross-check of the PHP scan graphs (extension E2)

Scope: the four PHP corpus repositories whose graph tier is `scan-verified`
(koel, magento2, shopware, sylius). Protocol: `analysis/EXTENSION-PLAN.md` section E2.
Frozen values are not replaced; this is a convergent-validity report.

Reproduce (from the lab root, clones at the pinned SHAs in `data/repos.csv`):

```
python3.13 scripts/ast_crosscheck_php.py koel magento2 shopware sylius
```

Output: `data/derived/ast_crosscheck_php.json` (full edge lists, site counts, sample
sites). Tool pins: tree-sitter 0.26.1, tree-sitter-language-pack 1.25.2
(`scripts/ENVIRONMENT.md`).

## Method

Only reference discovery is replaced. File scope, exclusions, module map, and
namespace-to-module resolution are the frozen ones (imported from
`scripts/koel_graph.py` and `scripts/shopware_graph.py`; restated verbatim for
magento2 and sylius, whose frozen scripts execute at import time). The script
asserts, per repository, that HEAD equals the pinned SHA, that it parses exactly the
number of files the frozen scan read, and that its metric code reproduces the frozen
violations, cycle count, largest cycle, and dependency attraction when fed the frozen
edge set. All four repositories pass all three checks; no file failed to parse.

Each file is parsed with the tree-sitter `php` grammar. Three site kinds are
recorded, each resolved through the file's namespace and use table:

- `use`: namespace use declarations (plain, grouped, aliased, function, const).
- `code`: qualified names anywhere in code, and unqualified names in class position
  (type hints, `new`, static call, constant and property scope including `::class`,
  `extends`, `implements`, trait use, `instanceof`, attributes).
- `doc`: names inside comment nodes. Reported separately, never an edge.

String literals are not names in the syntax tree and cannot count. The tree-parse
edge set is every module pair with at least one `use` or `code` site. A stricter
`code-backed` variant keeps only pairs with at least one `code` site, which removes
edges that rest on an import alone.

## Results

| Repo | Files | Edges scan | Edges tree | Both | Only scan | Only tree | Jaccard |
|---|---|---|---|---|---|---|---|
| koel | 899 | 21 | 21 | 21 | 0 | 0 | 1.000 |
| magento2 | 11,645 | 933 | 1,088 | 933 | 0 | 155 | 0.858 |
| shopware | 6,401 | 84 | 84 | 84 | 0 | 0 | 1.000 |
| sylius | 2,759 | 156 | 156 | 156 | 0 | 0 | 1.000 |

No edge of any frozen scan graph is absent from the tree parse: the scans produced
no false-positive module edge from a comment, docblock, or string.

Headline metrics, frozen value / tree-parse value / code-backed value:

| Repo | Violations | Cycles | Largest cycle | Dependency attraction |
|---|---|---|---|---|
| koel | n/c / n/c / n/c | 1 / 1 / 1 | 9 / 9 / 9 | 0.8889 / 0.8889 / 0.8889 |
| magento2 | 20 / 26 / 26 | 2 / 2 / 2 | 48 / 58 / 58 | 0.5180 / 0.5676 / 0.5631 |
| shopware | 63 / 63 / 63 | 1 / 1 / 1 | 12 / 12 / 12 | 0.9231 / 0.9231 / 0.9231 |
| sylius | 94 / 94 / 87 | 2 / 2 / 0 | 2 / 2 / 0 | 0.1951 / 0.1951 / 0.1707 |

Site totals (cross-module, `use` / `code` / `doc`): koel 692 / 892 / 176;
magento2 7,672 / 15,625 / 21,289; shopware 19,779 / 31,513 / 2,329;
sylius 3,344 / 3,840 / 1,294. The koel and magento2 `use` totals equal the frozen
scan's site totals exactly (692 and 7,672).

### koel, shopware: identical

Edge sets and all four metrics are identical under both tree variants. Shopware has
two module pairs reached only from comments, neither in the frozen graph, so the
frozen per-line comment filter worked: `Core.Content -> Elasticsearch` (a line comment
in `src/Core/Content/Product/Cms/ProductSlider/ProductStreamProcessor.php:215`) and
`core-shared -> Elasticsearch` (two "Moved to" docblocks in
`src/Core/Migration/V6_3/` and `V6_4/`). Koel's frozen inline pattern had no comment
filter, but its 176 comment sites all fall on pairs that also have code sites.

### magento2: 155 edges only in the tree parse, by design of the frozen scan

The frozen canonical graph counts import declarations only; inline fully-qualified
names were measured as a separate variant and deliberately not merged (rule logged
in the module map). Like for like, the agreement is exact: the tree-parse edges that
carry at least one `use` site are the same 933 edges (Jaccard 1.000, zero on either
side), with the same 7,672 sites and identical metrics (20 / 2 / 48 / 0.5180).

The 155 extra edges all rest on fully-qualified names written inline in code, with
no import. 59 have one site, 32 two, 64 three or more. Largest by site count:

| Edge | Code sites |
|---|---|
| Magento_Downloadable -> Magento_Sales | 22 |
| Magento_Multishipping -> Magento_Tax | 14 |
| Magento_Paypal -> Magento_Directory | 13 |
| Magento_GiftMessage -> Magento_Backend | 12 |
| Magento_Bundle -> Magento_GiftMessage | 10 |
| Magento_Checkout -> Magento_Payment | 10 |
| Magento_Reports -> Magento_Wishlist | 10 |
| Magento_Eav -> Magento_Backend | 9 |
| Magento_Reports -> Magento_Eav | 9 |
| Magento_CatalogSearch -> Magento_Customer | 8 |

The full list with site counts and sample sites is under `magento2.only_tree` in the
JSON. Sites opened:

- `app/code/Magento/Downloadable/Block/Adminhtml/Sales/Items/Column/Downloadable/Name.php:21`:
  `class Name extends \Magento\Sales\Block\Adminhtml\Items\Column\Name`. A real
  inheritance dependency with no import.
- `app/code/Magento/Checkout/Controller/Onepage/SaveOrder.php:56-58`: class-constant
  reads on `\Magento\Payment\Model\Method\AbstractMethod`.
- `app/code/Magento/Bundle/view/frontend/templates/email/order/items/creditmemo/default.phtml:14`:
  `Magento\GiftMessage\Helper\Message::class` inside a template, global namespace.

These are real code dependencies. Under the tree-parse graph the magento2 values
move: violations 20 to 26, largest cycle 48 to 58, dependency attraction 0.518 to
0.568 (Magento_Store fan-in 115 to 126); cycle count stays 2. The six added
violation edges are all plugin classes that name the class they intercept:
AsynchronousOperations -> AdminNotification, CatalogUrlRewrite -> Webapi,
ConfigurableProduct -> SalesRule, Msrp -> Bundle, Swatches -> LayeredNavigation,
Webapi -> Customer. The tree-parse edge count (1,088) sits below the frozen
`A_use_plus_inline_fqcn` variant (1,107 edges, 46 violations) because that regex
variant also matched docblocks and strings: 21 module pairs are reached only from
comments here (for example `Magento_AdminNotification -> Magento_Config`, an inline
`@var` at `Model/System/Message/Baseurl.php:72`), and the tree parse puts violations
at 26, not 46.

### sylius: identical edge set; seven edges rest on docblock-only imports

The edge sets match exactly. Seven edges, however, are supported by a single import
whose only consumer is a docblock annotation, so no executable or type-declaration
reference crosses the boundary:

| Edge | Import site | Only use of the import |
|---|---|---|
| Component/Promotion -> Bundle/PromotionBundle | `Repository/CatalogPromotionRepositoryInterface.php:16` | `@param iterable\|CriteriaInterface[]` (line 28) |
| Bundle/CoreBundle -> Bundle/PayumBundle | `Fixture/Factory/PaymentMethodExampleFactory.php:19` | `@var GatewayConfigInterface` (line 60) |
| Bundle/ChannelBundle -> Component/Core | `Form/Type/ChannelChoiceType.php:16` | `@param RepositoryInterface<ChannelInterface>` (line 27) |
| Bundle/InventoryBundle -> Component/Core | `Validator/Constraints/InStockValidator.php:16` | `@var OrderItemInterface` (line 39) |
| Bundle/UserBundle -> Component/Core | `Form/Type/UserType.php:18` | `@var ShopUser\|null` (line 56) |
| Bundle/ShopBundle -> Component/Review | `Twig/Component/ProductReview/ListComponent.php:19` | `@return array\|ReviewInterface[]` (line 43) |
| Bundle/AttributeBundle -> Component/Locale | `Form/Type/AttributeValueType.php:21` | `@param ...<LocaleInterface, ...>` (lines 33, 35) |

All seven were opened and confirmed. Each of the two frozen cycles
(PromotionBundle with Component/Promotion; CoreBundle with PayumBundle) closes
through one of these edges. If an import used only for static-analysis annotations
is not counted as a dependency, sylius has 0 cycles, 87 violations, and dependency
attraction 0.1707. If it is counted, as the frozen scan and the primary tree-parse
definition both do, nothing changes. magento2 has 11 edges of the same kind (listed
under `tree_edges_import_only`); they do not change its metrics beyond the fourth
decimal of dependency attraction (0.5676 to 0.5631). koel and shopware have none.

## Reading

1. Reference discovery by regex introduced no spurious module edge in any of the
   four repositories, and missed none within what each scan set out to count.
2. Three of four repositories reproduce every headline metric exactly under the
   primary tree-parse definition. magento2 differs only because its canonical graph
   excludes inline fully-qualified names by a logged rule; counting them raises
   violations by 6 (violation rate 0.0214 to 0.0239), the largest cycle by 10
   modules, and dependency attraction by 0.05. No value crosses a threshold
   discussed in the paper (dependency attraction 0.8).
3. The sylius cycle count is sensitive to a definitional choice the scan could not
   see: whether an import consumed only by docblocks is a dependency. Under the
   frozen definition the count is 2; under the strict one it is 0.

## Limits

- One use table per file (PHP scopes it per namespace block). Unqualified function
  calls are not resolved through `use function` imports, so a function import
  appears as a `use` site only; no edge in these four repositories depends on that.
- Comment sites match any identifier equal to an import alias, including prose words
  in line comments, so `doc` counts are upper bounds. They never enter an edge set.
- Dynamic class names and container or configuration wiring remain outside both
  methods, as in the frozen string-channel counts.
