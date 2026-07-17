# ISI sample: meysamhadeli/booking-modular-monolith

- URL: https://github.com/meysamhadeli/booking-modular-monolith.git
- SHA: 37104461815d230a1311f734664603ded7a94305
- Clone date: 2026-07-17

## Sampling design

The protocol's two-stage weighted sample (up to 10 sites requested for this repo) was
replaced by a **census**: the entire non-test cross-domain-module reference population is
exactly 10 sites (4 gRPC call sites + 2 gRPC client DI registrations + 3 integration-event
publish sites + 1 consumer). No random draw, no seed needed; every site classified.
Module-to-BuildingBlocks (shared kernel) references are by-design library imports, out of
the ISI population (module-pair integration only). Classification on Khononov's four
integration-strength levels (intrusive / model / functional / contract); ISI = share of
contract-level sites. All 10 snippets read in full by the evaluator (verified_share 1.0).

## Sites

### 1. Booking => Flight, gRPC unary call (contract)
`src/Modules/Booking/src/Booking/Features/CreatingBook/V1/CreateBooking.cs:102`
```csharp
var flight =
    await _flightGrpcServiceClient.GetByIdAsync(new BookingFlight.GetByIdRequest { Id = command.FlightId.ToString() }, cancellationToken: cancellationToken);
```
Typed client generated from Booking's own copy of `flight.proto`; no Flight types
referenced. Contract-level (wire DTO, explicit schema).

### 2. Booking => Passenger, gRPC unary call (contract)
`src/Modules/Booking/src/Booking/Features/CreatingBook/V1/CreateBooking.cs:110`
```csharp
var passenger =
    await _passengerGrpcServiceClient.GetByIdAsync(new BookingPassenger.GetByIdRequest { Id = command.PassengerId.ToString() }, cancellationToken: cancellationToken);
```
Contract-level (duplicated `passenger.proto` schema).

### 3. Booking => Flight, gRPC unary call (contract)
`src/Modules/Booking/src/Booking/Features/CreatingBook/V1/CreateBooking.cs:113`
```csharp
.GetAvailableSeatsAsync(new GetAvailableSeatsRequest { FlightId = command.FlightId.ToString() }, cancellationToken: cancellationToken)
```
Contract-level.

### 4. Booking => Flight, gRPC state-changing call (contract)
`src/Modules/Booking/src/Booking/Features/CreatingBook/V1/CreateBooking.cs:134`
```csharp
await _flightGrpcServiceClient.ReserveSeatAsync(new ReserveSeatRequest
{
    FlightId = flight.FlightDto.Id,
    SeatNumber = emptySeat?.SeatNumber
}, cancellationToken: cancellationToken);
```
Contract-level. Note: synchronous cross-module WRITE inside CreateBooking with no
compensation on later failure (Study A texture: outbox exists for events, not for this
gRPC write).

### 5. Booking => Flight, gRPC client registration (contract)
`src/Modules/Booking/src/Extensions/Infrastructure/GrpcClientExtensions.cs:17`
```csharp
services.AddGrpcClient<FlightGrpcService.FlightGrpcServiceClient>(o =>
{
    o.Address = new Uri(grpcOptions.FlightAddress);
})
```
URL-configured (string channel), resilience-wrapped (retry + circuit breaker + timeout).
Contract-level.

### 6. Booking => Passenger, gRPC client registration (contract)
`src/Modules/Booking/src/Extensions/Infrastructure/GrpcClientExtensions.cs:46`
```csharp
services.AddGrpcClient<PassengerGrpcService.PassengerGrpcServiceClient>(o =>
```
Contract-level, same pattern as site 5.

### 7. Identity => Passenger, integration-event publish (contract)
`src/Modules/Identity/src/Identity/Features/RegisteringNewUser/V1/RegisterNewUser.cs:130`
```csharp
await _eventDispatcher.SendAsync(new UserCreated(applicationUser.Id, ...
```
`UserCreated(Guid Id, string Name, string PassportNumber)` is a dedicated integration
event in `BuildingBlocks/Contracts/EventBus.Messages/IdentityContracts.cs`, dispatched
through the outbox (PersistMessageProcessor) onto the in-memory MassTransit bus.
Contract-level. Caveat: the contract carries `PassportNumber`, a passenger-domain
attribute, in the Identity contract (mild contract-design smell, still contract-level).

### 8. Identity => Passenger, integration-event publish in seeder (contract)
`src/Modules/Identity/src/Data/Seed/IdentityDataSeeder.cs:76`
```csharp
new UserCreated(
```
Same contract as site 7. Contract-level.

### 9. Identity => Passenger, integration-event publish in seeder (contract)
`src/Modules/Identity/src/Data/Seed/IdentityDataSeeder.cs:94`
```csharp
new UserCreated(
```
Contract-level.

### 10. Passenger <= Identity, integration-event consumer (contract)
`src/Modules/Passenger/src/Identity/Consumers/RegisteringNewUser/V1/RegisterNewUser.cs:16,34`
```csharp
public class RegisterNewUserHandler : IConsumer<UserCreated>
...
public async Task Consume(ConsumeContext<UserCreated> context)
```
Consumes only the shared contract record; maps to its own aggregate
(`Passenger.Create(...)`). Contract-level.

## Result

| Level | Sites |
|---|---|
| Contract | 10 |
| Functional | 0 |
| Model | 0 |
| Intrusive (implementation) | 0 |

**ISI = 10/10 = 1.0** (sample_size 10, census; verified_share 1.0).

Saturation at contract level is the expected group-D reading: every cross-module
integration goes through an explicit contract (duplicated proto files or shared
integration-event records), never through another module's types.
