# ISI sample: metabase/metabase

- Repo: metabase/metabase
- Clone URL: https://github.com/metabase/metabase.git
- Pinned SHA: 3df32386973f087c532367ed11ecf37739567020
- Clone date: 2026-07-17
- Stage: held-out replication (analysis/EXTENSION-PLAN.md E1), full evaluation, giant-repo sampling active (215 modules, protocol step 10)
- Draw: two-stage fixed design, seed 20261118 (`scripts/metabase_metrics.py sample`). Frame = the 1057 module pairs incident to the 20 sampled modules (10 most central + 10 stratified random; `data/raw/metabase/sampled.json`), 26383 usage sites in total. Stage 1 draws a pair with probability proportional to its usage-site weight; stage 2 draws one uniform-random non-test site in the pair. A site is an alias-qualified token (`alias/name` or `::alias/key`) in the body of a file whose ns form requires the foreign namespace; a require with no such token contributes its require line.
- Classifier: evaluator agent, decision tree of `analysis/ISI_Classification_Rulebook.md` Section 2 with the Section 4 shared-utility convention. LLM first pass, no researcher verification: `verified_share` 0.0, provisional by construction.
- Raw draw with snippets: `data/raw/metabase/isi_drawn.json`.

## Result

ISI = contract-level / total = **17 / 20 = 0.85**

