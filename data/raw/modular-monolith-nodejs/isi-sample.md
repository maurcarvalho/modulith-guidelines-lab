# ISI sample: mgce/modular-monolith-nodejs

- URL: https://github.com/mgce/modular-monolith-nodejs.git
- SHA: 83adcbcf87f66668b4509c743a8907a7d35a0743
- Clone date: 2026-07-17
- Design: two-stage, module pairs drawn proportional to reference-site weight
  (125 cross-module non-test import sites), then one uniform-random site within the
  pair. Seed 20260717 (see commands.sh). 10 sites requested, 10 drawn (2 pairs drawn
  twice yielded duplicate files for sites 4/7 pattern-wise but distinct files).
- Classification scale (Khononov): contract > model > function > intrusive.
  Conventions used: import of pure interfaces/abstract types published for
  integration = contract; import of shared domain primitives (AggregateId,
  DomainEvent, AggregateRoot from shared-kernel) = model; inheritance/reuse of
  another package's concrete implementation (MikroOrmRepository base class, GuidType
  custom ORM type) = function; no intrusive (deep/private) access found, consistent
  with api_boundary_ratio = 1.0.

## Sites

1. booking -> abstract-core, `src/modules/booking/src/api/routes/couch-booking-request.router.ts`
   imports `CommandDispatcher` (interface only), injected via awilix.
   -> **contract**
2. booking -> abstract-core, `src/modules/booking/src/application/couch-booking-request/handlers/reject-couch-booking-request/reject-couch-booking-request.command.ts`
   implements `Command<T>` interface. -> **contract**
3. booking -> infrastructure, `src/modules/booking/src/infrastructure/mikro-orm/repositories/couch-booking-request.repository.ts`
   `extends MikroOrmRepository` (concrete base class reuse). -> **function**
4. booking -> shared-kernel, `src/modules/booking/src/domain/bookable-couch/event/couch-booking-created.event.ts`
   uses `AggregateId`, `DomainEvent<T>` shared domain primitives. -> **model**
5. booking -> abstract-core, `src/modules/booking/src/application/bookable-couch/subscribers/couch-created.subscriber.ts`
   implements `EventSubscriber` interface (integration contract). -> **contract**
6. infrastructure -> abstract-core, `src/shared/infrastructure/src/redis/redis.queue.ts`
   implements `QueueClient` interface. -> **contract**
7. booking -> shared-kernel, `src/modules/booking/src/domain/bookable-couch/event/bookable-couch-archived.event.ts`
   uses `AggregateId`, `DomainEvent<T>`. -> **model**
8. booking -> infrastructure, `src/modules/booking/src/infrastructure/mikro-orm/entity-schemas/booking-cancellation.entity.ts`
   uses concrete `GuidType` ORM custom type. -> **function**
9. infrastructure -> abstract-core, `src/shared/infrastructure/src/express/middleware/auth.ts`
   imports `Logger` interface + `AuthenticatedUser` type. -> **contract**
10. booking -> infrastructure, `src/modules/booking/src/infrastructure/mikro-orm/entity-schemas/booking.ts`
    uses concrete `GuidType`. -> **function**

## Result

- contract: 5, model: 2, function: 3, intrusive: 0
- ISI (contract share) = 5/10 = **0.5**
- verified_share = 1.0 (all 10 snippets read and classified manually; no automated
  first pass needed at this sample size)

## Reading (calibration note)

Every sampled site targets a SHARED package (abstract-core / infrastructure /
shared-kernel); domain modules have zero static peer-to-peer imports, so the ISI
sample structurally cannot contain peer-domain integration. Peer integration happens
over the Redis message broker with duplicated local event contracts (ADR-0005),
which is contract-level by design but invisible to import-based sampling. An ISI of
0.5 on this repo therefore measures the style of coupling to the shared kernel and
infrastructure (interfaces + shared primitives + one base class), not
domain-boundary erosion. On a repo designed as a calibration HIGH, this indicates
the import-sampled ISI penalizes shared-kernel/base-class reuse: an instrument
characteristic to remember when interpreting corpus values against the 0.8 default.
