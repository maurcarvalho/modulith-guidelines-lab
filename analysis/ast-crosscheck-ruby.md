# Syntax-tree cross-check of the scan graphs: Ruby

Extension plan E2, ruby-rails part: canvas-lms, discourse, forem, gitlabhq, mastodon,
openproject, solidus, spree. Frozen values are not replaced by anything here; this is
a convergent-validity report. Machine-readable results:
`data/derived/ast_crosscheck_ruby.json`.

## Method

`scripts/ast_crosscheck_ruby.py <repo> [...]` runs each repository's frozen extraction
script unmodified and in-process, so the module map, the constant index, the lexical
nesting rules, and longest-prefix resolution are the frozen ones, not copies. Only
reference discovery changes. Every source file the frozen script reads is served as a
byte-aligned mask built from a tree-sitter parse (tree-sitter 0.26.1,
tree-sitter-language-pack 1.25.2; `ruby` and `embeddedtemplate` grammars): bytes that
belong to a constant-reference node are kept in place, every other byte becomes a
space, and line breaks are preserved. The frozen regex then tokenizes a text in which
comments, string and heredoc bodies, `%w` word lists, symbols, hash keys, and ERB
template text no longer exist.

A reference is a `constant` node or a static `scope_resolution` chain (`A::B`,
`::A::B`), including those inside `#{}` interpolation. Not references: class and
module definition names, constant assignment targets, method names (`Integer(x)`,
`client.Issue`), and the constant after a dynamic scope (`obj.klass::X`). File scope
and exclusions are the frozen script's own, because the frozen script still walks the
tree.

Three adaptations follow from how the frozen scripts work. For discourse and
canvas-lms, whose scans read definitions from file content and skip definition names
themselves, the mask keeps `class`/`module`/`end` keywords and definition names, and
the first (index) read of each file is served raw so the constant index is identical
to the frozen run. For gitlabhq only `app/` and `lib/` are masked, since the script
also reads inflection initializers as data. For ERB, each non-comment directive's code
is parsed as Ruby and the directive delimiters are kept.

Two controls run for every repository and passed for all eight: with masking switched
off the harness reproduces the frozen `graph.json` edge set exactly, and the metric
code in the cross-check script reproduces the published violations, cycle count,
largest cycle, and dependency attraction from the frozen edges.

## Results

| Repo | Edges scan | Edges tree | Both | Only scan | Only tree | Jaccard | Headline metrics that change |
|---|---|---|---|---|---|---|---|
| canvas-lms | 86 | 84 | 84 | 2 | 0 | 0.9767 | violations 19 to 17; dependency attraction 0.2203 to 0.2034 |
| discourse | 80 | 79 | 79 | 1 | 0 | 0.9875 | none |
| forem | 84 | 84 | 84 | 0 | 0 | 1.0000 | none |
| gitlabhq | 338 | 337 | 337 | 1 | 0 | 0.9970 | none |
| mastodon | 22 | 22 | 22 | 0 | 0 | 1.0000 | none |
| openproject | 80 | 78 | 78 | 2 | 0 | 0.9750 | violations 74 to 72; largest cycle 19 to 18 |
| solidus | 19 | 16 | 16 | 3 | 0 | 0.8421 | violations 11 to 9; dependency attraction 0.8571 to 0.7143 |
| spree | 9 | 7 | 7 | 2 | 0 | 0.7778 | violations 4 to 3 |

Across the eight repositories the scan has 718 edges and the tree parse 707; all 707
are in the scan, and no edge appears only in the tree parse. The cycle count is 1 in
every repository under both graphs. All 11 scan-only edges were opened; every one
rests entirely on text that is not a constant reference: string literals (8 edges),
symbol literals (2), and one edge on a definition name plus an identifier-prefix
match. Several of these are real runtime couplings through a string channel
(polymorphic type names, registry keys, serializer namespaces), which the frozen
scripts for solidus, spree, forem, openproject, and canvas-lms merged into edges by
design. The disagreement is therefore about channel, not about misresolution.

One change crosses a proposed default: solidus dependency attraction falls from 0.8571
to 0.7143, across the 0.8 default, because the `sample -> core` edge has no constant
reference inside the scanned `app/` and `lib/` scope.

### canvas-lms

Jaccard 0.9767. Scan-only: `rubocop-canvas -> bookmarked_collection` (1 site) and
`rubocop-canvas -> canvas-core` (1 site). Both are symbol literals inside lint-cop
matchers: `node.receiver.short_name == :BookmarkedCollection`
(`cops/style/concat_array_literals.rb:25`) and `node.const_name == :Shard`
(`cops/lint/no_high_cardinality_statsd_tags.rb:113`). The cops name the constants
they police; they do not reference them. Both edges were undeclared, so violations go
from 19 to 17 and the residual host's fan-in from 13 to 12 (dependency attraction
0.2203 to 0.2034). Cycles unchanged (1, size 12). Cross-module sites rise from 1,436
to 1,565: the tree parse sees constants inside interpolation and heredoc bodies that
the scan's string stripping removed. 9 of 3,987 parsed files had syntax-error nodes.

