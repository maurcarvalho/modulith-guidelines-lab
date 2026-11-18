# ISI sample: grafana/grafana

- Repo: grafana/grafana
- Clone URL: https://github.com/grafana/grafana.git
- Pinned SHA: 5342253d0a4b144ab825c8ce055c7cff22fb105e
- Clone date: 2026-07-17
- Stage: held-out replication (analysis/EXTENSION-PLAN.md E1), giant-repo sampling active (214 modules)
- Draw: two-stage fixed design, seed 20261118 (scripts/grafana_graph.py). Frame = module pairs incident to the 20 sampled modules (780 pairs, 12226 non-test sites); pair drawn with probability proportional to its site count (with replacement), then one uniform-random site within the pair, duplicate sites redrawn.
- Classifier: evaluator agent, LLM first pass with the decision tree of analysis/ISI_Classification_Rulebook.md including the Section 4 utility convention. No researcher verification: verified_share 0.0, provisional by construction.
- Note: all 20 drawn sites are TypeScript; the frame is site-weighted and the central sample is dominated by frontend packages.

## Result

ISI = contract-level / total = **17 / 20 = 0.85**
Levels: contract 17, model 2, functional 1, intrusive 0. Utility-convention sites: 7.

| # | src -> dst | site | level | reason |
|---|---|---|---|---|
| 0 | plugin-panel-gettingstarted -> fe-grafana-runtime | public/app/plugins/panel/gettingstarted/GettingStarted.tsx:8 `import { useUserStorage } from '@grafana/runtime/internal';` | contract | storage hook called with one primitive key, reached through the package's declared ./internal entry; domain-free utility (Section 4). Borderline: the entry is named internal |
| 1 | fe-feature-dashboard-scene -> fe-grafana-ui | public/app/features/dashboard-scene/edit-pane/DashboardExportButton.tsx:3 `import { Dropdown, Sidebar } from '@grafana/ui';` | contract | published design-system components from the package root entry |
| 2 | grafana-core-residual -> fe-grafana-runtime | public/app/core/components/NestedFolderPicker/useFoldersQuery.ts:1 `import { config } from '@grafana/runtime';` | contract | config.featureToggles read: feature-flag/config utility (Section 4) |
| 3 | fe-feature-dashboard-scene -> grafana-core-residual | public/app/features/dashboard-scene/scene/layout-auto-grid/AutoGridLayoutManager.tsx:14 `import { GRID_CELL_VMARGIN } from 'app/core/constants';` | contract | plain exported numeric constant; no upstream model or behavior crosses (Q4 plain value) |
| 4 | fe-grafana-ui -> fe-grafana-i18n | packages/grafana-ui/src/components/DateTimePickers/TimeRangePicker/CalendarHeader.tsx:2 `import { t, Trans } from '@grafana/i18n';` | contract | i18n t/Trans: domain-free utility (Section 4) |
| 5 | fe-feature-dashboard -> grafana-core-residual | public/app/features/dashboard/api/DashboardAPIVersionResolver.ts:1 `import { createDebugLog } from 'app/core/utils/debugLog';` | contract | debug-log factory called with two strings: logging utility (Section 4) |
| 6 | fe-feature-dashboard-scene -> fe-feature-dashboard | public/app/features/dashboard-scene/inspect/PanelInspectDrawer.tsx:16 `import { supportsDataQuery } from 'app/features/dashboard/components/PanelEditor/utils';` | functional | deep import of another feature's helper that encodes a domain rule (plugin.meta.skipDataQuery decides whether a panel supports queries); a change of that rule cascades to both features (Q2; Section 4 last sentence) |
| 7 | fe-feature-dashboard-scene -> grafana-core-residual | public/app/features/dashboard-scene/panel-edit/PanelEditNext/QueryEditor/Header/ContentHeader.tsx:9 `import { NavToolbarSeparator } from 'app/core/components/AppChrome/NavToolbar/NavToolbarSeparator';` | contract | prop-less presentational component; no model shared |
| 8 | fe-feature-dashboard-scene -> fe-grafana-data | public/app/features/dashboard-scene/mutation-api/commands/listPanels.ts:16 `import { type DataFrame, type DataQueryError, LoadingState } from '@grafana/data';` | contract | DataFrame / DataQueryError / LoadingState from the published data package: the published interchange language for query results (Q4) |
| 9 | fe-feature-provisioning -> fe-grafana-ui | public/app/features/provisioning/Wizard/BootstrapStep.tsx:7 `import { Box, Card, Field, Input, LoadingPlaceholder, Stack, Text, useStyles2 } from '@grafana/ui';` | contract | published design-system components |
| 10 | fe-feature-dashboard -> grafana-core-residual | public/app/features/dashboard/components/PanelEditor/state/selectors.ts:6 `import { contextSrv } from 'app/core/services/context_srv';` | contract | contextSrv.hasPermission(<string>): public service call passing a primitive |
| 11 | fe-feature-dashboard -> grafana-core-residual | public/app/features/dashboard/components/ShareModal/SharePublicDashboard/SharePublicDashboard.tsx:9 `import { useSelector } from 'app/types/store';` | model | typed useSelector over the global store; the consumer reads store.dashboard, the shared application state model (Q3) |
| 12 | fe-feature-alerting -> fe-grafana-ui | public/app/features/alerting/unified/components/rule-editor/notificaton-preview/NotificationRoute.tsx:6 `import { Stack, Text, useStyles2 } from '@grafana/ui';` | contract | published design-system components |
| 13 | fe-feature-dashboard -> grafana-core-residual | public/app/features/dashboard/state/DashboardMigrator.ts:44 `import kbn from 'app/core/utils/kbn';` | contract | kbn.slugifyForUrl(string): string utility (Section 4) |
| 14 | fe-feature-dashboard -> fe-grafana-data | public/app/features/dashboard/dashgrid/DashboardLibrary/DashboardCard.tsx:9 `import { type GrafanaTheme2 } from '@grafana/data';` | contract | GrafanaTheme2 theme type from the published package root |
| 15 | fe-feature-dashboard-scene -> fe-feature-provisioning | public/app/features/dashboard-scene/saving/SaveDashboardDrawer.tsx:5 `import { SaveProvisionedDashboard } from 'app/features/provisioning/components/Dashboards/SaveProvisionedDashboard';` | model | renders another feature's component by deep path and hands it the DashboardScene object, change info, and drawer model: the dashboard scene model is shared across the boundary (Q3) |
| 16 | plugin-datasource-cloudwatch -> fe-grafana-ui | public/app/plugins/datasource/cloudwatch/components/VariableQueryEditor/MultiFilterItem.tsx:6 `import { Alert, Input, useStyles2 } from '@grafana/ui';` | contract | published design-system components |
| 17 | grafana-core-residual -> fe-grafana-ui | public/app/core/components/OptionsUI/stats.tsx:2 `import { StatsPicker } from '@grafana/ui';` | contract | published design-system component |
| 18 | fe-feature-alerting -> fe-grafana-i18n | public/app/features/alerting/unified/triage/scene/filters/SeverityFilter.tsx:4 `import { Trans } from '@grafana/i18n';` | contract | i18n Trans: utility (Section 4) |
| 19 | plugin-panel-geomap -> fe-grafana-i18n | public/app/plugins/panel/geomap/editor/StyleEditor.tsx:12 `import { t } from '@grafana/i18n';` | contract | i18n t: utility (Section 4) |

## Usage context read for the two non-obvious calls

- #6: `export function supportsDataQuery(plugin) { return plugin?.meta.skipDataQuery === false; }` in public/app/features/dashboard/components/PanelEditor/utils.ts, used as `if (supportsDataQuery(plugin))`.
- #15: `<SaveProvisionedDashboard dashboard={dashboard} changeInfo={changeInfo} drawer={model} saveAsCopy={saveAsCopy} />` in public/app/features/dashboard-scene/saving/SaveDashboardDrawer.tsx.
