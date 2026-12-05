# Syntax-tree cross-check of the scan graphs: TypeScript/JavaScript

Extension plan E2, ts-js part: backstage, ghost, kibana, outline. Frozen values are
not replaced by anything here; this is a convergent-validity report.
Machine-readable results: `data/derived/ast_crosscheck_tsjs.json`.

## Method

`scripts/ast_crosscheck_tsjs.py <repo>` re-extracts the module-level edge set with
reference discovery done on a syntax tree (tree-sitter 0.26.1,
tree-sitter-language-pack 1.25.2; typescript, tsx, and javascript grammars). A
reference is the specifier of an import statement (including `import x = require()`),
an export-from statement, a `require()` call, or an `import()` expression (including
type-position `import('x').T`) whose argument is a string or a template literal
without substitutions. `require.resolve()` counts only for ghost, where the frozen
scan counted it. Text in comments, strings, and template bodies cannot match.

Everything else is the frozen scan's own logic: the file list and exclusions, the
frozen module map, and specifier resolution. Helpers and regexes are imported from
the frozen scripts; resolution code that lives inside a frozen `main()` is copied.
For backstage the scope adjustments of `scripts/backstage_metrics.py` apply to both
sides (template directories dropped, cross-package relative imports merged); its two
hand-dropped code-generation string sites are dropped on the scan side only.

Two guards run on every invocation and abort on failure:

1. The frozen regexes, pushed through this script's file list and resolution,
   reproduce the frozen graph exactly (every edge and every site count). All four
   repositories pass, so each difference below is a discovery difference.
2. The metric definitions, applied to the frozen edge set, reproduce the values in
   `data/raw/<repo>/metrics.json`. All four pass.

The clone HEAD is checked against the SHA in `data/repos.csv` before parsing.

Reproduce (lab root, about 15 seconds in total):

```
for r in backstage ghost kibana outline; do
  python3.13 scripts/ast_crosscheck_tsjs.py $r \
      --summary data/derived/ast_crosscheck_tsjs.json > /dev/null
done
```

stdout carries the tree-parse edge set (`[from, to, sites]` triples).

## Edge agreement

| Repo | Files parsed | Edges scan | Edges tree | Both | Only scan | Only tree | Jaccard | Sites scan | Sites tree |
|---|---|---|---|---|---|---|---|---|---|
| backstage | 5,435 | 1,624 | 1,626 | 1,624 | 0 | 2 | 0.9988 | 6,097 | 6,099 |
| ghost | 3,930 | 53 | 53 | 53 | 0 | 0 | 1.0000 | 1,602 | 1,600 |
| kibana | 63,264 | 11,827 | 11,816 | 11,812 | 15 | 4 | 0.9984 | 85,859 | 85,825 |
| outline | 1,006 | 25 | 25 | 25 | 0 | 0 | 1.0000 | 524 | 524 |

The kibana parse covers the same 63,264 files as the frozen full-graph scan.

## Headline metrics, frozen next to tree parse

| Repo | Metric | Frozen | Tree parse | Changed |
|---|---|---|---|---|
| backstage | violations | 100 | 100 | no |
| backstage | cycles | 2 | 2 | no |
| backstage | largest cycle | 74 | 74 | no |
| backstage | dependency attraction | 0.9825 (225/229) | 0.9913 (227/229) | yes, same side of 0.8 |
| ghost | violations | 0 | 0 | no |
| ghost | cycles | 0 | 0 | no |
| ghost | largest cycle | 0 | 0 | no |
| ghost | dependency attraction | 0.1765 | 0.1765 | no |
| kibana | violations (sampled scope, headline) | 1 | 0 | yes |
| kibana | violations (full graph) | 103 | 90 | yes |
| kibana | cycles | 3 | 1 | yes |
| kibana | largest cycle | 368 | 47 | yes |
| kibana | dependency attraction | 0.3585 (441/1230) | 0.3569 (439/1230) | yes, same side of 0.8 |
| outline | violations | n/c (no-declared-graph) | n/c | no |
| outline | cycles | 1 | 1 | no |
| outline | largest cycle | 5 | 5 | no |
| outline | dependency attraction | 0.875 | 0.875 | no |

## Per repository

### outline

Identical: 25 edges, 524 cross-module sites on both sides. Nothing to explain.

### ghost

Edge sets identical. Two scan sites have no tree counterpart; both are JSDoc type
references inside comments and both edges survive through other sites:

- `ghost/core/core/server/services/custom-redirects/validation.js:16`,
  `@param {import('@tryghost/adapter-base-redirects').RedirectConfig[]}`
- `ghost/core/core/server/services/route-settings/dynamic-routing-service.js:23`,
  `@typedef {import('@tryghost/adapter-base-route-settings').RouteSettingsStore}`

### backstage

No scan-only edge. The two code-generation string sites that the frozen metrics
script drops by hand are absent from the tree parse without any hand list, which
confirms that manual correction.

Two tree-only edges, one site each, both real references the scan missed:

| Edge | Site |
|---|---|
| `@backstage/cli-node` -> `@backstage/cli` | `packages/cli-node/.eslintrc.js:17` |
| `@backstage/ui` -> `@backstage/cli` | `packages/ui/.eslintrc.js:2` |

Both read `...require('@backstage/cli/config/eslint-factory')(__dirname)`. The frozen
`require` regex carries a lookbehind that rejects a preceding `.` (meant to skip
`foo.require(`), so a spread `...require(` is skipped too. Both edges are declared
(violations stay at 100). Fan-in of `@backstage/cli` rises from 225 to 227 of 229,
moving dependency attraction from 0.9825 to 0.9913; it was already above the 0.8
default.

### kibana

15 scan-only edges (all listed; fewer than 20 exist):