Levels: contract 17, model 3, functional 0, intrusive 0. Utility-convention sites: 14 of 20 (12 target the shared `util` module, which holds 51% of the frame's site weight through its fan-in of 192).

Pre-convention reading (utility call = functional), for comparability with the corpus logs: contract 3, model 3, functional 14, ISI 0.15.

| # | src -> dst | site | level (degree) | utility | rationale |
|---|---|---|---|---|---|
| 1 | timeline -> util | `src/metabase/timeline/api/timeline.clj:108` (`metabase.util.malli.schema`) | contract (name) | yes | Q1-Q3 no; `ms/NonBlankString` is a generic Malli schema from the shared util module, no business rule: Section 4 utility convention |
| 2 | enterprise/gsheets -> util | `enterprise/backend/src/metabase_enterprise/gsheets/api.clj:117` (`metabase.util.malli.registry`) | contract (name) | yes | `mr/def` is the generic schema-registry macro of util; the registered schema is the caller's own: utility convention |
| 3 | query-processor -> lib | `src/metabase/query_processor/middleware/limit.clj:76` (`metabase.lib.schema`) | model (type) | no | Q3 yes: `::lib.schema/query` is lib's MBQL query schema, the upstream domain model itself, reused as the middleware's input and output type (api namespace, still model-level knowledge) |
| 4 | enterprise/scim -> util | `enterprise/backend/src/metabase_enterprise/scim/v2/api.clj:153` (`metabase.util.malli`) | contract (name) | yes | `mu/defn` schema-checked defn macro from util: utility convention |
| 5 | queries -> util | `src/metabase/queries/models/card/metadata.clj:178` (`metabase.util`) | contract (name) | yes | `u/ignore-exceptions` generic control-flow helper: utility convention |
| 6 | driver -> util | `src/metabase/driver/util.clj:135` (`metabase.util`) | contract (name) | yes | `u/with-timeout` generic timeout helper passed a primitive: utility convention |
| 7 | sync -> util | `src/metabase/sync/interface.clj:118` (`metabase.util.malli.registry`) | contract (name) | yes | `mr/def` generic schema-registry macro: utility convention |
| 8 | xrays -> util | `src/metabase/xrays/automagic_dashboards/comparison.clj:48` (`metabase.util.malli`) | contract (name) | yes | `mu/defn-` schema-checked defn macro: utility convention |
| 9 | enterprise/sandbox -> api | `enterprise/backend/src/metabase_enterprise/sandbox/api/gtap.clj:146` (`metabase.api.macros`) | contract (type) | no | Q4 plain public call: `api.macros/ns-handler` is the published endpoint-routing entry of module api (declared :api namespace), handed the namespace and middleware fns; no domain model or business rule crosses |
| 10 | driver/vertica -> util | `modules/drivers/vertica/src/metabase/driver/vertica.clj:110` (`metabase.util.honey-sql-2`) | contract (name) | yes | `h2x/literal` / `h2x/->integer` are domain-free HoneySQL building helpers in util: utility convention |
| 11 | metabot -> api | `src/metabase/metabot/usage.clj:78` (`metabase.api.common`) | contract (meaning) | yes | `api/check` generic assert-or-HTTP-error helper (status code + message map): generic error type under the utility convention; the trial-limit rule itself lives in the caller |
| 12 | lib -> util | `src/metabase/lib/schema/literal.cljc:54` (`metabase.util.malli.registry`) | contract (name) | yes | `mr/def` generic schema-registry macro: utility convention |
| 13 | driver -> lib | `src/metabase/driver/sql_jdbc/sync/describe_table.clj:472` (`metabase.lib.schema.common`) | contract (name) | yes | `lib.schema.common/instance-of-class` builds a generic instance-of-Java-class schema; hosted in lib but domain-free, passes a class: utility convention |
| 14 | driver/presto-jdbc -> driver | `modules/drivers/presto-jdbc/src/metabase/driver/presto_jdbc.clj:311` (`metabase.driver.sql.query-processor`) | model (position) | no | Q1 no (the driver multimethod SPI is the intended plugin extension point); Q3 yes: the method implements `sql.qp/->honeysql` by positionally destructuring the MBQL clause vector `[_ _opts pred]` and re-emitting `:sum-where`, so the upstream query model crosses the boundary. Borderline with functional (overrides part of the shared SQL compilation behavior); logged for adjudication |
| 15 | enterprise/workspaces -> driver | `enterprise/backend/src/metabase_enterprise/workspaces/config.clj:75` (`metabase.driver`) | contract (name) | no | Q4 plain public call: `driver/qualified-name-components` (driver's declared API namespace) called with the engine keyword, returns plain keywords |
| 16 | sql-tools -> util | `src/metabase/sql_tools/macaw/references.clj:62` (`metabase.util.malli.registry`) | contract (name) | yes | `mr/def` generic schema-registry macro: utility convention |
| 17 | driver-api -> util | `src/metabase/driver_api/core.clj:107` (`metabase.util.match`) | contract (name) | yes | `match/match-one` named inside an import-vars re-export list: name-level reference to util's generic pattern-match macro: utility convention |
| 18 | upload -> permissions | `src/metabase/upload/impl.clj:519` (`metabase.permissions.core`) | contract (meaning) | no | Q4 plain public call into `metabase.permissions.core` (declared API) passing ids and enum keywords (`:perms/view-data`, `:unrestricted`): primitives only, connascence of meaning on the enum values |
| 19 | settings -> util | `src/metabase/settings/models/setting.clj:984` (`metabase.util`) | contract (name) | yes | `u/prog1` generic control-flow macro: utility convention |
| 20 | query-processor -> models | `src/metabase/query_processor/streaming/common.clj:187` (`metabase.models.visualization-settings`) | model (name) | no | Q3 yes: reads the namespaced key `::mb.viz/number-style` of the visualization-settings map defined by module models: the upstream data model is consumed directly |

## Snippets

### Site 1: timeline -> util

`src/metabase/timeline/api/timeline.clj:108`, namespace `metabase.util.malli.schema` (alias `ms`), pair weight 39. Level: **contract**.

```clojure
                    [:id ms/PositiveInt]]
   _query-params
   {:keys [archived] :as timeline-updates} :- [:map
                                               [:name          {:optional true} [:maybe ms/NonBlankString]]
                                               [:default       {:optional true} [:maybe :boolean]]
                                               [:description   {:optional true} [:maybe :string]]
                                               [:icon          {:optional true} [:maybe timeline-event/Icon]]
```

### Site 2: enterprise/gsheets -> util

`enterprise/backend/src/metabase_enterprise/gsheets/api.clj:117`, namespace `metabase.util.malli.registry` (alias `mr`), pair weight 41. Level: **contract**.

```clojure
      :else
      (throw-error 502 response (tru "Google service-account is not setup in harbormaster.")))))

(mr/def :gdrive/connection
  [:map {:description "A Harbormaster Gdrive Connection"}
   [:id :string]
   [:type [:enum "gdrive" "google_spreadsheet"]]
```

### Site 3: query-processor -> lib

`src/metabase/query_processor/middleware/limit.clj:76`, namespace `metabase.lib.schema` (alias `lib.schema`), pair weight 1318. Level: **model**.

```clojure

(mu/defn add-default-limit :- ::lib.schema/query
  "Pre-processing middleware. Add default `:limit` to MBQL queries without any aggregations."
  [query :- ::lib.schema/query]
  (if-let [max-rows (determine-query-max-rows query)]
    (maybe-add-limit max-rows query)
    query))
```

### Site 4: enterprise/scim -> util

`enterprise/backend/src/metabase_enterprise/scim/v2/api.clj:153`, namespace `metabase.util.malli` (alias `mu`), pair weight 62. Level: **contract**.

```clojure
                                                 (map membership->group)
                                                 (sort-by :entity_id)))))))

(mu/defn ^:private mb-user->scim :- SCIMUser
  "Given a Metabase user, returns a SCIM user."
  [user]
  {:schemas  [user-schema-uri]
```

### Site 5: queries -> util

`src/metabase/queries/models/card/metadata.clj:178`, namespace `metabase.util` (alias `u`), pair weight 126. Level: **contract**.

```clojure
  Ignores any that might be present already."
  [query]
  (not-empty (request/with-current-user nil
               (u/ignore-exceptions
                 (qp.preprocess/query->expected-cols
                  ;; 1. This function is called when storing metadata.
                  ;; 2. The metadata for storage shouldn't have remaps.
```

### Site 6: driver -> util

`src/metabase/driver/util.clj:135`, namespace `metabase.util` (alias `u`), pair weight 750. Level: **contract**.

```clojure
  {:pre [(keyword? driver) (map? details-map)]}
  (if throw-exceptions
    (try
      (u/with-timeout (driver.settings/db-connection-timeout-ms)
        (or (driver/can-connect? driver details-map)
            (throw (Exception. "Failed to connect to Database"))))
      ;; actually if we are going to `throw-exceptions` we'll rethrow the original but attempt to humanize the message
```

### Site 7: sync -> util

`src/metabase/sync/interface.clj:118`, namespace `metabase.util.malli.registry` (alias `mr`), pair weight 422. Level: **contract**.

```clojure
  "Schema for an individual entry in `FKMetadata`."
  [:ref ::TableFKMetadataEntry])

(mr/def ::FKMetadataEntry
  [:map
   [:fk-table-name   ::lib.schema.common/non-blank-string]
   [:fk-table-schema [:maybe ::lib.schema.common/non-blank-string]]
```

### Site 8: xrays -> util

`src/metabase/xrays/automagic_dashboards/comparison.clj:48`, namespace `metabase.util.malli` (alias `mu`), pair weight 306. Level: **contract**.

```clojure
             :collection_id nil
             :id            (gensym))))

(mu/defn- display-type :- [:maybe :keyword]
  [card :- :map]
  (keyword (:display card)))

```

### Site 9: enterprise/sandbox -> api

`enterprise/backend/src/metabase_enterprise/sandbox/api/gtap.clj:146`, namespace `metabase.api.macros` (alias `api.macros`), pair weight 33. Level: **contract**.

```clojure
;; suppose this doesn't matter (much) body since this is an enterprise endpoint and won't go in the dox anyway.
(def ^{:arglists '([request respond raise])} routes
  "`/api/mt/gtap` routes."
  (api.macros/ns-handler *ns* api/+check-superuser +check-sandboxes-enabled))

```

### Site 10: driver/vertica -> util

`modules/drivers/vertica/src/metabase/driver/vertica.clj:110`, namespace `metabase.util.honey-sql-2` (alias `h2x`), pair weight 45. Level: **contract**.

```clojure
  (-> [:date_trunc (h2x/literal unit) (cast-timestamp expr)]
      (h2x/with-database-type-info (h2x/database-type expr))))

(defn- extract  [unit expr] [::h2x/extract unit               (cast-timestamp expr)])
(defn- datediff [unit a b]  [:datediff     (h2x/literal unit) (cast-timestamp a) (cast-timestamp b)])

(def ^:private extract-integer (comp h2x/->integer extract))
```

### Site 11: metabot -> api

`src/metabase/metabot/usage.clj:78`, namespace `metabase.api.common` (alias `api`), pair weight 121. Level: **contract**.

```clojure
(defn check-metabase-managed-free-limit!
  "Return the free-trial lock message when the managed Metabase provider is locked."
  []
  (api/check (not (managed-free-limit-reached?))
             [402 {:message    (tru "You''ve used all of your included AI service tokens. To keep using AI features, end your trial early and start your subscription, or add your own AI provider API key.")
                   :error-code "metabase_ai_managed_locked"}]))

```

### Site 12: lib -> util

`src/metabase/lib/schema/literal.cljc:54`, namespace `metabase.util.malli.registry` (alias `mr`), pair weight 2090. Level: **contract**.

```clojure
   {:error/message "date string literal"}
   u.time.impl-common/local-date-regex])

(mr/def ::string.zone-offset
  [:re
   {:error/message "timezone offset string literal"}
   u.time.impl-common/zone-offset-part-regex])
```

### Site 13: driver -> lib

`src/metabase/driver/sql_jdbc/sync/describe_table.clj:472`, namespace `metabase.lib.schema.common` (alias `lib.schema.common`), pair weight 101. Level: **contract**.

```clojure
   options  :- ::driver/describe-fks.options
   f        :- [:=>
                [:cat
                 (lib.schema.common/instance-of-class Connection)
                 [:map
                  {:description "Table"}
                  [:schema {:optional true} [:maybe :string]]
```

### Site 14: driver/presto-jdbc -> driver

`modules/drivers/presto-jdbc/src/metabase/driver/presto_jdbc.clj:311`, namespace `metabase.driver.sql.query-processor` (alias `sql.qp`), pair weight 130. Level: **model**.

```clojure
  [driver [_ _opts field]]
  [:log10 (sql.qp/->honeysql driver field)])

(defmethod sql.qp/->honeysql [:presto-jdbc :count-where]
  [driver [_ _opts pred]]
  ;; Presto will use the precision given here in the final expression, which chops off digits
  ;; need to explicitly provide two digits after the decimal
```

### Site 15: enterprise/workspaces -> driver

`enterprise/backend/src/metabase_enterprise/workspaces/config.clj:75`, namespace `metabase.driver` (alias `driver`), pair weight 25. Level: **contract**.

```clojure
   provisioned yet and QP/transform consumers treat it as having no output
   mapping."
  [db output-namespace]
  (let [components (set (driver/qualified-name-components (:engine db)))
        positions  (ws/engine-namespace-positions db)
        schema     (when-not (str/blank? output-namespace) output-namespace)]
    (cond-> {}
```

### Site 16: sql-tools -> util

`src/metabase/sql_tools/macaw/references.clj:62`, namespace `metabase.util.malli.registry` (alias `mr`), pair weight 36. Level: **contract**.

```clojure
   [:custom-field [:ref ::custom-field]]
   [:composite-field [:ref ::composite-field]]])

(mr/def ::field-references
  [:map
   [:used-fields [:set [:ref ::col-spec]]]
   [:returned-fields [:sequential [:ref ::col-spec]]]
```

### Site 17: driver-api -> util

`src/metabase/driver_api/core.clj:107`, namespace `metabase.util.match` (alias `match`), pair weight 4. Level: **contract**.

```clojure
 lib.types.isa/temporal?
 match/match-one
 match/match-many
 match/replace
 lib/truncate-alias
 lib/->legacy-MBQL
 lib/->metadata-provider
```

### Site 18: upload -> permissions

`src/metabase/upload/impl.clj:519`, namespace `metabase.permissions.core` (alias `perms`), pair weight 5. Level: **contract**.

```clojure
                 {:status-code 422})
        (not
         (and
          (= :unrestricted (perms/full-schema-permission-for-user api/*current-user-id*
                                                                  :perms/view-data
                                                                  (u/the-id db)
                                                                  schema-name))
```

### Site 19: settings -> util

`src/metabase/settings/models/setting.clj:984`, namespace `metabase.util` (alias `u`), pair weight 48. Level: **contract**.

```clojure
                              :raw-value (get-raw-value setting)
                              :getter (getter))
            previous-value (audit-value-fn)]
        (u/prog1 (setter new-value)
          (audit-setting-change! setting previous-value (audit-value-fn))))
      (setter new-value))))

```

### Site 20: query-processor -> models

`src/metabase/query_processor/streaming/common.clj:187`, namespace `metabase.models.visualization-settings` (alias `mb.viz`), pair weight 100. Level: **model**.

```clojure
  signal. Both the CSV (`metabase.formatter.impl`) and XLSX export paths share this predicate so they agree on what
  counts as currency; when they diverged, CSV showed the symbol while XLSX dropped it (GDGT-2398)."
  [settings]
  (let [number-style (::mb.viz/number-style settings)]
    (boolean
     (or (= number-style "currency")
         ;; No explicit number-style, but the user picked a currency or a currency label style -- treat as currency.
```

