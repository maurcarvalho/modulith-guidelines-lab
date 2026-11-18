# ISI sample: frappe/erpnext

- Clone URL: https://github.com/frappe/erpnext.git
- Pinned SHA: ca5bec2b77b34c92f48eaa89ab258806c952dd3b
- Clone date: 2026-07-17
- Design: protocol step 9 two-stage sample, 20 sites. Stage 1 draws module pairs with
  probability proportional to cross-module import-site weight (744 sites over 92 pairs,
  `data/raw/erpnext/sites.jsonl`, non-test by the canonical exclusions); stage 2 draws one
  uniform-random site within the pair, without replacement within a pair. Seed 20261118
  (`scripts/erpnext_isi_sample.py`, output `data/raw/erpnext/isi-drawn.json`).
- Classification: decision tree of `analysis/ISI_Classification_Rulebook.md` Section 2
  (first matching branch wins), including the Section 4 shared-utility convention
  (domain-free helper passing primitives or plain values = contract). Each site's usage
  was opened in the importer file and the upstream definition was read.
- Status: unverified LLM first pass, `verified_share` 0.0 (held-out replication, provisional).
- Sampling frame note: the frame is Python import sites. This framework's dominant
  cross-module channel is string-resolved (DocType-name strings, Link fields; see
  `data/raw/erpnext/channels.json`) and is outside the frame by protocol.
- Composition note: 8 of the 20 sites are `import erpnext` (package-root helpers in
  `erpnext/__init__.py`, which the frozen map assigns to the residual `core`).

## Result

| Level | Count |
|---|---|
| contract | 11 |
| model | 2 |
| functional | 7 |
| intrusive | 0 |

**ISI = contract / total = 11 / 20 = 0.55**

Utility-convention sites: 10 of 20. Under the stricter pre-convention reading (utility = functional) the value would be 1 / 20 = 0.05.

Adjudication candidates: sites 3, 4, 9, 12, 15, 16, 19, 20 are company-configuration
lookups (currency, perpetual-inventory flag, company defaults). They were read as
config/feature-flag helpers under the Section 4 convention; a reader who treats the
perpetual-inventory flag as an accounting business rule would move sites 4, 12, 16, 19
to functional (ISI 0.35).

## Sites

1. **stock -> manufacturing** | `erpnext/stock/doctype/stock_entry/stock_entry.py:1167`
   `from erpnext.manufacturing.doctype.work_order.services.reservation import (`
   Usage: `WorkOrderStockReservation(pro_doc).set_reserved_qty_for_wip_and_fg(self)` (L1110, also L1150, L1176): the stock entry hands its own document to a manufacturing reservation service that rewrites work-order reservation quantities inside the stock entry's submit/cancel transaction. Both sides must commit together and share the reservation rule.
   Branch: Q2 transactional. **functional**

2. **assets -> accounts** | `erpnext/assets/doctype/asset/asset.py:979`
   `from erpnext.accounts.general_ledger import make_gl_entries`
   Usage: `make_gl_entries(gl_entries)` (L981): the asset posts its ledger rows through the accounts posting routine inside its own submit transaction; the posting rules (budget validation, merge, outstanding update) are accounts business logic the asset flow depends on.
   Branch: Q2 transactional. **functional**

3. **accounts -> core** | `erpnext/accounts/doctype/bank_clearance/bank_clearance.py:14`
   `import erpnext`
   Usage: `erpnext.get_default_currency()` (L73): no arguments, returns a currency code string read from cached company configuration.
   Branch: Q4 plain call, primitives; Section 4 utility convention (config lookup). **contract**

4. **assets -> core** | `erpnext/assets/doctype/asset_capitalization/services/gl_composer.py:8`
   `import erpnext`
   Usage: `erpnext.is_perpetual_inventory_enabled(doc.company)` (L61): company name in, 0/1 flag out.
   Branch: Q4 plain call, primitives; Section 4 utility convention (config/feature flag). **contract**

5. **core -> utilities** | `erpnext/controllers/queries.py:30`
   `from erpnext.utilities.query import get_filter_conditions_qb`
   Usage: `get_filter_conditions_qb("Bin", filter_dict.get("Bin"))` (L895, L910): generic filter-to-query-builder converter; takes a DocType name string and a filter dict, returns generic criteria; no business rule.
   Branch: Q4 plain call, plain values; Section 4 utility convention (generic query helper). **contract**

6. **selling -> subcontracting** | `erpnext/selling/doctype/sales_order/services/subcontracting.py:58`
   `from erpnext.subcontracting.doctype.subcontracting_inward_order.subcontracting_inward_order import (`
   Usage: `update_scio_status(scio, "Closed" if doc.status == "Closed" else None)` (L69; alias of `set_subcontracting_inward_order_status`): closing a sales order drives the status transition of the linked subcontracting inward order in the same request; primitives are passed but the two status machines must change together.
   Branch: Q2 sequential/transactional. **functional**

7. **selling -> stock** | `erpnext/selling/doctype/customer/customer.py:31`
   `from erpnext.stock.doctype.company_restriction.company_restriction import validate_allowed_companies`
   Usage: `validate_allowed_companies(self)` (L195): the customer passes its whole document into a stock-owned validation that reads `doc.allowed_companies`, `doc.flags`, and the pre-save copy; the company-restriction rule and the customer's child-table shape must change together.
   Branch: Q2 shared business rule. **functional**

