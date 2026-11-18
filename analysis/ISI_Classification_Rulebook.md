
# ISI Classification Rulebook (grounded in Khononov 2025, page-cited)

*Provenance note: the 7-reader notes payload was not delivered (template variable came through empty). This rulebook is therefore built from a direct read of the source PDF — Chapter 7 "Integration Strength" (pp. 121–148), the connascence chapter (Ch. 6, pp. 97–118), the structured-design chapter (Ch. 5, pp. 81–95), and the Balanced Coupling numeric model (Ch. 10, pp. 189–198). Where the book leaves a decision to judgment, Section 6 says so explicitly.*

Integration strength orders four **interface types** by *how much knowledge crosses the module boundary*, i.e. the probability that a change in the upstream module ripples into the downstream module (pp. 121, 143, Fig. 7.14 p. 143). Three of the four levels carry an internal **degree** dimension measuring the *complexity* of that shared knowledge; intrusive coupling does not (p. 143). Strength is a function of shared knowledge **only** — not of transport, sync/async, or physical connection (pp. 146–147).

---

## 1. The four levels — book-faithful definitions

Ordered weakest → strongest (least → most knowledge shared).

### 1.1 Contract coupling (weakest)
**Definition:** "Modules are contract-coupled if they communicate through an integration-specific model: a contract." A contract is *a model of a model* — it abstracts away extraneous business-domain information and is **not** used to implement the upstream module's functionality (p. 134).
- **Knowledge-sharing criterion:** only an integration-dedicated model crosses the boundary; the implementation model stays encapsulated. Contract is stable, versionable, and can expose multiple versions simultaneously (pp. 135–136).
- **Degrees:** the five levels of **static connascence** — connascence of name < type < meaning < position < algorithm (p. 139, Fig. 7.11). Key invariant: *even the strongest degree of contract coupling shares less knowledge than the weakest degree of model coupling*, because the knowledge type differs (contract ≠ implementation detail) (p. 139).
- Structured-design analog: **data coupling** (p. 143). Numeric strength = **1** (p. 191).

### 1.2 Model coupling
**Definition:** "Model coupling takes place when the same model of the business domain is used by multiple modules." This level assumes sharing **data models only** — sharing behavior belongs to functional coupling (pp. 128, 133).
- **Knowledge-sharing criterion:** the upstream module's *internal* domain model (or a subset) is exposed across the boundary and reused downstream; a leak of implementation detail, but one intentionally exposed and documentable, and more stable than behavior (pp. 128–129, 133–134).
- **Degrees:** the five levels of **static connascence** (name < type < meaning < position < algorithm), same scale as contract (pp. 131–132, Fig. 7.8).
- Structured-design analog: **stamp coupling** — records may carry more than needed (pp. 133 fn. 3, 143). Numeric strength = **3** (p. 191).

### 1.3 Functional coupling
**Definition:** "Two modules are functionally coupled if their functionalities are interrelated" — shared business rules, invariants, algorithms (business logic). A business-requirement change is likely to cascade to all coupled modules (pp. 125–126).
- **Knowledge-sharing criterion:** shared *behavior/business responsibility*. **No upstream–downstream direction** — knowledge flows both ways, so both modules are upstream (p. 126).
- **Degrees** (weak → strong within the level; all rank high):
  1. **Sequential (temporal)** — actions must be invoked in a particular order; maps to connascence of **execution** and **timing** (p. 125).
  2. **Transactional** — operations must succeed/fail as one unit of work; symptom is concurrency control over shared data; maps to connascence of **value** and **identity** (pp. 125–126).
  3. **Symmetric** — two modules implement the *same* functionality that must change simultaneously; a DRY violation; highly implicit (modules need not be aware of each other yet must change together) (pp. 126–127).
- Structured-design analogs: **common + external + control** coupling (p. 143). Numeric strength = **8**, symmetric = **9** (p. 191).