| Edge | Scan sites | Why the tree parse has no site |
|---|---|---|
| `@kbn/esql-scripts` -> `@kbn/i18n` | 6 | import text inside code-generation template literals |
| `@kbn/core-chrome-app-menu` -> `@kbn/core` | 1 | JSDoc `@example` block |
| `@kbn/core-chrome-browser` -> `@kbn/core` | 1 | JSDoc `@example` block (`contracts.ts:133`) |
| `@kbn/core-chrome-browser` -> `@kbn/shared-ux-utility` | 1 | JSDoc `@example` block |
| `@kbn/core-deprecations-server` -> `@kbn/i18n` | 1 | JSDoc `@example` block |
| `@kbn/core-plugins-server` -> `@kbn/core` | 1 | JSDoc `@example` block |
| `@kbn/dependency-usage` -> `@kbn/projects-solutions-groups` | 1 | commented-out import |
| `@kbn/eslint-plugin-imports` -> `@kbn/code-editor` | 1 | lint message string (`... from "@kbn/code-editor" ...`) |
| `@kbn/esql-utils` -> `@kbn/fleet-plugin` | 1 | commented-out import (`sources.ts:73`) |
| `@kbn/object-versioning-utils` -> `@kbn/object-versioning` | 1 | commented-out import, comment says it avoids a cycle |
| `@kbn/observability-shared-plugin` -> `@kbn/react-kibana-mount` | 1 | `// FIXME use import ...` comment |
| `@kbn/react-kibana-context-root` -> `@kbn/core-chrome-layout-constants` | 1 | commented-out import |
| `@kbn/security-solution-plugin` -> `@kbn/security-solution-serverless` | 1 | commented-out import, comment says it would create a circular dependency |
| `@kbn/securitysolution-autocomplete` -> `@kbn/core` | 1 | commented-out import |
| `@kbn/securitysolution-list-api` -> `@kbn/core` | 1 | commented-out import |

All 43 scan-only sites (29 file and specifier pairs, listed in the JSON) were opened:
every one is a line comment, a JSDoc block, a string, or a template-literal body. No
real import is missing from the tree parse, although 508 of the 63,264 files parse
with at least one syntax-error node.

4 tree-only edges, one site each, all real and all declared:

| Edge | Site | Why the scan missed it |
|---|---|---|
| `@kbn/alerts-ui-shared` -> `@kbn/response-ops-form-generator` | `.../kbn-alerts-ui-shared/src/common/utils/action_type_model_utils.ts:126` | `import(/* webpackPrefetch: true */ '...')`: comment before the specifier |
| `@kbn/content-management-storybook` -> `@kbn/content-list-mock-data` | `.../kbn-content-management-storybook/index.ts:58` | `// ...` comment lines inside the export braces break the clause character class |
| `@kbn/core` -> `@kbn/core-analytics-browser` | `src/core/public/index.ts:144` | same (`// Shippers` inside the braces) |
| `@kbn/core` -> `@kbn/core-analytics-server` | `src/core/server/index.ts:542` | same |

Effect on the metrics:

- **Violations.** 13 of the 15 scan-only edges are undeclared, which is expected for
  text that is not an import. The full-graph count falls from 103 to 90. The single
  sampled-scope violation behind the frozen headline value
  (`@kbn/security-solution-plugin` -> `@kbn/security-solution-serverless`,
  `scripts/telemetry/build_ebt_data_view.ts:15`) is a commented-out import, so the
  sampled count is 0 under the tree parse.
- **Cycles.** The frozen strongly connected components have sizes 368, 3, 2; the
  tree-parse graph has one of size 47. Removing single scan-only edges from the
  frozen graph shows where the difference comes from:
  `@kbn/esql-utils` -> `@kbn/fleet-plugin` alone takes the largest component from 368
  to 108, `@kbn/core-chrome-browser` -> `@kbn/core` alone from 368 to 302, the
  `security-solution-serverless` edge dissolves the 3-cycle, and the
  `object-versioning` edge dissolves the 2-cycle. Two of those four comments state
  that the import is left out to avoid a cycle. Removing the 15 scan-only edges
  yields the single 47-module component; the 4 tree-only edges do not change it.
- **Dependency attraction.** `@kbn/i18n` loses two false in-edges (441 to 439 of
  1,230): 0.3585 to 0.3569, below the 0.8 default on both sides.

## Reading

Edge-level agreement is 0.998 or higher in all four repositories and exact in two.
The scan errs in both directions, with comment and string text as the only source
of false edges and three regex blind spots as the only source of misses (a comment
inside import or export braces, a comment before an `import()` specifier, a spread
before `require`). For ghost, outline, and backstage no headline value moves across
a threshold or changes a verdict; backstage dependency attraction shifts by two
in-edges. Kibana is the exception in size, not in agreement: fifteen false edges out
of 11,827 are enough to change its cycle count (3 to 1), its largest cycle (368 to
47), and both violation counts (1 to 0 sampled, 103 to 90 full graph). Large cyclic
cores are sensitive to single edges, and the false edges here are commented-out
imports that developers removed for that reason.

## Limits

- Tree-sitter is error tolerant. Files with syntax-error nodes (outline 21, ghost 12,
  backstage 5, kibana 508) still yield references, and the site-level diff shows no
  real import lost, but a reference inside an unparsed region that the regex also
  missed would be invisible to both sides.
- Computed specifiers (`require(variable)`, templates with substitutions) stay out
  of both graphs, as in the frozen scans.
- `require.resolve()` is counted only where the frozen scan counted it (ghost).
  Counting it elsewhere is a change of reference definition, not of discovery, and
  was not measured.
- Resolution is shared by construction, so this check cannot detect a resolution
  error common to both sides.
