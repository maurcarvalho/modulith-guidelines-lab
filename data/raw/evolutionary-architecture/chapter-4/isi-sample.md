# ISI sample — evolutionary-architecture/evolutionary-architecture-by-example#chapter-4

- Clone URL: https://github.com/evolutionary-architecture/evolutionary-architecture-by-example.git
- Pinned SHA: 04c3f717d96f505d8355fac517c780904982d5bd
- Clone date: 2026-07-17
- Scope: OUT-OF-MONOLITH-SCOPE stage (distributed); measured for the monotonicity series.
- Sampler: scripts/evolutionary_architecture_isi.py, seed 42, two-stage; pool = 31
  type-resolved cross-module non-test sites, 20 sampled. Classification rule: see
  chapter-1/isi-sample.md.

| # | Pair | Type at site | File:line | Level |
|---|---|---|---|---|
| 1 | Contracts→Common | Entity | Fitnet.Contracts/Src/Fitnet.Contracts.Core/Annex.cs:6 | **model** |
| 2 | Contracts→Common | IDomainEvent | Fitnet.Contracts/Src/Fitnet.Contracts.Core/SignContract/BindingContractStartedEvent.cs:9 | contract |
| 3 | Contracts→Common | BusinessRuleError | Fitnet.Contracts/Src/Fitnet.Contracts.Core/PrepareContract/BusinessRules/CustomerMustBeSmallerThanMaximumHeightLimitRule.cs:15 | contract |
| 4 | Passes→Contracts | ContractSignedEvent | Fitnet/Src/Passes/Fitnet.Passes.Api/RegisterPass/ContractSignedEventConsumer.cs:10 | contract |
| 5 | Contracts→Common | BusinessRuleValidator | Fitnet.Contracts/Src/Fitnet.Contracts.Core/Contract.cs:49 | contract |
| 6 | Passes→Common | IIntegrationEvent | Fitnet/Src/Passes/Fitnet.Passes.IntegrationEvents/PassExpiredEvent.cs:6 | contract |
| 7 | Contracts→Common | IBusinessRule | Fitnet.Contracts/Src/Fitnet.Contracts.Core/PrepareContract/BusinessRules/PreviousContractHasToBeSignedRule.cs:5 | contract |
| 8 | Passes→Common | IIntegrationEvent | Fitnet/Src/Passes/Fitnet.Passes.Api/RegisterPass/PassRegisteredEvent.cs:5 | contract |
| 9 | Contracts→Common | IBusinessRule | Fitnet.Contracts/Src/Fitnet.Contracts.Core/PrepareContract/BusinessRules/ContractCanBePreparedOnlyForAdultRule.cs:5 | contract |
| 10 | Contracts→Common | BusinessRuleError | Fitnet.Contracts/Src/Fitnet.Contracts.Core/SignContract/BusinessRules/ContractCanOnlyBeSignedWithin30DaysFromPreparationRule.cs:24 | contract |
| 11 | Contracts→Common | Entity | Fitnet.Contracts/Src/Fitnet.Contracts.Core/Contract.cs:10 | **model** |
| 12 | Contracts→Common | IDomainEvent | Fitnet.Contracts/Src/Fitnet.Contracts.Core/AttachAnnexToBindingContract/AnnexAttachedToBindingContractEvent.cs:10 | contract |
| 13 | Contracts→Common | BusinessRuleError | Fitnet.Contracts/Src/Fitnet.Contracts.Core/SignContract/BusinessRules/ContractMustNotBeAlreadySignedRule.cs:8 | contract |
| 14 | Contracts→Common | BusinessRuleError | Fitnet.Contracts/Src/Fitnet.Contracts.Core/AttachAnnexToBindingContract/BusinessRules/AnnexCanOnlyBeAttachedToActiveBindingContractRule.cs:23 | contract |
| 15 | Contracts→Common | IBusinessRule | Fitnet.Contracts/Src/Fitnet.Contracts.Core/AttachAnnexToBindingContract/BusinessRules/AnnexCanOnlyBeAttachedToActiveBindingContractRule.cs:5 | contract |
| 16 | Offers→Common | IIntegrationEvent | Fitnet/Src/Offers/Fitnet.Offers.Api/Prepare/OfferPrepareEvent.cs:5 | contract |
| 17 | Contracts→Common | IBusinessRule | Fitnet.Contracts/Src/Fitnet.Contracts.Core/PrepareContract/BusinessRules/CustomerMustBeSmallerThanMaximumHeightLimitRule.cs:5 | contract |
| 18 | Contracts→Common | IDomainEvent | Fitnet.Contracts/Src/Fitnet.Contracts.Core/TerminateBindingContract/BindingContractTerminatedEvent.cs:8 | contract |
| 19 | Contracts→Common | BusinessRuleError | Fitnet.Contracts/Src/Fitnet.Contracts.Core/PrepareContract/BusinessRules/PreviousContractHasToBeSignedRule.cs:13 | contract |
| 20 | Contracts→Common | BusinessRuleValidator | Fitnet.Contracts/Src/Fitnet.Contracts.Core/BindingContract.cs:47 | contract |

(All paths under `Chapter-4-applying-tactical-domain-driven-design/`.)

**ISI = 18/20 = 0.9.** The two model-level sites are implementation inheritance of
the shared-kernel `Entity` base class into the Contracts domain model (Annex,
Contract): the module's internal model now derives from a type it does not own.
Marker interfaces (IDomainEvent, IBusinessRule) and published error/validator types
were classified contract (purpose-built published abstractions). All domain-to-domain
integration remains event-contract based. Researcher verification of a 10% subsample
pending (verified_share 0.0).
