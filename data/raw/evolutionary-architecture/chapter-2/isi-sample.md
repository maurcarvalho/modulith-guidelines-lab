# ISI sample — evolutionary-architecture/evolutionary-architecture-by-example#chapter-2

- Clone URL: https://github.com/evolutionary-architecture/evolutionary-architecture-by-example.git
- Pinned SHA: 04c3f717d96f505d8355fac517c780904982d5bd
- Clone date: 2026-07-17
- Sampler: scripts/evolutionary_architecture_isi.py, seed 42, two-stage; pool = 18
  type-resolved cross-module non-test sites → census (all 18). Classification rule:
  see chapter-1/isi-sample.md (identical across chapters).

| # | Pair | Type at site | File:line | Level |
|---|---|---|---|---|
| 1 | Contracts→Common | IIntegrationEvent | Src/Contracts/Fitnet.Contracts.IntegrationEvents/ContractSignedEvent.cs:11 | contract |
| 2 | Contracts→Common | IBusinessRule | Src/Contracts/Fitnet.Contracts.Core/SignContract/BusinessRules/ContractCanOnlyBeSignedWithin30DaysFromPreparation.cs:5 | contract |
| 3 | Passes→Common | IIntegrationEvent | Src/Passes/Fitnet.Passes.IntegrationEvents/PassExpiredEvent.cs:6 | contract |
| 4 | Contracts→Common | ResourceNotFoundException | Src/Contracts/Fitnet.Contracts.Application/Sign/SignContractCommandHandler.cs:17 | contract |
| 5 | Passes→Common | IEventBus | Src/Passes/Fitnet.Passes.Api/MarkPassAsExpired/MarkPassAsExpiredEndpoint.cs:18 | contract |
| 6 | Passes→Common | IIntegrationEventHandler | Src/Passes/Fitnet.Passes.Api/RegisterPass/ContractSignedEventHandler.cs:12 | contract |
| 7 | Passes→Contracts | ContractSignedEvent | Src/Passes/Fitnet.Passes.Api/RegisterPass/ContractSignedEventHandler.cs:12 | contract |
| 8 | Contracts→Common | IEventBus | Src/Contracts/Fitnet.Contracts.Application/Sign/SignContractCommandHandler.cs:12 | contract |
| 9 | Contracts→Common | IBusinessRule | Src/Contracts/Fitnet.Contracts.Core/PrepareContract/BusinessRules/CustomerMustBeSmallerThanMaximumHeightLimitRule.cs:5 | contract |
| 10 | Offers→Common | IIntegrationEventHandler | Src/Offers/Fitnet.Offers.Api/Prepare/PassExpiredEventHandler.cs:12 | contract |
| 11 | Offers→Common | IEventBus | Src/Offers/Fitnet.Offers.Api/Prepare/PassExpiredEventHandler.cs:10 | contract |
| 12 | Contracts→Common | IBusinessRule | Src/Contracts/Fitnet.Contracts.Core/PrepareContract/BusinessRules/ContractCanBePreparedOnlyForAdultRule.cs:5 | contract |
| 13 | Passes→Common | IEventBus | Src/Passes/Fitnet.Passes.Api/RegisterPass/ContractSignedEventHandler.cs:12 | contract |
| 14 | Offers→Passes | PassExpiredEvent | Src/Offers/Fitnet.Offers.Api/Prepare/PassExpiredEventHandler.cs:12 | contract |
| 15 | Passes→Common | IIntegrationEvent | Src/Passes/Fitnet.Passes.Api/RegisterPass/PassRegisteredEvent.cs:5 | contract |
| 16 | Contracts→Common | IBusinessRule | Src/Contracts/Fitnet.Contracts.Core/PrepareContract/BusinessRules/PreviousContractHasToBeSignedRule.cs:5 | contract |
| 17 | Offers→Common | IIntegrationEvent | Src/Offers/Fitnet.Offers.Api/Prepare/OfferPrepareEvent.cs:6 | contract |
| 18 | Contracts→Common | BusinessRuleValidator | Src/Contracts/Fitnet.Contracts.Core/Contract.cs:36 | contract |

(All paths under `Chapter-2-modules-separation/`.)

**ISI = 18/18 = 1.0.** Domain-to-domain sites (7, 14) are event consumption. Note:
site 7's ContractSignedEvent physically lives in Fitnet.Contracts.IntegrationEvents,
but Passes.Api reaches it through a ProjectReference to Fitnet.Contracts.Application
(the boundary-weakening datum logged in the module map); the coupling LEVEL is still
contract (an integration event), the reference PATH is deeper than needed.
Researcher verification of a 10% subsample pending (verified_share 0.0).
