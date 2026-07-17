# ISI sample: kgrzybek/modular-monolith-with-ddd

- Repo: kgrzybek/modular-monolith-with-ddd
- Clone URL: https://github.com/kgrzybek/modular-monolith-with-ddd.git
- Pinned SHA: 91c8ef24b4cb6ef558c95d8267fa07d68c7059f8
- Clone date: 2026-07-17

Sampling frame: all 21 non-test cross-module reference sites (namespace-qualified
using-directive sites resolved to modules; frame in graph.json `edge_sites`).
Two-stage draw per protocol: module pair drawn proportional to reference-site
weight, then uniform site within the pair; duplicates rejected. Seed 42
(python3.13 `random`), n = 10 (task-specified cap). Classification: Khononov's
four levels (contract / model / functional / intrusive). Every site inspected in
source (verified_share = 1.0).

| # | Pair | Site (file:line) | Referenced namespace | Level |
|---|---|---|---|---|
| 1 | Payments->Meetings | src/Modules/Payments/Application/MeetingFees/MeetingAttendeeAddedIntegrationEventHandler.cs:1 | Meetings.IntegrationEvents | contract |
| 2 | Payments->Registrations | src/Modules/Payments/Application/Payers/CreatePayer/NewUserRegisteredIntegrationEventHandler.cs:2 | Registrations.IntegrationEvents | contract |
| 3 | Meetings->Administration | src/Modules/Meetings/Application/MeetingGroupProposals/MeetingGroupProposalAcceptedIntegrationEventHandler.cs:1 | Administration.IntegrationEvents.MeetingGroupProposals | contract |
| 4 | Administration->Meetings | src/Modules/Administration/Application/MeetingGroupProposals/MeetingGroupProposedIntegrationEventHandler.cs:3 | Meetings.IntegrationEvents | contract |
| 5 | Payments->Administration | src/Modules/Payments/Infrastructure/Configuration/EventsBus/EventsBusStartup.cs:3 | Administration.IntegrationEvents.MeetingGroupProposals | contract |
| 6 | Meetings->Administration | src/Modules/Meetings/Infrastructure/Configuration/EventsBus/EventsBusStartup.cs:3 | Administration.IntegrationEvents.MeetingGroupProposals | contract |
| 7 | Registrations->UserAccess | src/Modules/Registrations/Infrastructure/Configuration/UserAccess/UserAccessAutofacModule.cs:2 | UserAccess.Application.Contracts (+ line 3: UserAccess.Infrastructure) | intrusive |
| 8 | Payments->Registrations | src/Modules/Payments/Infrastructure/Configuration/EventsBus/EventsBusStartup.cs:5 | Registrations.IntegrationEvents | contract |
| 9 | UserAccess->Meetings | src/Modules/UserAccess/Infrastructure/Configuration/EventsBus/EventsBusStartup.cs:3 | Meetings.IntegrationEvents | contract |
| 10 | Administration->Registrations | src/Modules/Administration/Infrastructure/Configuration/EventsBus/EventsBusStartup.cs:4 | Registrations.IntegrationEvents | contract |

ISI = contract / total = 9/10 = 0.90 (passes the paper's >= 0.8 gate).

## Snippets and rationale

### 1, 2, 3, 4 — integration-event handlers (contract)

Pattern (site 1 shown; 2-4 identical in structure): the handler consumes another
module's `*IntegrationEvent` message (a dedicated integration contract in an
IntegrationEvents project) and translates it into the consuming module's OWN
command via its own `ICommandsScheduler`. No foreign domain model, no foreign
logic. Textbook contract coupling.

```csharp
// src/Modules/Payments/Application/MeetingFees/MeetingAttendeeAddedIntegrationEventHandler.cs
internal class MeetingAttendeeAddedIntegrationEventHandler
    : INotificationHandler<MeetingAttendeeAddedIntegrationEvent>
{
    public async Task Handle(MeetingAttendeeAddedIntegrationEvent notification, ...)
    {
        if (notification.FeeValue.HasValue)
        {
            await _commandsScheduler.EnqueueAsync(new CreateMeetingFeeCommand(
                Guid.NewGuid(), notification.AttendeeId, notification.MeetingId,
                notification.FeeValue.Value, notification.FeeCurrency));
        }
    }
}
```

### 5, 6, 8, 9, 10 — event-bus subscription wiring (contract)

Pattern: module startup subscribes a generic handler to another module's
integration-event TYPE. The only foreign symbol is the contract message class.

```csharp
// src/Modules/Meetings/Infrastructure/Configuration/EventsBus/EventsBusStartup.cs
SubscribeToIntegrationEvent<MeetingGroupProposalAcceptedIntegrationEvent>(eventBus, logger);
SubscribeToIntegrationEvent<SubscriptionExpirationDateChangedIntegrationEvent>(eventBus, logger);
SubscribeToIntegrationEvent<NewUserRegisteredIntegrationEvent>(eventBus, logger);
SubscribeToIntegrationEvent<MeetingFeePaidIntegrationEvent>(eventBus, logger);
```

### 7 — Registrations composes UserAccess internals (intrusive)

```csharp
// src/Modules/Registrations/Infrastructure/Configuration/UserAccess/UserAccessAutofacModule.cs
using CompanyName.MyMeetings.Modules.UserAccess.Application.Contracts;
using CompanyName.MyMeetings.Modules.UserAccess.Infrastructure;   // <- another module's Infrastructure

builder.RegisterType<UserAccessModule>()      // concrete type from UserAccess.Infrastructure
    .As<IUserAccessModule>()
    .InstancePerLifetimeScope();
```

Registrations registers UserAccess's concrete composition-root type in its own
container so its `UserAccessGateway` (src/Modules/Registrations/Infrastructure/
Users/UserAccessGateway.cs) can invoke `new CreateUserCommand(...)` from
`UserAccess.Application.Users.CreateUser` (an internal application namespace, not
the Contracts surface). Classified **intrusive**: it depends on another module's
infrastructure internals. Annotated in the module map as a deliberate,
csproj-declared, documented strangler-extraction gateway (PR #309), not drift;
it is the repo's demonstration of the pre-extraction pattern.

## Notes

- Frame is using-directive sites; each classified against the actual usage in
  the file body, not the using line alone.
- 9/10 saturation at contract level is a finding about the reference design
  (IntegrationEvents-only integration), not a sampling artifact: 17/21 frame
  sites hit IntegrationEvents namespaces, 2 hit Application.Contracts, and only
  2 (both in the sampled gateway files) hit non-surface namespaces.