### 1.4 Intrusive coupling (strongest)
**Definition:** "the downstream module communicates through, and thus depends on, the implementation details of the upstream module" — details never intended for integration (pp. 122–123).
- **Knowledge-sharing criterion:** *maximal*. All knowledge about the upstream module (functionality and how it is implemented) is assumed shared; breaks encapsulation; the upstream authors never accounted for this integration (p. 124).
- **Degrees:** **none.** Intrusive coupling is all-or-nothing; it is the one level with no degree dimension (pp. 125, 143).
- Examples: reflection into private members/methods; using an internal DB instance or message bus not intended for integration. *Intent* is decisive — an ORM using reflection on your own mapped objects is **not** intrusive because access is acknowledged (pp. 123–124). Structured-design analog: **content coupling** (pp. 123, 143). Numeric strength = **10** (p. 191).

---

## 2. Decision tree (mechanical, over observable code evidence)

Evaluate in order; first matching branch wins. Every leaf is a level + degree.

```
Q1. Does the consumer reference elements NOT intended for integration?
    (private members/methods via reflection; an upstream internal DB
     instance/table; a message bus that is the producer's private
     implementation detail; any undocumented internal.)          [pp. 122–124]
    └─ YES → INTRUSIVE COUPLING (no degree).                     [pp. 122–124; DB case Fig.7.4 p.123]
    └─ NO  → Q2

Q2. Would a change in shared BUSINESS LOGIC (rules/invariants/algorithms)
    force coordinated change in both modules — regardless of whether they
    physically reference each other? (Heuristic: hypothesize a business-
    requirement change that hits multiple modules.)              [pp. 126, 128]
    └─ YES → FUNCTIONAL COUPLING. Pick degree:
             • Same functionality duplicated, must change together
               → SYMMETRIC (strength 9).                          [pp. 126–127]
             • Operations must commit/rollback as one transaction,
               or share mutable data needing concurrency control
               → TRANSACTIONAL = connascence of value/identity (8).[pp. 125–126]
             • Actions must run in a specific order/timing
               → SEQUENTIAL/TEMPORAL = connascence of execution/timing (8).[p. 125]
    └─ NO  → Q3

Q3. Does the consumer reference the upstream module's INTERNAL DOMAIN
    MODEL — a type that reflects how the upstream models the business
    (e.g. reading its operational DB/table, an exposed internal entity)? [pp. 128, 133]
    └─ YES → MODEL COUPLING.
             Degree = static connascence of the referenced structure:
             name < type < meaning < position < algorithm.        [pp. 131–132]
    └─ NO  → Q4

Q4. Does the consumer reference a DEDICATED INTEGRATION MODEL —
    a contract/DTO/versioned message schema/published language/standard
    protocol that abstracts away the implementation model?        [p. 134]
    └─ YES → apply DEPTH TIE-BREAK (Q4a).
    └─ NO (plain public function call passing primitive data)
             → CONTRACT COUPLING (data-coupling analog),
               degree = static connascence (typically name/type).  [pp. 134, 143]

Q4a. Does the "contract" encapsulate knowledge, i.e. differ from the
     implementation model? (If the DTO mirrors the internal object 1:1 —
     same fields, same format — it encapsulates nothing.)          [pp. 139–140]
     └─ ENCAPSULATES KNOWLEDGE → CONTRACT COUPLING, degree = static
        connascence (name < type < meaning < position < algorithm).[p. 139]
     └─ MIRRORS 1:1 (shallow module) → demote to MODEL COUPLING
        at connascence of name/type.                               [pp. 139–140]
```

---

## 3. Evidence catalog (observable fact → level (degree) → page)

