# ISI sample: avosalmon/modular-monolith-laravel

- URL: https://github.com/avosalmon/modular-monolith-laravel.git
- SHA: 10fa9e08c58468e5b0edb38a44b175cb542e5e46
- Clone date: 2026-07-17

Design: two-stage per protocol (pairs drawn proportional to reference-site weight,
then uniform non-test site within pair), seed 42, cap 10. The named-module
cross-reference universe holds only 8 sites, so the draw exhausts it: this is a
census of all 8 cross-module dependency sites, not a subsample. Pair weights:
Order->Inventory 3, Order->Payment 1, Order->Shipping 2, Shipping->Order 2.
Classification: Khononov four levels (contract / model / functional / intrusive);
ISI = contract-level / total. All 8 snippets read in full by the evaluator
(verified_share = 1.0).

## Sites

### 1. Order -> Shipping — contract
`src/Order/Domain/Listeners/HandleOrderShipment.php:7`
```php
use Laracon\Shipping\Contracts\Events\ParcelShipped;
...
public function handle(ParcelShipped $event)
```
Listener consumes Shipping's published contract event. Integration through an
explicitly published event contract: **contract**.

### 2. Order -> Inventory — contract
`src/Order/Domain/Models/Order.php:10`
```php
use Laracon\Inventory\Contracts\DataTransferObjects\ProductDto;
```
Order's domain model receives Inventory data as a contract DTO (used in
`addOrderLine(ProductDto $product, ...)`): **contract**.

### 3. Shipping -> Order — contract
`src/Shipping/Domain/Listeners/NotifyWarehouse.php:8`
```php
use Laracon\Order\Contracts\Events\OrderFulfilled;
...
public function handle(OrderFulfilled $event)
{
    Log::info('NotifyWarehouse: '.$event->orderId);
```
Listener on Order's contract event, reads only the event payload: **contract**.

### 4. Order -> Inventory — contract
`src/Order/Application/Http/Controllers/OrderController.php:10`
```php
use Laracon\Inventory\Contracts\ProductService;
...
private ProductService $productService
...
$this->productService->decrementStock($cartItem->product_id, $cartItem->quantity);
```
Constructor-injected contract interface, container-bound to Inventory's
implementation: **contract**. (Note: called synchronously inside a cross-module
`DB::transaction`; contract-level coupling but transactionally entangled: logged as
texture for G4, does not change the level.)

### 5. Order -> Shipping — contract
`src/Order/Providers/EventServiceProvider.php:9`
```php
use Laracon\Shipping\Contracts\Events\ParcelShipped;
...
protected $listen = [ ParcelShipped::class => [ HandleOrderShipment::class ] ];
```
Event-listener wiring keyed on the contract event class: **contract**.

### 6. Shipping -> Order — contract
`src/Shipping/Providers/EventServiceProvider.php:8`
```php
use Laracon\Order\Contracts\Events\OrderFulfilled;
...
protected $listen = [ OrderFulfilled::class => [ NotifyWarehouse::class ] ];
```
Same wiring pattern in the opposite direction: **contract**.

### 7. Order -> Inventory — model
`src/Order/Domain/Models/CartItem.php:10`
```php
use Laracon\Inventory\Domain\Models\Product;
...
public function product(): BelongsTo
{
    return $this->belongsTo(Product::class);
}
```
Eloquent relation to Inventory's INTERNAL domain model (not in Contracts/): Order
couples to Inventory's persistence model shape. Classified **model** (defensible as
intrusive since the target is non-public internals; either grade is non-contract,
so ISI is unaffected). This is also the repo's single declared-graph violation.

### 8. Order -> Payment — contract
`src/Order/Application/Http/Controllers/OrderController.php:17`
```php
use Laracon\Payment\Contracts\PaymentService;
...
$this->paymentService->charge($order->id, $order->total_amount);
```
Constructor-injected contract interface: **contract**.

## Result

| Level | Sites |
|---|---|
| contract | 7 |
| model | 1 |
| functional | 0 |
| intrusive | 0 |

ISI = 7/8 = **0.875**. sample_size = 8 (census), verified_share = 1.0.
LLM-first-pass and human verification coincide (single evaluator read every site).
