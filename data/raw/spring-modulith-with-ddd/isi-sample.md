# ISI sample: xsreality/spring-modulith-with-ddd

- URL: https://github.com/xsreality/spring-modulith-with-ddd.git
- SHA: bbbabe06d3af9ddd78c5699ca7b4dab36792ee8c
- Clone date: 2026-07-17

## Sampling frame

The repo has exactly **4 cross-module reference sites** in non-test main code (full
enumeration by `scripts/jvm_import_graph.py`, corroborated by the Spring Modulith
Documenter output). Sample = the whole population (4 of 4 sites; the "up to 10 sites"
budget is not binding), so no random draw was needed; the two-stage weighted design
degenerates to a census. Seed: n/a (census).

Classification scale: Khononov's four levels (intrusive < functional < model < contract).
ISI = contract-level classifications / total classified.

## Site 1 — borrow -> catalog (event consumption)

`src/main/java/example/borrow/application/CirculationDesk.java`

```java
import example.catalog.BookAddedToCatalog;
...
@ApplicationModuleListener
public void handle(BookAddedToCatalog event) {
    var command = new Book.AddBook(new Book.Barcode(event.inventoryNumber()), event.title(), event.isbn());
    books.save(Book.addBook(command));
}
```

`BookAddedToCatalog` is a `@DomainEvent` record of four String primitives, exposed in the
catalog API package, consumed asynchronously through the modulith event bus, and
immediately translated into borrow's own `Book.AddBook` command (anti-corruption at the
consumer). **Level: contract.**

## Site 2 — borrow -> useraccount (model type in controller signature)

`src/main/java/example/borrow/infrastructure/CirculationDeskController.java`

```java
import example.useraccount.UserAccount;
...
ResponseEntity<HoldInformation> holdBook(@RequestBody HoldRequest request, @Authenticated UserAccount userAccount) {
```

`UserAccount` is useraccount's domain model record (its javadoc: "A model to represent a
user account"), consumed directly as a method parameter type. It is intentionally exposed
(API package, primitives-only record), but it is the producer's model, not a dedicated
integration DTO: changes to `UserAccount` propagate directly into borrow's signatures.
**Level: model** (borderline contract; the conservative reading is recorded).

## Site 3 — borrow -> useraccount (annotation from named interface)

`src/main/java/example/borrow/infrastructure/CirculationDeskController.java`

```java
import example.useraccount.web.Authenticated;
...
ResponseEntity<HoldInformation> checkoutBook(@PathVariable("id") UUID holdId, @Authenticated UserAccount userAccount) {
```

`@Authenticated` is a marker annotation in the `@NamedInterface("web")` package, a pure
integration artifact carrying no model or behavior; resolution happens at runtime via
useraccount's argument resolver. **Level: contract.**

## Site 4 — app-root (residual) -> useraccount (component composition)

`src/main/java/example/LibraryWebSecurityConfiguration.java`

```java
import example.useraccount.KeycloakJwtAuthenticationConverter;
...
oauth2.jwt(jwtConfigurer -> jwtConfigurer.jwtAuthenticationConverter(new KeycloakJwtAuthenticationConverter()))
```

The composition root instantiates useraccount's exposed converter and hands it to Spring
Security behind the framework interface `Converter<Jwt, AbstractAuthenticationToken>`; no
internals of useraccount are touched. Composition-root wiring of an API-package component
through a framework abstraction. **Level: contract.** (Site involves the residual module;
retained because the census would otherwise have 3 sites; flagged so analyses can drop it.)

## Result

| Site | Pair | Level |
|---|---|---|
| 1 | borrow -> catalog | contract |
| 2 | borrow -> useraccount | model |
| 3 | borrow -> useraccount | contract |
| 4 | app-root -> useraccount | contract |

ISI = 3/4 = **0.75** (named-modules-only variant: 2/3 = 0.67). sample_size = 4,
verified_share = 1.0 (every snippet read in full context by the evaluator; no automated
first pass was needed at this scale).
