# ISI sample: odoo/odoo

- Repo: odoo/odoo
- Clone URL: https://github.com/odoo/odoo.git
- Pinned SHA: 76573511fd58dac5bc0bcb0944c8ae809e82ea3c
- Clone date: 2026-07-17
- Evaluation: held-out replication (analysis/EXTENSION-PLAN.md E1), classified 2026-11-18
- Sample design: protocol step 9, two-stage. Stage 1: module pair drawn without
  replacement with probability proportional to its cross-addon import-site count.
  Stage 2: one uniform random site within the drawn pair. Seed 20261118
  (scripts/odoo_metrics.py). Sites are non-test by construction (the graph
  excludes `**/tests/**` and test addons per the frozen map).
- Frame: all 426 named->named import edges, 762 sites
  (data/raw/odoo/isi_candidates.json). Registry channels (env['model'], _inherit,
  XML external IDs) are outside the frame: they are counted, not sampled.
- Classification: decision tree of analysis/ISI_Classification_Rulebook.md
  Section 2, with the Section 4 shared-utility convention. Each site was read in
  source context (import line plus the uses of the imported name in the file).
- Status: LLM first pass by the evaluator agent, no researcher verification
  (`verified_share` 0.0); provisional by construction per the extension plan.

## Result

ISI = contract / total = **16/20 = 0.80** (contract 16, model 0, functional 4, intrusive 0).
Utility-convention sites (Section 4): 5 (sites 4, 5, 8, 14, 16). Sites flagged borderline: 5, 10, 15.

## Sites

1. **website_livechat -> mail** (pair sites: 6; declared direct: false): `addons/website_livechat/controllers/webclient.py:3`
   `from odoo.addons.mail.controllers.webclient import WebclientController`
   Subclasses mail's `WebclientController`, overrides the hook `_process_request_for_all`, and must call `super()` after its own step: the two addons share request-processing behavior (Q2, sequential). **functional**

2. **l10n_gq -> account** (pair sites: 2; declared direct: true): `addons/l10n_gq/models/template_gq.py:2`
   `from odoo.addons.account.models.chart_template import template`
   `@template('gq')` / `@template('gq', 'res.company')`: registration decorator of account's chart-template extension API, called with primitive codes (Q4, name/type). **contract**

3. **pos_online_payment -> payment** (pair sites: 1; declared direct: false): `addons/pos_online_payment/controllers/payment_portal.py:9`
   `from odoo.addons.payment.controllers import portal as payment_portal`
   `class PaymentPortal(payment_portal.PaymentPortal)`: inherits and extends the payment portal controller's behavior (Q2, sequential). **functional**

4. **l10n_it_edi -> account_edi_proxy_client** (pair sites: 1; declared direct: true): `addons/l10n_it_edi/models/account_move.py:20`
   `from odoo.addons.account_edi_proxy_client.models.account_edi_proxy_user import AccountEdiProxyError`
   `except AccountEdiProxyError as e`: a dedicated error type (code, message) caught at the boundary; generic error type under the Section 4 utility convention (Q4, name/type). [utility] **contract**

5. **payment_stripe -> payment** (pair sites: 9; declared direct: true): `addons/payment_stripe/controllers/main.py:15`
   `from odoo.addons.payment import utils as payment_utils`
   `payment_utils.to_major_currency_units(amount, currency, arbitrary_decimal_number=...)`: public unit-conversion helper; no shared business rule on the caller side. Borderline: the helper receives a currency record, not only primitives (Section 4 convention, name/type). [utility] **contract**

6. **l10n_ar -> account** (pair sites: 4; declared direct: true): `addons/l10n_ar/models/account_chart_template.py:5`
   `from odoo.addons.account.models.chart_template import template`
   Imports the `template` registration decorator; the name is not used in this file (unused import), so only the symbol name is shared (Q4, name). **contract**

7. **l10n_bf -> account** (pair sites: 2; declared direct: true): `addons/l10n_bf/models/template_bf.py:2`
   `from odoo.addons.account.models.chart_template import template`
   `@template('bf')`: chart-template registration decorator with a primitive code (Q4, name/type). **contract**

8. **l10n_in -> iap** (pair sites: 1; declared direct: true): `addons/l10n_in/models/iap_account.py:2`
   `from odoo.addons.iap import jsonrpc`
   `jsonrpc(url, params=params, timeout=timeout)`: public transport helper re-exported by iap's `__init__`, primitives only (Section 4 convention, name/type). [utility] **contract**

