# Module map: dolibarr/dolibarr

- Clone URL: https://github.com/dolibarr/dolibarr.git
- Pinned SHA: 07db77f07132a55c943bcee6a162ce7b1b9a1d0f
- Clone date: 2026-07-17
- Group: B (organic ERP/CRM monolith with an explicit in-house module system)
- Ecosystem: php (no framework; in-house module mechanism, single htdocs/ webroot)
- Frozen at screening (Phase 2). Machine-readable twin: data/module-maps/dolibarr.json

## Chosen method

`explicit-config` (playbook §2 first priority). The boundary artifact is Dolibarr's
own module-descriptor system: `htdocs/core/modules/modXxx.class.php`, 95 descriptor
classes extending `DolibarrModules`, each declaring module identity (`$this->numero`,
`$this->name`, `$this->family`, `$this->rights_class`) and, in 37 of 95 cases, a
non-empty `$this->depends` array (a partial declared dependency graph, Study B input,
NOT computed at screening). This matches the roster ground-truth claim
("htdocs/core/modules + modXxx.class.php descriptors"): ground truth FOUND.

Caveat on path derivation: the descriptors declare identity, rights, menus, and
activation dependencies, but NOT source-path globs. The name -> directory mapping is
Dolibarr's own convention (module name / `rights_class` lowercased = top-level
directory under htdocs/). The mapping was scripted: 58/95 descriptors auto-match a
htdocs/ directory by case-insensitive name (underscores stripped, e.g.
modSupplierInvoice -> htdocs/supplier_invoice); 21 more were hand-mapped through the
documented alias table below (legacy French names and nested legacy locations), every
target verified to exist at the pinned SHA; 16 descriptors are core-resident feature
modules with no dedicated source directory (listed below), their code lives inside
htdocs/core and they are NOT separately mappable.

## Named modules: 79 (of 95 declared)

58 auto-matched (descriptor name = directory name): Ai, Api, Asset, Barcode,
BlockedLog, Bom, BookCal, Collab, Commande, Contrat, Cron, DataPolicy, Dav, DebugBar,
Don, ECM, EmailCollector, EventOrganization, Expedition, ExpenseReport, FTP, HRM,
Holiday, Intracommreport, KnowledgeManagement, Loan, MailmanSpip, Margin,
ModuleBuilder, Mrp, MultiCurrency, OpenSurvey, Partnership, Paypal, Printing,
Product, Projet, QuickMemo, Reception, Recruitment, Resource, Salaries, Societe,
Stripe, Subtotals, SupplierInvoice, SupplierOrder, SupplierProposal, TakePos, Ticket,
User, Variants, WebPortal, WebServices, Webhook, Website, Workstation, Zapier.

21 alias-mapped (legacy names / nested legacy paths, targets verified):

| Descriptor | Source dir |
|---|---|
| modAccounting | htdocs/accountancy |
| modAdherent | htdocs/adherents |
| modAgenda | htdocs/comm/action |
| modBanque | htdocs/compta/bank |
| modBookmark | htdocs/bookmarks |
| modCategorie | htdocs/categories |
| modClickToDial | htdocs/asterisk |
| modComptabilite | htdocs/compta (remainder; see precedence) |
| modDynamicPrices | htdocs/product/dynamic_price |
| modExport | htdocs/exports |
| modFacture | htdocs/compta/facture |
| modFicheinter | htdocs/fichinter |
| modFournisseur | htdocs/fourn |
| modImport | htdocs/imports |
| modMailing | htdocs/comm/mailing |
| modPaymentByBankTransfer | htdocs/compta/paymentbybanktransfer |
| modPrelevement | htdocs/compta/prelevement |
| modPropale | htdocs/comm/propal |
| modStock | htdocs/product/stock |
| modStockTransfer | htdocs/product/stock/stocktransfer |
| modTax | htdocs/compta/tva + localtax + charges + sociales |

Convention-owned extra globs (rights_class ownership, documented judgment):
Societe additionally owns htdocs/contact (contacts are part of the third-party
module); Expedition additionally owns htdocs/delivery (delivery receipts belong to
the shipment module).

16 declared modules with NO dedicated source directory (core-resident feature
toggles; not mappable as source partitions, excluded from the named-module count of
the map but counted in modules_declared): DocumentGeneration, ExternalRss, Fckeditor,
GeoIPMaxmind, Gravatar, Incoterm, Label, Ldap, Notification, Oauth, ProductBatch,
ReceiptPrinter, Service (shares htdocs/product with modProduct), SocialNetworks,
Syslog, Workflow.

## Precedence rule

Globs nest by design; the most specific (longest) matching glob wins:
Product > Stock > StockTransfer; Product > DynamicPrices;
Comptabilite (htdocs/compta remainder) > Facture / Banque / Prelevement /
PaymentByBankTransfer / Tax.

## Residual module

`Core` (marked residual, does not count toward the named minimum):
htdocs/core (framework: lib/, class/, menus/, tpl/, triggers/, hooks, and the
per-module numbering/document submodules under htdocs/core/modules/<module>/),
htdocs/admin (setup UI), htdocs/public (unauthenticated entry points), htdocs/theme
(CSS themes), htdocs/install (installer PHP), htdocs/comm and htdocs/compta
top-level remainders, root-level entry files (index.php, main.inc.php,
master.inc.php, document.php, viewimage.php, filefunc.inc.php, waf.inc.php),
and scripts/ (CLI cron utilities of the same deployable).

`module_map_coverage` (source files in named modules / all in-scope source files,
extensions php/js/css/scss/less/ts/html): 1360 / 3119 = **0.436**. The residual is
large and real: 20+ years of shared framework core (htdocs/core alone: 806 source
files) plus shared UI surfaces. Metrics touching the residual describe this
remainder, not a designed module.

## Exclusions (canonical list, reused by LOC, graph, CCI)

- htdocs/includes/ (vendored third-party libraries)
- htdocs/langs/ (i18n data)
- htdocs/custom/ (empty placeholder for external modules)
- htdocs/install/mysql/ (SQL schema + seed data), htdocs/install/doctemplates/
  (ODT document templates)
- test/, dev/ (developer tooling), doc/, .github/, .phan/

## Merge convention and bot authors (24-month window before 2026-07-17)

- 18,919 commits total, 4,513 merge commits (24%); 4,456 of 14,406 non-merge
  commits carry a squash "(#NNNN)" suffix (31%); heavy direct maintainer commits to
  the development branch. Classification: **mixed**.
- Bot authors found (Amendment 2 standard pattern; no per-repo service accounts
  beyond these in the top-100 author audit): github-actions[bot] (93),
  dependabot[bot] (16). Bot-excluded non-merge commits in 24 months: 14,297.

## Boundary declaration / enforcement (stratification facts)

- boundary_decl: `manifest` (the 95 modXxx.class.php descriptors; 37 declare
  non-empty `$this->depends`).
- boundary_enforcement: `none`. `$this->depends` is checked only at runtime module
  activation (admin UI), never against source references. No deptrac, no
  phparkitect (grep over repo config and workflows). PHPStan level 10 runs in CI
  (.github/workflows/phpstan.yml) but performs type analysis, not boundary rules.
- boundary_ci_blocking: null (no boundary enforcement exists to block).

## Known invisible channels (to quantify in full evaluation, not at screening)

Dolibarr hooks system (`$hookmanager->executeHooks`), triggers
(htdocs/core/triggers), `$conf->global` feature flags, dol_include_once string-path
includes, and runtime activation `$this->depends`. Named here per protocol; counted
only in Phase 3.
