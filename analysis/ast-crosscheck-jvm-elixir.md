# Syntax-tree cross-check of the JVM and Elixir scan graphs (extension E2)

Scope: the three JVM corpus repositories and the one Elixir repository whose graph
tier is `scan-verified` (elasticsearch, keycloak, ofbiz-framework, plausible).
Protocol: `analysis/EXTENSION-PLAN.md` section E2. Frozen values are not replaced;
this is a convergent-validity report.

Reproduce (from the lab root, clones at the pinned SHAs in `data/repos.csv`):

```
python3.13 scripts/ast_crosscheck_jvm.py elasticsearch
python3.13 scripts/ast_crosscheck_jvm.py keycloak
python3.13 scripts/ast_crosscheck_jvm.py ofbiz-framework
python3.13 scripts/ast_crosscheck_elixir.py plausible
```

Output: `data/derived/ast_crosscheck_jvm_elixir.json` (tree-parse edge sets with site
counts, one-sided edges with sample sites, metric values). Tool pins: tree-sitter
0.26.1, tree-sitter-language-pack 1.25.2 (`scripts/ENVIRONMENT.md`).

## Method

Only reference discovery is replaced. The frozen graph scripts are not restated:
they run unmodified, in process.

- **JVM.** `scripts/elasticsearch_graph.py`, `scripts/keycloak_graph.py`, and
  `scripts/ofbiz_graph.py` each run twice. The first run is untouched and must
  reproduce the frozen `graph.json` edge set, site counts, and metrics. In the second
  run the script's `IMPORT_RE` object is swapped for one that honors the same
  `findall()` contract but reads references from a tree-sitter parse. File scope,
  exclusions, module map, FQCN and package resolution, the declared graph, and the
  metric code (violations, SCCs, dependency attraction) are therefore the frozen
  code by construction.
- **Elixir.** `scripts/plausible_graph.py` runs once, unmodified, with its output
  directory pointed at a temporary directory. That run must reproduce the frozen
  `graph.json`, and it leaves the frozen file census, owner map, `defmodule` symbol
  table, and longest-prefix `resolve()` in memory. Those are reused; references come
  from the tree, and the frozen attribution rule (skip own definitions, one site per
  line and name) is applied to them.
- Each script checks first that the clone HEAD equals the SHA in `data/repos.csv`
  and that no tracked file differs, and runs a small built-in self-test of the
  discovery code.

Tree-parse discovery:

| Language | What counts as a reference |
|---|---|
| Java | import declarations; fully qualified names in code (type positions, expressions, annotations) that start with the repository's base package. `module-info.java` directives are not read as code names. |
| Java, keycloak only | the frozen same-package sibling scan is kept, but it searches the simple names the tree shows in type position instead of comment-stripped text. |
| Groovy (ofbiz-framework) | the grammar in the language pack has no import or type nodes (statements parse as generic command and unit runs, and a wildcard import is an error node). The tree is used to blank comment and string nodes; imports are then read with the frozen import pattern, and dotted names with one pattern, on the code that is left. This is a lexical use of the tree, weaker than the Java parse. |
| Elixir | `alias`, `import`, `use`, `require` (with `{...}` groups and `as:`) and every other module-name node, qualified or single segment, expanded through the file's alias table built in source order. |
| HEEx and EEx templates | each embedded Elixir expression is parsed as Elixir; remote component tags count as a reference to their module. |

Comments, string literals, text blocks, heredocs, docs, and sigil bodies are separate
node types and never count. Same-package references were handled by the frozen scan
for keycloak and ofbiz-framework (no spanning package exists in the latter) and not
for elasticsearch; the cross-check follows the frozen scan in each case.

## Results

All four baseline runs reproduce the frozen graphs exactly.

| Repo | Files parsed (with parse errors) | Edges scan | Edges tree | Both | Only scan | Only tree | Jaccard | Sites scan | Sites tree |
|---|---|---|---|---|---|---|---|---|---|
| elasticsearch | 16760 (3) | 660 | 660 | 660 | 0 | 0 | 1.0000 | 77421 | 77687 |
| keycloak | 5085 (0) | 74 | 74 | 74 | 0 | 0 | 1.0000 | 19616 | 19670 |
| ofbiz-framework | 1543 (0) | 159 | 160 | 159 | 0 | 1 | 0.9938 | 7197 | 7266 |
| plausible | 697 (4) | 146 | 148 | 146 | 0 | 2 | 0.9865 | 2723 | 3105 |

No edge of any frozen scan graph is missing from the tree-parse graph.

Metrics recomputed on the tree-parse graph, next to the frozen values:

| Repo | Violations (frozen / tree) | Cycles (frozen / tree) | Largest cycle (frozen / tree) | Dependency attraction (frozen / tree) | Any change |
|---|---|---|---|---|---|
| elasticsearch | 278 / 278 | 0 / 0 | 0 / 0 | 0.8242 / 0.8242 | no |
| keycloak | 14 / 14 | 1 / 1 | 4 / 4 | 0.8947 / 0.8947 | no |
| ofbiz-framework | n/c / n/c (no-declared-graph) | 2 / 2 | 10 / 10 | 0.9615 / 0.9615 | no |
| plausible | n/c / n/c (no-declared-graph) | 1 / 1 | 25 / 25 | 0.96 / 0.96 | no |