8. **assets -> stock** | `erpnext/assets/doctype/asset_capitalization/asset_capitalization.py:32`
   `from erpnext.stock.utils import get_incoming_rate`
   Usage: `get_incoming_rate(ctx, raise_error_if_no_rate=False)` (L595): the capitalization takes its valuation rate from the stock valuation algorithm (valuation method, previous ledger entries). Section 4: a helper that encodes a business rule stays functional.
   Branch: Q2 business algorithm (valuation); not a domain-free helper. **functional**

9. **accounts -> core** | `erpnext/accounts/doctype/account/account.py:10`
   `import erpnext`
   Usage: `erpnext.get_company_currency(company)` (L409): company name in, currency code out.
   Branch: Q4 plain call, primitives; Section 4 utility convention (config lookup). **contract**

10. **assets -> accounts** | `erpnext/assets/doctype/asset_depreciation_schedule/deppreciation_schedule_controller.py:17`
   `from erpnext.accounts.utils import get_fiscal_year`
   Usage: `get_fiscal_year(self.fb_row.depreciation_start_date)[2]` (L274; also L442, L447 with `as_dict=True`): date in, a (name, start, end) tuple of primitives out; master-data lookup, no shared rule, no upstream entity crosses the boundary. Positional tuple access is the degree, not a level change.
   Branch: Q4 plain call, primitives (connascence of position). **contract**

11. **setup -> stock** | `erpnext/setup/doctype/item_group/item_group.py:20`
   `from erpnext.stock.doctype.item_tax.item_tax import ItemTax`
   Usage: `taxes: DF.Table[ItemTax]` (L30, TYPE_CHECKING block): Item Group embeds the stock module's Item Tax child DocType class as the row type of its own table field.
   Branch: Q3 internal domain model (connascence of type). **model**

12. **subcontracting -> core** | `erpnext/subcontracting/doctype/subcontracting_receipt/services/gl_composer.py:21`
   `import erpnext`
   Usage: `erpnext.is_perpetual_inventory_enabled(doc.company)` (L24).
   Branch: Q4 plain call, primitives; Section 4 utility convention (config/feature flag). **contract**

13. **assets -> accounts** | `erpnext/assets/doctype/asset/depreciation.py:27`
   `from erpnext.accounts.doctype.journal_entry.mapper import make_reverse_journal_entry`
   Usage: `make_reverse_journal_entry(journal_entry)` (L549): depreciation reversal asks accounts to build the reversing journal entry (debits and credits swapped, duplicate-reversal guard) and then works on the returned Journal Entry document in the same transaction.
   Branch: Q2 transactional. **functional**

14. **assets -> core** | `erpnext/assets/doctype/asset_capitalization/asset_capitalization.py:12`
   `import erpnext`
   Usage: `@erpnext.normalize_ctx_input(ItemDetailsCtx)` (L540, L588, L602, L648): decorator that parses JSON or a Document into a typed dict; domain-free.
   Branch: Q4 plain call; Section 4 utility convention (generic input normalization). **contract**

15. **accounts -> core** | `erpnext/accounts/report/consolidated_trial_balance/consolidated_trial_balance.py:8`
   `import erpnext`
   Usage: `erpnext.get_company_currency(filters.company)` (L149, L327).
   Branch: Q4 plain call, primitives; Section 4 utility convention (config lookup). **contract**

16. **assets -> core** | `erpnext/assets/doctype/asset_repair/services/gl_composer.py:8`
   `import erpnext`
   Usage: `erpnext.is_perpetual_inventory_enabled(doc.company)` (L87).
   Branch: Q4 plain call, primitives; Section 4 utility convention (config/feature flag). **contract**

17. **accounts -> stock** | `erpnext/accounts/services/child_item_update.py:13`
   `from erpnext.stock.doctype.packed_item.packed_item import make_packing_list`
   Usage: `make_packing_list(parent)` (L124): accounts passes the parent transaction document to the stock routine that rebuilds its packed-items table for product bundles; behavior shared over the consumer's own document.
   Branch: Q2 shared business behavior. **functional**

18. **buying -> accounts** | `erpnext/buying/doctype/purchase_order/purchase_order.py:43`
   `from erpnext.accounts.doctype.payment_schedule.payment_schedule import PaymentSchedule`
   Usage: `payment_schedule: DF.Table[PaymentSchedule]` (L110, TYPE_CHECKING block): Purchase Order embeds the accounts module's Payment Schedule child DocType class as a table row type.
   Branch: Q3 internal domain model (connascence of type). **model**

19. **stock -> core** | `erpnext/stock/stock_ledger.py:28`
   `import erpnext`
   Usage: `erpnext.is_perpetual_inventory_enabled(sle.company)` (L1176, L2183) and `erpnext.get_company_currency(sle.company)` (L1819).
   Branch: Q4 plain call, primitives; Section 4 utility convention (config lookup / feature flag). **contract**

20. **core -> accounts** | `erpnext/controllers/accounts_controller.py:1165`
   `from erpnext.accounts.utils import get_company_default`
   Usage: `get_company_default(self.company, fieldname, ignore_validation=...)` (L1167): company name and field name in, configured default value out (throws a generic 'please set default' message when empty).
   Branch: Q4 plain call, primitives; Section 4 utility convention (config lookup). **contract**
