# ISI sample: dolibarr/dolibarr

- Clone URL: https://github.com/dolibarr/dolibarr.git
- Pinned SHA: 07db77f07132a55c943bcee6a162ce7b1b9a1d0f
- Clone date: 2026-07-17
- Sampling frame: 18,056 cross-module reference sites over 727 module pairs from
  `data/raw/dolibarr/sites.json` (canonical graph: resolved includes plus class
  references; `test/` is outside the graph scope, so all sites are non-test). The
  residual `Core` is a partition node, so pairs with it are in the frame.
- Design: two-stage (module pair drawn proportional to reference-site weight, then
  one uniform-random site within the pair), seed 20261118, no duplicate sites; draw
  script `data/raw/dolibarr/isi_draw.py`, drawn list `data/raw/dolibarr/isi-drawn.json`.
- Levels: Khononov four-level scale, classified with the decision tree of
  `analysis/ISI_Classification_Rulebook.md` Section 2, including the Section 4
  shared-utility convention (domain-free helper passing plain values = contract).
- Include sites are classified by what the included file exposes and how the
  including file uses it (the include statement itself carries no knowledge).
- First pass: LLM (evaluator agent), every snippet inspected in source.
  Held-out replication set: no researcher verification, `verified_share` 0.0;
  the value is provisional by construction.

## Result

**ISI = 7/20 = 0.35** (contract 7, model 8, functional 5, intrusive 0).

All 7 contract sites are shared-utility sites under the Section 4 convention
(UI form helper, date library, generic setup handler, API access-check helper,
generic merge helper); none is a dedicated integration model. Without the
convention the same 7 sites read as functional and the value is 0.0. The model
mass is the active-record idiom: a module instantiates another module's business
object, fetches it, and reads its properties or constants. Frame composition of
the draw: 11 named-to-named, 7 named-to-Core, 2 Core-to-named.

## Sites

1. `htdocs/takepos/ajax/ajax.php:173` [TakePos->Categorie] `new Categorie` — **model**. Instantiates the category active record, calls `get_full_arbo('product', id, 1)` and reads `$val['id']` from the returned internal array structure (Q3).
2. `htdocs/comm/recap-client.php:62` [Core->Societe] `new Societe` — **model**. Residual page instantiates the third-party active record, `fetch($socid)`, passes the object to `societe_prepare_head` (Q3).
3. `htdocs/comm/propal/card.php:2031` [Propale->Product] `new Product` — **functional** (symmetric). The proposal card fetches the product and re-implements the product's price-level selection (`price_min` vs `multiprices_min[price_level]` under the `PRODUIT_MULTIPRICES` flags) to enforce the minimum-price rule; a pricing-rule change hits both modules (Q2).
4. `htdocs/product/dynamic_price/editor.php:155` [DynamicPrices->Core] `new Form` — **contract** (utility). Core UI form helper used through `selectarray(name, array, id)` and `textwithpicto(text, help, 1)`: domain-free helper, plain values (Section 4).
5. `htdocs/projet/class/api_tasks.class.php:630` [Projet->Api] `DolibarrApi::_checkAccessToResource('task', id)` — **contract** (utility). Generic access-check helper called with a resource name and an id. Annotated: the helper is a protected static reached through inheritance from the Api base class.
6. `htdocs/categories/class/categorie.class.php:42` [Categorie->Fournisseur] include `fourn/class/fournisseur.class.php` — **model**. The category class keeps registries mapping `'supplier'` to the class name `Fournisseur` and to the link table `categorie_fournisseur`; it knows the supplier model's class and table names (Q3, connascence of name).
7. `htdocs/contrat/document.php:173` [Contrat->Projet] `new Project` — **model**. Fetches the project active record by foreign key, reads `->title`, calls `getNomUrl(1)` (Q3).
8. `htdocs/adherents/admin/member.php:77` [Adherent->Core] include `core/actions_setmoduleoptions.inc.php` — **contract** (utility). Generic setup-constant save handler (config helper). Annotated borderline: the included file reads the including page's ambient variables (`$action`, `$arrayofparameters`, `$error`), a common-coupling shape; kept at contract because the helper is domain-free and the convention applies uniformly.
9. `htdocs/compta/paiement.php:779` [Comptabilite->Facture] `Facture::TYPE_DEPOSIT` — **model**. Invoice type constants label rows read from the invoice table (`$typearray[$objp->type]`): the consumer interprets the invoice model's type codes (Q3, connascence of meaning).
10. `htdocs/comm/propal/note.php:41` [Propale->Core] include `core/lib/propal.lib.php` — **functional**. The proposal module's own tab-building behavior (`propal_prepare_head($object)`) lives in the residual and takes the proposal object; the two sides implement one feature and change together (Q2).
11. `htdocs/user/class/api_users.class.php:811` [User->Api] `DolibarrApiAccess::$user->hasRight(...)` — **model**. Reads the Api module's public static state holding the authenticated user object and reads `->admin` on it (Q3).
12. `htdocs/compta/journal/sellsjournal.php:150` [Comptabilite->Facture] `Facture::TYPE_*` — **model**. Builds a direct SQL filter on the invoice table (`f.type IN (...)`) with the invoice type constants: read access to the upstream's operational table reflecting its internal model (Q3; shared-database read case).
13. `htdocs/compta/paiement_charge.php:111` [Comptabilite->Tax] `new PaymentSocialContribution` — **functional** (transactional). Between `$db->begin()` and `$db->commit()/rollback()` the page populates the payment object, calls `create()` and `addPaymentToBank()`; the operations must succeed or fail as one unit (Q2).
14. `htdocs/asset/list.php:40` [Asset->Core] include `core/lib/date.lib.php` — **contract** (utility). Date helper library (Section 4).
15. `htdocs/contrat/class/api_contracts.class.php:702` [Contrat->Api] `DolibarrApi::_checkAccessToResource('contrat', id)` — **contract** (utility). Same shape as site 5.
16. `htdocs/commande/list_det.php:54` [Commande->Core] include `core/class/html.formmargin.class.php` — **functional**. Under an `isModEnabled('margin')` guard the page calls `FormMargin::getMarginInfosArray($generic_commande)`: margin computation (a business rule) over the order object (Q2).
17. `htdocs/core/triggers/interface_50_modAgenda_ActionsAuto.class.php:377` [Core->Commande] `$object instanceof Commande` — **model**. The trigger receives the producer's own business object for `ORDER_CLASSIFY_BILLED` and reads `->ref`, `->actionmsg`: an event carrying the producer's domain model (Q3).
18. `htdocs/bookmarks/class/bookmark.class.php:267` [Bookmark->Core] `CommonObject::commonReplaceThirdparty($dbs, $origin_id, $dest_id, $tables)` — **contract** (utility). Generic static helper called with ids and a table-name list.
19. `htdocs/product/stock/product.php:869` [Stock->Expedition] `Expedition::STATUS_CLOSED` — **functional**. The stock page decides which shipment states count toward stock (`STOCK_CALCULATE_ON_SHIPMENT` vs `..._CLOSE`) and passes them to `load_stats_sending`: a stock-calculation rule tied to the shipment lifecycle; a lifecycle change hits both modules (Q2).
20. `htdocs/adherents/ldap.php:115` [Adherent->Core] `new Form` — **contract** (utility). Core UI form helper instantiated with the database handle; no further use in the file.