### Edges only in the tree parse

| Repo | Edge | Tree sites | Verdict |
|---|---|---|---|
| ofbiz-framework | base -> security | 1 | real reference the scan cannot see |
| plausible | consolidated_view -> auth | 8 | real reference the scan missed |
| plausible | installation_support -> site | 11 | false edge on the tree side |

- **ofbiz-framework, base -> security.**
  `framework/base/src/main/java/org/apache/ofbiz/base/util/HttpRequestFileUpload.java`
  line 285 calls `org.apache.ofbiz.security.SecuredUpload.isValidFile(...)` by its
  fully qualified name, with no import. An import scan cannot see it. Both modules
  already sit in the 10-module cycle, so no metric moves.
- **plausible, consolidated_view -> auth.**
  `extra/lib/plausible/consolidated_view.ex` line 15 has
  `alias Plausible.{Repo, Site, Auth.User}` and then uses `User.t()` and `%User{}`
  (lines 19, 20, 152 and others). The frozen directive pattern consumes the trailing
  dot of `Plausible.` before the `{...}` group can match, so grouped aliases never
  enter the scan's alias table and `User` stays unresolved. Both modules are already
  in the single 25-module cycle, and `auth` is not the fan-in maximum.
- **plausible, installation_support -> site.** Files under
  `extra/lib/plausible/installation_support/checks/` use a bare `State` (for
  example `url.ex` lines 15 and 16). The alias comes from the `use
  Plausible.InstallationSupport.Check` macro, which the tree parse does not expand.
  The frozen symbol table records a nested `defmodule State` in
  `lib/plausible/sites/index.ex` under its short name, so the bare name resolves
  there. The real target is in the same module as the caller. This is the only
  cross-module mis-resolution of that kind in the repository. Without it the
  tree-parse graph has 147 edges and the Jaccard agreement is 0.9932.

### Edges only in the scan

None in any of the four repositories.

### Site-level differences on shared edges

- **Imports agree site for site** in elasticsearch (77421) and keycloak (18531). In
  ofbiz-framework the scan has one import site the tree parse rejects:
  `framework/webtools/src/main/groovy/org/apache/ofbiz/webtools/entity/ProgramExport.groovy`
  line 52 is an `import` line inside a string literal (a script template). The edge
  webtools -> entity has other sites.
- **Fully qualified names in code** add 266 sites on 47 existing edges in
  elasticsearch, 55 on 9 in keycloak, and 70 in ofbiz-framework (69 on existing
  edges). Example:
  `libs/logstash-bridge/src/main/java/org/elasticsearch/logstashbridge/plugins/IngestCommonPluginBridge.java`
  line 24 reads `org.elasticsearch.ingest.common.AppendProcessor.TYPE` without an
  import; the same file imports other types from that module.
- **keycloak same-package sites: 1085 in the scan, 1084 in the tree parse.** Three
  scan sites are double counts: the sibling name was matched inside the file's own
  import of that sibling (for example
  `model/jpa/src/main/java/org/keycloak/models/workflow/RunWorkflowTask.java` line
  14, a static import of `Workflows`), which the import pass had already counted.
  Two tree sites are missed by the scan: in
  `services/src/main/java/org/keycloak/services/clientpolicy/executor/IntentClientBindCheckExecutorFactory.java`
  a URL in a string on line 37 contains `//`; the scan's comment pattern cuts the
  line there, the string pattern then swallows the following lines up to the next
  quote, and the reference to `ClientPolicyExecutorProvider` on line 40 is lost.
  `SamlProtocol.java` loses `ArtifactResolverProcessingException` the same way.
  Both edges (services -> server-spi-private) have many other sites.
- **plausible: 2723 scan sites, 3105 tree sites.** The tree parse also counts
  struct patterns and bare module arguments through an alias (`%Site{}`), grouped
  alias directives, and calls on single-segment modules (`Plausible.ee?()`), none of
  which the scan patterns match. These fall on edges the scan already has, apart
  from the two edges above.

### Parse errors

Three elasticsearch files and four plausible templates contain an error node
(listed by count in the JSON). Their imports and module names were still read:
elasticsearch import sites match the scan exactly.

## Reading

The regex scans and the syntax tree agree on every frozen edge in all four
repositories. The tree parse adds three edges in total: two real references the
scans could not or did not see, and one false edge that comes from a macro-injected
alias. Violations, cycle count, largest cycle, and dependency attraction are
identical under either graph, so no headline value would change.

## Limits

- The JVM tree parse does not resolve simple names through scopes; inherited or
  nested types that shadow a same-package sibling are not modeled (keycloak).
- Groovy discovery is lexical (see the method table); names inside GString
  interpolation are not read. One file needed a guard because the grammar loses
  track of string nodes after an escaped quote inside a triple-quoted string.
- The Elixir alias table is per file, not per lexical scope; `__MODULE__.Child` and
  aliases injected by `use` macros are not expanded.
- String-reference channels (service registries, SPI files, runtime dispatch) are
  out of scope here, as they are for the frozen graphs.
