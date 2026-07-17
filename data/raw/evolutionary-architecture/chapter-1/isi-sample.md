# ISI sample — evolutionary-architecture/evolutionary-architecture-by-example#chapter-1

- Clone URL: https://github.com/evolutionary-architecture/evolutionary-architecture-by-example.git
- Pinned SHA: 04c3f717d96f505d8355fac517c780904982d5bd
- Clone date: 2026-07-17
- Sampler: scripts/evolutionary_architecture_isi.py, seed 42, two-stage
  (pair weight ∝ site count, then uniform site). Pool = 17 type-resolved
  cross-module non-test sites → census (all 17). using-directive sites excluded.

Classification rule (applied identically in all four chapters): implementing or
consuming another module's integration-event type, or depending on the shared
kernel's purpose-built published abstractions (IEventBus, IIntegrationEvent,
IIntegrationEventHandler, IBusinessRule, BusinessRuleValidator, published exception
and error types) = **contract**. Inheriting a shared-kernel base class into the
module's own domain model (Entity-style implementation inheritance) = **model**.
No functional or intrusive sites were observed in any chapter.

| # | Pair | Type at site | File:line | Level |
|---|---|---|---|---|
| 1 | Contracts→Common | IEventBus | Src/Fitnet/Contracts/SignContract/SignContractEndpoint.cs:13 | contract |
| 2 | Contracts→Common | IBusinessRule | .../SignContract/BusinessRules/ContractCanOnlyBeSignedWithin30DaysFromPreparation.cs:5 | contract |
| 3 | Passes→Common | IIntegrationEventHandler | Src/Fitnet/Passes/RegisterPass/RegisterEndpoint.cs:12 | contract |
| 4 | Contracts→Common | IBusinessRule | .../PrepareContract/BusinessRules/CustomerMustBeSmallerThanMaximumHeightLimitRule.cs:5 | contract |
| 5 | Passes→Common | IIntegrationEvent | Src/Fitnet/Passes/RegisterPass/Events/PassRegisteredEvent.cs:5 | contract |
| 6 | Passes→Common | IEventBus | Src/Fitnet/Passes/RegisterPass/RegisterEndpoint.cs:12 | contract |
| 7 | Passes→Contracts | ContractSignedEvent | Src/Fitnet/Passes/RegisterPass/RegisterEndpoint.cs:12 | contract |
| 8 | Contracts→Common | IBusinessRule | .../PrepareContract/BusinessRules/PreviousContractHasToBeSignedRule.cs:5 | contract |
| 9 | Passes→Common | IIntegrationEvent | Src/Fitnet/Passes/MarkPassAsExpired/Events/PassExpiredEvent.cs:5 | contract |
| 10 | Offers→Common | IIntegrationEventHandler | Src/Fitnet/Offers/Prepare/PassExpiredEventHandler.cs:12 | contract |
| 11 | Offers→Common | IEventBus | Src/Fitnet/Offers/Prepare/PassExpiredEventHandler.cs:10 | contract |
| 12 | Offers→Common | IIntegrationEvent | Src/Fitnet/Offers/Prepare/OfferPrepareEvent.cs:5 | contract |
| 13 | Contracts→Common | BusinessRuleValidator | Src/Fitnet/Contracts/Data/Contract.cs:36 | contract |
| 14 | Offers→Passes | PassExpiredEvent | Src/Fitnet/Offers/Prepare/PassExpiredEventHandler.cs:12 | contract |
| 15 | Passes→Common | IEventBus | Src/Fitnet/Passes/MarkPassAsExpired/MarkPassAsExpiredEndpoint.cs:15 | contract |
| 16 | Contracts→Common | IBusinessRule | .../PrepareContract/BusinessRules/ContractCanBePreparedOnlyForAdultRule.cs:5 | contract |
| 17 | Contracts→Common | IIntegrationEvent | Src/Fitnet/Contracts/SignContract/Events/ContractSignedEvent.cs:11 | contract |

(All file paths above are under `Chapter-1-initial-architecture/`; full snippets
reproducible via the sampler command in commands.sh.)

**ISI = 17/17 = 1.0** (contract-level share). Domain-to-domain integration (sites 7,
14) is exclusively event-handler consumption of the other module's integration event.
The saturation at contract level is a property of this reference implementation
(events-only rule enforced by architecture tests), not a sampling problem.
Researcher verification of a 10% subsample pending (verified_share 0.0).
