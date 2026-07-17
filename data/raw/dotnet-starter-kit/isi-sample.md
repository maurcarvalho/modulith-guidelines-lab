# ISI sample — fullstackhero/dotnet-starter-kit

- URL: https://github.com/fullstackhero/dotnet-starter-kit.git
- SHA: 6f381db433dbf317f5a1bdf993df3ffbc99768af
- Clone date: 2026-07-17

Two-stage design per protocol: module pairs drawn with probability proportional
to reference-site weight, then a uniform-random non-test site within the pair;
seed 42 (scripts/dotnet_starterkit_graph.py), 10 draws with replacement over a
small site population (24 cross-module reference sites total), yielding 7
distinct sites. Classification on Khononov's four levels (intrusive /
functional / model / contract). All sites individually inspected by the
evaluator (verified_share 1.0).

| # | Pair | Site | Snippet | Level |
|---|---|---|---|---|
| 1 | Chat->Files | src/Modules/Chat/Modules.Chat/ChatModule.cs:69 | `builder.Services.AddScoped<FSH.Modules.Files.Contracts.IFileAccessPolicy, Authorization.ChatChannelFileAccessPolicy>();` | contract (implements a published Contracts interface; DI wiring against the Files module's declared surface) |
| 2 | Chat->Identity | src/Modules/Chat/Modules.Chat/Services/MentionResolver.cs:1 | `using FSH.Modules.Identity.Contracts.Services;` | contract (consumes Identity's published service interface from the Contracts assembly) |
| 3 | Notifications->Multitenancy | src/Modules/Notifications/Modules.Notifications/IntegrationEventHandlers/TenantExpiredEmailHandler.cs:3 | `using FSH.Modules.Multitenancy.Contracts.Events;` | contract (integration-event subscription via published event type; delivered over the in-process outbox/event bus) |
| 4 | Notifications->Billing | src/Modules/Notifications/Modules.Notifications/IntegrationEventHandlers/InvoiceIssuedEmailHandler.cs:5 | `using FSH.Modules.Billing.Contracts.Events;` | contract (integration-event subscription) |
| 5 | Chat->Files (repeat of #1) | ChatModule.cs:69 | same site | contract |
| 6 | Billing->Multitenancy | src/Modules/Billing/Modules.Billing/IntegrationEventHandlers/TenantRenewedIntegrationEventHandler.cs:4 | `using FSH.Modules.Multitenancy.Contracts.Events;` | contract (integration-event subscription) |
| 7 | Notifications->Multitenancy (repeat of #3) | TenantExpiredEmailHandler.cs:3 | same site | contract |
| 8 | Billing->Multitenancy (repeat of #6) | TenantRenewedIntegrationEventHandler.cs:4 | same site | contract |
| 9 | Chat->Identity | src/Modules/Chat/Modules.Chat/Features/v1/Messages/DeleteMessage/DeleteMessageCommandHandler.cs:8 | `using FSH.Modules.Identity.Contracts.Services;` | contract (published service interface) |
| 10 | Notifications->Multitenancy (repeat of #3) | TenantExpiredEmailHandler.cs:3 | same site | contract |

## Result

ISI = 10/10 contract-level = 1.0 (sample_size 10, 7 distinct sites,
verified_share 1.0). Zero model, functional, or intrusive couplings in the
sample; consistent with the exhaustive scan, where all 24 cross-module
reference sites hit `.Contracts` namespaces (api_boundary_ratio 1.0) and the
`noncontract_cross_module_sites` list in graph.json is empty. In-process
integration-event subscriptions (MediatR-style bus with outbox) are classified
as contract-level integration per the .NET evaluator notes: contracts by
design, not absence of coupling.
