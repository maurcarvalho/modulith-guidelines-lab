# ISI sample — evolutionary-architecture/evolutionary-architecture-by-example#chapter-3

- Clone URL: https://github.com/evolutionary-architecture/evolutionary-architecture-by-example.git
- Pinned SHA: 04c3f717d96f505d8355fac517c780904982d5bd
- Clone date: 2026-07-17
- Scope: OUT-OF-MONOLITH-SCOPE stage (distributed); measured for the monotonicity series.
- Sampler: scripts/evolutionary_architecture_isi.py, seed 42, two-stage; pool = 11
  type-resolved cross-module non-test sites → census (all 11). Classification rule:
  see chapter-1/isi-sample.md.

| # | Pair | Type at site | File:line | Level |
|---|---|---|---|---|
| 1 | Contracts→Common | BusinessRuleValidator | Fitnet.Contracts/Src/Fitnet.Contracts.Core/Contract.cs:36 | contract |
| 2 | Contracts→Common | IBusinessRule | Fitnet.Contracts/Src/Fitnet.Contracts.Core/PrepareContract/BusinessRules/ContractCanBePreparedOnlyForAdultRule.cs:5 | contract |
| 3 | Passes→Contracts | ContractSignedEvent | Fitnet/Src/Passes/Fitnet.Passes.Api/RegisterPass/ContractSignedEventConsumer.cs:10 | contract |
| 4 | Contracts→Common | IBusinessRule | Fitnet.Contracts/Src/Fitnet.Contracts.Core/SignContract/BusinessRules/ContractCanOnlyBeSignedWithin30DaysFromPreparation.cs:5 | contract |
| 5 | Contracts→Common | IBusinessRule | Fitnet.Contracts/Src/Fitnet.Contracts.Core/PrepareContract/BusinessRules/PreviousContractHasToBeSignedRule.cs:5 | contract |
| 6 | Passes→Common | IIntegrationEvent | Fitnet/Src/Passes/Fitnet.Passes.IntegrationEvents/PassExpiredEvent.cs:6 | contract |
| 7 | Offers→Passes | PassExpiredEvent | Fitnet/Src/Offers/Fitnet.Offers.Api/Prepare/PassExpiredEventConsumer.cs:11 | contract |
| 8 | Contracts→Common | ResourceNotFoundException | Fitnet.Contracts/Src/Fitnet.Contracts.Application/Sign/SignContractCommandHandler.cs:16 | contract |
| 9 | Passes→Common | IIntegrationEvent | Fitnet/Src/Passes/Fitnet.Passes.Api/RegisterPass/PassRegisteredEvent.cs:5 | contract |
| 10 | Contracts→Common | IBusinessRule | Fitnet.Contracts/Src/Fitnet.Contracts.Core/PrepareContract/BusinessRules/CustomerMustBeSmallerThanMaximumHeightLimitRule.cs:5 | contract |
| 11 | Offers→Common | IIntegrationEvent | Fitnet/Src/Offers/Fitnet.Offers.Api/Prepare/OfferPrepareEvent.cs:5 | contract |

(All paths under `Chapter-3-microservice-extraction/`.)

**ISI = 11/11 = 1.0.** The Passes→Contracts integration (site 3) is now a MassTransit
`IConsumer<ContractSignedEvent>` of the versioned IntegrationEvents NuGet package:
the cleanest contract coupling in the series. Pool shrinkage vs chapter 2 (18→11)
comes from consolidated event plumbing: MassTransit's IConsumer/IPublishEndpoint
replaces the shared-kernel IEventBus/IIntegrationEventHandler shims that produced
per-handler Common sites in chapter 2.
Researcher verification of a 10% subsample pending (verified_share 0.0).