| Observable code fact | Level (degree) | Page(s) |
|---|---|---|
| Consumer accesses upstream **private members/methods via reflection** with intent to integrate | Intrusive (no degree) | 123 |
| Consumer reads/writes an **upstream internal DB instance/table not meant for integration** | Intrusive (no degree) | 123, Fig. 7.4 |
| Consumer consumes a **message bus that is the producer's private implementation detail** | Intrusive (no degree) | 146 |
| ORM reflecting over **your own** mapped objects (access acknowledged) | *Not* intrusive → drops to model/contract | 123–124 |
| Two modules **read/write the same table and must enforce the same business rules** | Functional (connascence of identity) | 128, Fig. 7.6 |
| DB write + event publish **must succeed/fail together** (one transaction) | Functional (connascence of value) | 144–145 |
| Consumer must run **after a delay / in a set order** relative to producer | Functional (sequential/temporal = connascence of timing) | 145–146 |
| **Same business algorithm duplicated** across modules, must change simultaneously | Functional (symmetric, strength 9) | 126–127, 197 |
| Concurrency control present over a **shared mutable data set** | Functional (transactional) | 125–126 |
| Consumer reads another service's **operational DB (read-only) reflecting its internal model** | Model (static connascence) | 133, Fig. 7.9 |
| Upstream **exposes its internal domain model as its public interface**; downstream reuses part | Model (static connascence) | 129, Fig. 7.7 |
| Producer **pushes messages in its own business-domain model format**; consumer must interpret | Model (static connascence) | 146 |
| Records exchanged **carry more fields than the consumer needs** | Model (stamp-coupling analog) | 133 fn. 3, 143 |
| Consumer references a **dedicated integration-specific model / contract** | Contract (static connascence) | 134 |
| Integration via a **versioned schema / message contract** decoupled from impl. model | Contract (static connascence) | 135–136 |
| Dedicated **integration table** with schema decoupled from producer's impl. model | Contract (static connascence) | 141, Fig. 7.13 |
| **Standard protocol** used as contract (SMTP/IMAP/POP3; Facade/Adapter/Bridge boundary) | Contract (static connascence) | 137, 138 |
| **DTO that mirrors the implementation object 1:1** (no knowledge encapsulated) | Model (shallow module) — *not* contract | 139–140 |
| Public method forwards to private methods, acting as an integration boundary | Contract | 138 |
| Plain public function call passing **primitive values only** | Contract (data-coupling analog) | 134, 143 |

---

## 4. Edge cases and tie-breaks

**Shared database — the running example resolves per level (the DB is not itself a level):** (p. 121, "purposefully misleading — the diagram doesn't present enough information")
- Both services **read/write the same table + same business rules** → **Functional**, connascence of identity (p. 128, Fig. 7.6).
- DB owned by A, **B granted read-only access, data reflects A's internal model**, DB serves as public interface → **Model** (p. 133, Fig. 7.9).
- **Dedicated integration table**, schema decoupled from A's implementation model → **Contract** (p. 141, Fig. 7.13).
- B accesses a **DB instance never intended for integration** → **Intrusive** (p. 123, Fig. 7.4).

**Events carrying extraneous knowledge:** the *content* decides, not the mechanism — integration-specific model in the message → contract; producer's business-domain model → model; message bus as private detail → intrusive; must-commit-together → functional (value); delayed/ordered processing → functional (timing) (pp. 146–147). Records carrying more than needed = the stamp-coupling signature of model coupling (pp. 133, 143).

**Async / transport:** sync vs async **does not change integration strength** — "the type of communication… doesn't affect the knowledge shared across the module's boundaries." Async introduces *distance/other* concerns handled in the next chapter, not strength (pp. 146–147). Do not discount a site for being asynchronous.

**Transitive knowledge:** (1) as models propagate, more components end up bound to non-optimized models — cascading reach grows with reuse (pp. 133–134). (2) Symmetric functional coupling is implicit and *action-at-a-distance*: modules need not reference or be aware of each other yet must change together (p. 127). (3) Integration strength is scale-relative — the same relationship yields different results at different abstraction levels, so fix the level of analysis before classifying (pp. 176–177).

**Contract depth (contract↔model border):** a "contract" that encapsulates no knowledge (mirrors the impl. model 1:1, e.g. `MessageDTO` == `Message`) is a *shallow module* and classifies as **model coupling**, not contract; the DTO adds a moving part without hiding knowledge (pp. 139–140).