### discourse

Jaccard 0.9875. Scan-only: `core -> discourse-ai` (4 sites), all in two core
migrations where a `%w[ReviewableAiChatMessage ReviewableAiPost]` word list maps
plugin names to reviewable type strings (`db/migrate/20250212045125_...rb:12`,
`db/migrate/20250305233449_...rb:9`). String data, not references. No headline metric
changes (cycles 1, size 15; dependency attraction 0.8889). Sites 7,817 to 7,381.

### forem

Jaccard 1.0; identical 84-edge set, no metric changes. Sites drop from 2,938 to 2,501
(string-embedded names such as `class_name: "Article"` and definition names no longer
count), but no edge depended on them alone.

### gitlabhq

Jaccard 0.9970. Scan-only: `Ci -> Integrations` (4 sites), the multi-line word list
`INTEGRATION_TYPES = %w[Integrations::Harbor ...]` in `app/models/ci/build.rb:49-52`.
The frozen scan strips quoted strings but not `%w` lists that span lines. No metric
changes (cycles 1, size 53; dependency attraction 0.9815). At site level 20,472 sites
agree, 132 are scan-only (sampled: `%w` lists, definition names such as
`class ProjectSetting < ApplicationRecord` in background migrations, a method name
`client.Issue`), and 251 are tree-only (sampled: all constants inside `#{}`
interpolation, which the scan removes together with the string body). 0 of 11,370
files had syntax errors.

### mastodon

Jaccard 1.0; identical 22-edge set, no metric changes. Sites 1,249 to 1,245. The
frozen scan already stripped comments and strings.

### openproject

Jaccard 0.9750. Scan-only: `boards -> backlogs` (1 site) and `core -> backlogs`
(2 sites). All three are polymorphic type strings: `linked_type: "Sprint"`
(`modules/boards/app/services/boards/sprint_task_board_create_service.rb:81`) and
`"[]BacklogBucket"`, `"[]Sprint"` in two core filter-dependency representers (line 53
each). Both edges were undeclared, so violations go from 74 to 72. Without them
`backlogs` leaves the cycle: largest cycle 19 to 18. Cycle
count and dependency attraction (0.9677) unchanged. 16 of 7,382 files had syntax-error
nodes.

### solidus

Jaccard 0.8421 (3 of 19 edges are scan-only; the graph is small).

- `core -> admin` (1 site): the string `"SolidusAdmin"` in a generator status message
  (`core/lib/generators/solidus/install/install_generator.rb:188`).
- `core -> legacy_promotions` (6 sites): string registry keys such as
  `promotion_config.calculators["Spree::Promotion::Actions::CreateAdjustment"]`
  (`core/lib/spree/core/environment/calculators.rb:13-38`). The frozen graph already
  flags all 6 as string sites.
- `sample -> core` (2 sites): `module Spree` (a definition name,
  `sample/lib/spree/sample.rb:6`) and `module SpreeSample`
  (`sample/lib/spree_sample.rb:6`), where the frozen regex matched the `Spree` prefix
  of a longer identifier.

Violations 11 to 9 (the two `core ->` edges were undeclared). Core fan-in 6 to 5, so
dependency attraction 0.8571 to 0.7143. Cycle unchanged (1, size 5). `sample -> core`
is a declared gemspec dependency and is exercised by the sample data loaders under `sample/db/samples/`, outside
the scanned scope, so the tree-parse value understates core's real attraction; the
finding is that the frozen edge was right for the wrong reason.

### spree

Jaccard 0.7778 (2 of 9 edges are scan-only; the graph is small).

- `admin -> api` (4 sites): namespace strings such as
  `serializer_for(record, namespace: 'Spree::Api::V3')`
  (`spree/admin/app/helpers/spree/admin/json_preview_helper.rb:55-70`).
- `core -> emails` (1 site): an engine-presence check by class name string,
  `.include?('Spree::Emails::Engine')` (`spree/core/lib/spree/core/components.rb:21`).

Violations 4 to 3 (`core -> emails` was a violation; `admin -> api` is declared).
Cycle count stays 1 and the largest cycle stays 4. Dependency attraction 0.8
unchanged.

## Limits

- The frozen regex still tokenizes the mask, so a regex quirk that applies to real
  constant tokens survives. Observed: the solidus/spree pattern can match the `Spree`
  prefix of a longer constant (2 tree-run sites in spree, 0 in solidus, none
  edge-relevant); the mastodon pattern ignores `::Foo` top-level-anchored references
  on both sides.
- Unqualified references that the frozen resolution cannot attribute stay invisible on
  both sides; this check tests discovery, not resolution.
- Definition names are treated as non-references. A class reopened from another module
  (`class Spree::Product` in a sibling gem) is therefore not counted by the tree
  parse. No edge in the eight repositories depended on such a site alone except
  `sample -> core` in solidus, where the definition is a namespace opener, not a
  reopen.
- tree-sitter is error-tolerant; 27 of 35,747 parsed files contained error nodes, all
  of them `.rb` files. Constants in the recovered parts of those files
  are still counted.
