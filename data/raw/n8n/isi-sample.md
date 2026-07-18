# ISI sample — n8n-io/n8n

- Clone URL: https://github.com/n8n-io/n8n.git
- Pinned SHA: 26caaa876f2b787cd665631ce9cf656fd4abca01
- Clone date: 2026-07-17
- Design: two-stage (protocol step 9): module pair drawn with probability
  proportional to its cross-package reference-site count, then one
  uniform-random non-test site within the pair; duplicates redrawn.
- Seed: 20260718 (python random.Random; sampler inline in commands.sh §12)
- Frame: data/raw/n8n/graph_sites.json (14065 non-test cross-package sites)
- Classification: Khononov four levels (contract / model / functional /
  intrusive), LLM first pass; researcher verification pending (verified_share
  0.0 in metrics.json).
- Convention used: type/interface/constant imports from a package that
  publishes them as its integration surface = contract; imports that invoke
  behavior (service classes, functions) = functional; imports of another
  module's domain/persistence model not designed as a contract = model;
  reaches into non-exported internals = intrusive.

ISI = contract / total = 13/20 = **0.65**
Levels: contract 13, functional 5, model 2, intrusive 0.

| # | Edge | Site | Import | Level |
|---|------|------|--------|-------|
| 1 | n8n-nodes-base → n8n-workflow | packages/nodes-base/credentials/Mqtt.credentials.ts:1 | `import type { ICredentialType, IDisplayOptions, INodeProperties } from 'n8n-workflow'` | contract (node-SDK interface types, published for exactly this consumer) |
| 2 | n8n-nodes-base → n8n-workflow | packages/nodes-base/nodes/Databricks/actions/databricksSql/executeQuery.operation.ts:1-2 | `import { NodeOperationError, sleep } from 'n8n-workflow'` + type imports | functional (invokes shared behavior: `sleep` utility; error class construction) |
| 3 | n8n → n8n-core | packages/cli/src/scaling/worker-server.ts:7 | `import { InstanceSettings } from 'n8n-core'` | functional (service class consumed via DI) |
| 4 | @n8n/instance-ai → n8n-workflow | packages/@n8n/instance-ai/src/tools/workflows/setup-workflow.service.ts:11-12 | `import { getParentNodes, mapConnectionsByDestination } from 'n8n-workflow'` + types | functional (invokes graph algorithms exported by the SDK) |
| 5 | @n8n/instance-ai → @n8n/agents | packages/@n8n/instance-ai/src/agent/sub-agent-factory.ts:1 | `import { Agent, type CheckpointStore, ... } from '@n8n/agents'` | functional (instantiates the agent framework) |
| 6 | n8n-nodes-base → n8n-workflow | packages/nodes-base/nodes/Mautic/ContactDescription.ts:1 | `import type { INodeProperties } from 'n8n-workflow'` | contract |
| 7 | @n8n/db → n8n-core | packages/@n8n/db/src/repositories/execution.repository.ts:27 | `import { BinaryDataService, ErrorReporter } from 'n8n-core'` | functional (service invocation; also the noteworthy upward edge from the data layer into core services) |
| 8 | n8n-editor-ui → n8n-workflow | packages/frontend/editor-ui/src/features/agents/components/AgentToolItem.vue:15 | `import type { INode, INodeTypeDescription } from 'n8n-workflow'` | contract (type-only) |
| 9 | @n8n/n8n-nodes-langchain → n8n-workflow | packages/@n8n/nodes-langchain/nodes/vendors/GoogleGemini/GoogleGemini.node.ts:1 | `import type { IExecuteFunctions, INodeType } from 'n8n-workflow'` | contract (type-only) |
| 10 | @n8n/node-cli → n8n-workflow | packages/@n8n/node-cli/src/template/templates/shared/credentials/oauth2AuthorizationCode.credentials.ts:1 | `import type { ICredentialType, INodeProperties } from 'n8n-workflow'` | contract (type-only; scaffolding template payload, also one of the 6 sites turbo flags as undeclared) |
| 11 | n8n-nodes-base → n8n-workflow | packages/nodes-base/nodes/ICalendar/ICalendar.node.ts:7-8 | `import { NodeConnectionTypes } from 'n8n-workflow'` + types | contract (published constant map + types, no behavior) |
| 12 | n8n-editor-ui → n8n-workflow | packages/frontend/editor-ui/src/features/agents/components/VersionHistory/AgentVersionList.vue:6 | `import type { IUser } from 'n8n-workflow'` | contract (type-only, published interface) |
| 13 | n8n-nodes-base → n8n-workflow | packages/nodes-base/nodes/MondayCom/GenericFunctions.ts:10-11 | `import { NodeApiError } from 'n8n-workflow'` + types | contract (published SDK error type instantiated; error types are the integration contract for node authors) |
| 14 | n8n → @n8n/db | packages/cli/src/modules/mcp/tools/prepare-workflow-pin-data.tool.ts:2 | `import type { User } from '@n8n/db'` | model (TypeORM persistence entity shared across module boundary) |
| 15 | @n8n/scheduler → @n8n/constants | packages/@n8n/scheduler/src/core/materializer/materialize.ts:1 | `import { Time } from '@n8n/constants'` | contract (shared constants package, data only) |
| 16 | n8n-nodes-base → n8n-workflow | packages/nodes-base/nodes/KoBoToolbox/KoBoToolbox.node.ts:8-9 | `import { NodeConnectionTypes } from 'n8n-workflow'` + types | contract |
| 17 | n8n → @n8n/config | packages/cli/src/commands/audit.ts:1 | `import { SecurityConfig } from '@n8n/config'` | contract (config schema class from the dedicated config package; data-shape, resolved via DI) |
| 18 | n8n → @n8n/db | packages/cli/src/modules/n8n-packages/entities/workflow/workflow-requirements.extractor.ts:1 | `import type { WorkflowEntity } from '@n8n/db'` | model (persistence entity) |
| 19 | n8n → @n8n/task-runner | packages/cli/src/task-runners/task-broker/task-broker.service.ts:5-10 | `import type { BrokerMessage, RequesterMessage, RunnerMessage, TaskResultData } from '@n8n/task-runner'` | contract (type-only message-protocol types of the broker/runner wire protocol) |
| 20 | n8n-nodes-base → n8n-workflow | packages/nodes-base/nodes/Telegram/hitl/setup.ts:4-5 | `import { NodeOperationError } from 'n8n-workflow'` + `import type { IExecuteFunctions }` | contract (published SDK error type + type-only context interface; no shared behavior invoked) |

## Reading

The sample concentrates on the n8n-workflow spine (10/20 sites), matching its
fan-in of 21: n8n-workflow is the deliberate SDK contract of the platform, and
integration through its interface types is the repo's dominant coupling idiom.
The functional sites are backbone service wiring (n8n-core services, agent
framework). The two model-level sites are TypeORM entities leaking from
@n8n/db into cli feature modules: the persistence model is the shared model.
No intrusive site was drawn; the 4 relative reach-in sites (evaluations
harness) are the only intrusive-class imports in the full frame and had
sampling weight 4/14065.

Borderline judgments (documented for the verification pass): #2 vs #13/#20:
sites importing an SDK error class PLUS a behavior utility (`sleep`) were
classified functional; sites importing the error class alone were classified
contract. #17 (config schema class) could be argued functional under a strict
"class = behavior" rule; classified contract because @n8n/config publishes
data-shape schemas as its integration surface.