**Shared utility functions (adopted convention, 3 Oct 2026):** a cross-module call into a **domain-free** helper (date, string, crypto, logging, config, i18n, feature-flag, formatting, generic error type) that passes primitives or plain values classifies as **contract** at connascence of name/type. The functional level requires shared *business* logic, that is, a rule, invariant, or algorithm whose change in business requirements cascades to both modules (pp. 125–126, 128); a generic helper carries no such rule, so it is the data-coupling analog (pp. 134, 143). Rationale and effect: the lab's first pass logged the stricter reading (utility → functional) but applied it to only 18 of the 26 affected repositories, with kibana and spree following the book instead (see `ISI-RULEBOOK-PASS.md` §3b). The book reading is the cited definition, moves the frozen values least (largest shift 0.37 vs 0.60), and is now applied uniformly to all 31 samples. A helper that *does* encode a business rule (tax rounding, state-machine step, pricing) is functional under Q2 as before.

**Model vs functional border:** sharing a **data** model = model coupling; sharing **behavior** = functional coupling. This is the explicit dividing line (p. 133).

**Semantic-coupling caution:** the book deliberately refuses to merge model + contract under the umbrella term "semantic coupling" because their shared-knowledge levels differ too much — keep them distinct (p. 142).

---

## 5. Connascence and structured-design crosswalk

| Integration strength level | Structured-design coupling analog | Degree model (connascence) | Numeric strength | Page(s) |
|---|---|---|---|---|
| Intrusive | **Content** coupling | *None* (all-or-nothing) | 10 | 123, 143, 191 |
| Functional | **Common + External + Control** coupling | **Dynamic** connascence: execution → timing → value → identity, **+ symmetric** (DRY violation) | 8 (symmetric 9) | 125–127, 143, 191 |
| Model | **Stamp** coupling | **Static** connascence: name → type → meaning → position → algorithm | 3 | 133, 143, 191 |
| Contract | **Data** coupling | **Static** connascence (same scale; strongest contract < weakest model) | 1 | 134, 139, 143, 191 |

Static connascence ordering (weak→strong): name (98–100) < type (100) < meaning (100–101) < position (102–104) < algorithm (102). Dynamic connascence ordering: execution (105) < timing (105–107) < value (107–108) < identity (109). Degree = *complexity of the interface*; level = *type of the interface* (p. 143).

---

## 6. What the book does NOT decide (human-adjudication residue)

These are genuinely judgment-dependent; no mechanical rule exists:

1. **The numeric scale is explicitly arbitrary/subjective.** "the dimensions of coupling are subjective by definition"; the author uses "gut feelings" and hopes a future tool will automate it (pp. 189–190). Exact strength values (1/3/8/9/10) are conventions, not measurements.
2. **The contract↔model depth border.** Whether a DTO "encapsulates enough knowledge" to count as a real contract is a judgment of module depth, with no numeric threshold (pp. 139–140).
3. **Is duplicated logic *symmetric* functional coupling?** Only when the shared behavior *must* change simultaneously — "not all cases of duplicated logic result in symmetric functional coupling." Requires domain judgment about whether the requirement is genuinely shared (p. 126).
4. **The functional-coupling heuristic is a thought experiment,** not code-observable: "hypothesize a change in business requirements that would impact multiple modules" (p. 128).
5. **Intent decides intrusive vs. sanctioned.** Reflection is intrusive or not "not per se… but the underlying intent"; likewise a shared DB is intrusive/model/contract depending on whether it was *intended for integration* — intent is often not visible in code (pp. 123–124, 133).
6. **Contract vs. model turns on whether a type is "used to implement functionality."** That intent (implementation model vs. integration model) is not always deducible from structure alone (p. 134).
7. **Level of abstraction is analyst-chosen** and changes the verdict (pp. 176–177).
8. **A model's "usefulness"/fit is subjective** — "All models are wrong, but some are useful"; whether reuse is harmful is context-dependent (p. 130).