9. **l10n_de -> account** (pair sites: 3; declared direct: true): `addons/l10n_de/models/template_de_skr04.py:3`
   `from odoo.addons.account.models.chart_template import template`
   `@template('de_skr04')`: chart-template registration decorator with a primitive code (Q4, name/type). **contract**

10. **crm -> base** (pair sites: 1; declared direct: false): `addons/crm/models/ir_config_parameter.py:5`
   `from odoo.addons.base.models.ir_model import MODULE_UNINSTALL_FLAG`
   `self.env.context.get(MODULE_UNINSTALL_FLAG)`: crm branches on base's module-uninstall control flag (`'_force_unlink'`); control-coupling analog, behavior tied to base's uninstall sequence (Q2, sequential). Borderline with contract at connascence of meaning. **functional**

11. **l10n_km -> account** (pair sites: 2; declared direct: true): `addons/l10n_km/models/template_km.py:2`
   `from odoo.addons.account.models.chart_template import template`
   `@template('km')`: chart-template registration decorator with a primitive code (Q4, name/type). **contract**

12. **payment_aps -> payment** (pair sites: 5; declared direct: true): `addons/payment_aps/__init__.py:6`
   `from odoo.addons.payment import setup_provider, reset_payment_provider`
   `setup_provider(env, 'aps')` / `reset_payment_provider(env, 'aps')` in install hooks: public functions of payment's documented provider-setup API, primitive code argument (Q4, name/type). **contract**

13. **l10n_tr_nilvera_edispatch -> account_edi_ubl_cii** (pair sites: 1; declared direct: false): `addons/l10n_tr_nilvera_edispatch/models/stock_picking.py:11`
   `from odoo.addons.account_edi_ubl_cii.models.account_edi_xml_ubl_20 import UBL_NAMESPACES`
   `UBL_NAMESPACES`: constant map of the standard UBL XML namespaces, a standard-protocol vocabulary (Q4, name). **contract**

14. **auth_oauth -> auth_signup** (pair sites: 2; declared direct: true): `addons/auth_oauth/models/res_users.py:16`
   `from odoo.addons.auth_signup.models.res_users import SignupError`
   `except (SignupError, UserError)`: dedicated error type caught at the boundary (Section 4 convention, name/type). [utility] **contract**

15. **im_livechat -> mail** (pair sites: 25; declared direct: true): `addons/im_livechat/models/chatbot_script.py:7`
   `from odoo.addons.mail.tools.discuss import Store`
   `Store.One("operator_partner_id", ["name"])`: mail's `Store` is the dedicated builder for web-client payloads (an integration-specific model, not mail's implementation model); the caller declares its own fields through it (Q4a encapsulates, name/type). Borderline with model. **contract**

16. **l10n_dk_nemhandel -> account_edi_ubl_cii** (pair sites: 1; declared direct: true): `addons/l10n_dk_nemhandel/models/account_edi_xml_oioubl_21.py:5`
   `from odoo.addons.account_edi_ubl_cii.models.account_edi_common import FloatFmt`
   `FloatFmt(0, 2)`: generic precision-carrying float value type used for formatting comparison (Section 4 convention, name/type). [utility] **contract**

17. **website -> http_routing** (pair sites: 1; declared direct: true): `addons/website/models/ir_http.py:19`
   `from odoo.addons.http_routing.models import ir_http`
   `class ModelConverter(ir_http.ModelConverter)`: subclasses and extends http_routing's URL converter behavior (Q2, sequential). **functional**

18. **rating -> mail** (pair sites: 2; declared direct: true): `addons/rating/models/rating.py:7`
   `from odoo.addons.mail.tools.discuss import Store`
   Imports `Store`; the name is not used in this file (unused import), so only the symbol name is shared (Q4, name). **contract**

19. **auth_passkey -> base** (pair sites: 2; declared direct: false): `addons/auth_passkey/models/res_users.py:7`
   `from odoo.addons.base.models.res_users import check_identity`
   `@check_identity` on an action method: public decorator of base's identity re-check; the rule lives only in base and a change there does not force a change here (Q4, name). **contract**

20. **l10n_in -> account** (pair sites: 2; declared direct: true): `addons/l10n_in/models/template_in.py:2`
   `from odoo.addons.account.models.chart_template import template`
   `@template('in')`: chart-template registration decorator with a primitive code (Q4, name/type). **contract**