---

## 7. Deltas vs. the lab's current ISI operationalization

Current lab metric: classify sampled cross-module sites into the 4 levels; ISI = **contract share**; target ≥ 0.8.

**Safe to keep:**
- The **4-level taxonomy** and treating **contract as the target / intrusive as worst** are exactly the book's ordering (pp. 121, 143, 191).
- The **shared-DB disambiguation rules** (Section 4) give deterministic anchors the classifier can encode verbatim.
- Classifying by *knowledge shared* and **ignoring transport** is book-faithful (pp. 146–147).

**Refinements the book's degrees/definitions suggest:**
1. **Contract share is binary; the book is ordinal.** A model-coupling site at connascence-of-**name** is far closer to contract than one at connascence-of-**algorithm**, yet contract-share scores both as 0. Consider weighting sites by the numeric strength scale (contract 1, model 3, functional 8, symmetric 9, intrusive 10) instead of a 0/1 contract flag (p. 191). Defensible and citable.
2. **Contract-depth demotion.** A DTO that mirrors the implementation model 1:1 must be scored as **model**, not contract (pp. 139–140). A naïve "has a DTO ⇒ contract" rule *inflates* contract share; add the depth check (Q4a).
3. **Remove any async discount.** If the lab currently rewards async sites, delete it — sync/async does not change strength (pp. 146–147). Async effects belong to the **Distance** dimension, not ISI.
4. **Functional sites are bidirectional.** Functional coupling has no upstream/downstream — both modules are upstream (p. 126). Directional sampling should count both endpoints, or ISI will under-count functional coupling.
5. **A hard ≥0.8 contract target may over-penalize.** The book warns contract coupling is "just another tool… not an absolute end goal" and is sometimes neither possible nor beneficial (p. 142). Low-distance or low-volatility model/functional sites can still be *balanced*. Consider reporting the Ch. 10 balance score `BALANCE = max(|STRENGTH − DISTANCE|, 10 − VOLATILITY) + 1` alongside raw contract share so a legitimately-model-coupled-but-balanced site isn't flagged (pp. 191–193).

---

## 8. Bonus findings for the paper

- **Ch. 10 numeric balanced-coupling model (citable, and beyond ISI):**
  - `MODULARITY = |STRENGTH − DISTANCE| + 1`
  - `BALANCE = max(|STRENGTH − DISTANCE|, 10 − VOLATILITY) + 1`
  - Binary form: `BALANCE = MODULARITY OR NOT VOLATILITY = (STRENGTH XOR DISTANCE) OR NOT VOLATILITY` (pp. 191–193, 198).
  - Scale: strength {contract 1, model 3, functional 8, symmetric 9, intrusive 10}; distance {same object 1 … different vendors 10}; volatility {legacy 1, supporting/generic 3, core 10} (pp. 191).
  - Four worked examples yield balance scores 8, 10, 7, 1, 10 — including the instructive case where **low volatility (legacy, 1) rebalances intrusive coupling (10) across distance 9 → balance 10** (pp. 194–198). Useful as ground-truth validation vectors for the classifier.
- **Integration strength as a *unification*** of structured design's module coupling (interface **type**) and connascence (interface **degree**) into one model — the paper's core novel-model citation (pp. 118–121, 143).
- **Figure 7.14** — "shared reasons for change as a function of interface type and degree" — the theoretical claim linking strength to change-propagation *probability*; a testable hypothesis (p. 143).
- **Async-independence claim** (strength is invariant to sync/async transport) is a crisp, falsifiable proposition worth empirically testing (pp. 146–147).
- **Author's own stated gap:** coupling dimensions are "subjective," evaluated by "gut feelings," and he explicitly hopes for a tool that "will analyze a codebase and automatically evaluate numeric values" (pp. 189–190) — directly motivates the lab's deterministic classifier as filling a gap the author names.