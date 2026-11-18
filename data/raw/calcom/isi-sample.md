# ISI sample: calcom/cal.com

- Repo: calcom/cal.com
- Clone URL: https://github.com/calcom/cal.com.git
- Pinned SHA: f00434927386c9ecdcbd7e6c5f82d22044a245bc
- Clone date: 2026-07-17
- Set: held-out replication (analysis/EXTENSION-PLAN.md E1), group B
- Design: protocol step 9 two-stage sampling. Stage 1: module pair drawn with probability proportional to its cross-module reference-site count (with replacement). Stage 2: one uniform-random site inside the drawn pair, without replacement. Seed 20261118, n=20, 8193 sites over 371 module pairs (`scripts/calcom_isi_sample.py`; drawn sites in `data/raw/calcom/isi-drawn.json`). The graph scope excludes tests, stories, and generated files, so every site is non-test by construction.
- Classification: decision tree of `analysis/ISI_Classification_Rulebook.md` Section 2, first matching branch wins, with the Section 4 shared-utility convention.
- First pass: LLM evaluator, unverified (verified_share 0.0); provisional by construction for the held-out set.

## Tally

| Level | Sites |
|---|---|
| contract | 17 |
| model | 3 |
| functional | 0 |
| intrusive | 0 |

ISI = contract / total = **17/20 = 0.85**. Utility-convention sites: 11 of 20; counting them at the functional level instead (the pre-convention reading) gives 6/20 = 0.30. Heavy pairs dominate the draw: web and features importing the shared lib, ui, dayjs, and i18n packages. The three model-level sites are repository classes and an inferred router output type.

## Sites

### 01. @calcom/web -> @calcom/ui (pair weight 993)

- Site: `apps/web/modules/settings/security/password-view.tsx:15` -> `packages/ui/components/button/index.ts`

```ts
import { Button } from "@calcom/ui/components/button";
// L166: <Button
// L171: </Button>
// L213: <Button
// L220: </Button>
```

- **Level: contract**. Q4 yes/Q4a encapsulates: published component entry point (package exports ./components/button); props are the integration interface.

### 02. @calcom/features -> @calcom/dayjs (pair weight 71)

- Site: `packages/features/bookings/lib/bookingSuccessRedirect.ts:1` -> `packages/dayjs/index.ts`

```ts
import dayjs from "@calcom/dayjs";
// L108: const hostStartTime = dayjs(booking.startTime).tz(booking.user.timeZone).format();
// L124: const attendeeStartTime = dayjs(booking.startTime).tz(attendeeTimeZone).format();
```

- **Level: contract** (utility convention). Section 4 utility convention: domain-free date helper, primitives in and out.

### 03. @calcom/api-v2 -> @calcom/platform-types (pair weight 122)

- Site: `apps/api/v2/src/filters/prisma-exception.filter.ts:14` -> `packages/platform/types/index.ts` (type-only import)

```ts
import type { Response } from "@calcom/platform-types";
// L36: const response = ctx.getResponse<Response>();
```

- **Level: contract**. Q4 yes: API response envelope type of the platform DTO package (integration-specific model), type-only.

### 04. @calcom/features -> @calcom/lib (pair weight 492)

- Site: `packages/features/bookings/lib/handleSeats/reschedule/owner/combineTwoSeatedBookings.ts:7` -> `packages/lib/http-error.ts`

```ts
import { HttpError } from "@calcom/lib/http-error";
// L56: throw new HttpError({ statusCode: 409, message: ErrorCode.NotEnoughAvailableSeats });
// L107: throw new HttpError({ statusCode: 404, message: "Updated booking not found" });
```

- **Level: contract** (utility convention). Section 4 utility convention: generic error type.

### 05. @calcom/trpc -> @calcom/features (pair weight 237)

- Site: `packages/trpc/server/routers/viewer/eventTypes/getActiveOnOptions.handler.ts:1` -> `packages/features/eventtypes/repositories/eventTypeRepository.ts`

```ts
import { EventTypeRepository } from "@calcom/features/eventtypes/repositories/eventTypeRepository";
// L80: const eventTypeRepo = new EventTypeRepository(ctx.prisma);
```

- **Level: model**. Q3: consumer instantiates the upstream repository over the shared ORM client and reads the upstream's internal event-type entities.

### 06. @calcom/web -> @calcom/lib (pair weight 843)

- Site: `apps/web/components/dialog/RescheduleDialog.tsx:5` -> `packages/lib/hooks/useLocale.ts`

```ts
import { useLocale } from "@calcom/lib/hooks/useLocale";
// L20: const { t } = useLocale();
```

- **Level: contract** (utility convention). Section 4 utility convention: i18n hook returning a translate function.

### 07. @calcom/web -> @calcom/features (pair weight 587)

- Site: `apps/web/app/(use-page-wrapper)/apps/(homepage)/page.tsx:6` -> `packages/features/users/repositories/UserRepository.ts`

```ts
import { UserRepository } from "@calcom/features/users/repositories/UserRepository";
// L29: const userRepo = new UserRepository(prisma);
```

- **Level: model**. Q3: consumer instantiates the upstream repository and reads its internal user/team entities.

### 08. @calcom/features -> @calcom/lib (pair weight 492)

- Site: `packages/features/calendars/weeklyview/components/DefaultOutOfOfficeSlot.tsx:3` -> `packages/lib/hooks/useLocale.ts`

```ts
import { useLocale } from "@calcom/lib/hooks/useLocale";
// L7: const { t } = useLocale();
```

- **Level: contract** (utility convention). Section 4 utility convention: i18n hook.

### 09. @calcom/api-v2 -> @calcom/platform-types (pair weight 122)

- Site: `apps/api/v2/src/filters/calendar-service-exception.filter.ts:15` -> `packages/platform/types/index.ts`

```ts
import { Response } from "@calcom/platform-types";
// L37: const response = ctx.getResponse<Response>();
```

- **Level: contract**. Q4 yes: API response envelope type of the platform DTO package.

### 10. @calcom/features -> @calcom/dayjs (pair weight 71)

- Site: `packages/features/calendars/weeklyview/_storybookData.ts:1` -> `packages/dayjs/index.ts`

```ts
import dayjs from "@calcom/dayjs";
// L6: const startDate = dayjs().set("hour", 11).set("minute", 0);
```

- **Level: contract** (utility convention). Section 4 utility convention: domain-free date helper.

### 11. @calcom/web -> @calcom/lib (pair weight 843)

- Site: `apps/web/modules/event-types/components/tabs/webhooks/EventWebhooksTab.tsx:6` -> `packages/lib/constants.ts`

```ts
import { APP_NAME } from "@calcom/lib/constants";
// L151: {t("add_webhook_description", { appName: APP_NAME })}
```

- **Level: contract** (utility convention). Section 4 utility convention: configuration constant (application name string).

### 12. @calcom/web -> @calcom/ui (pair weight 993)

- Site: `apps/web/modules/data-table/components/segment/RenameSegmentDialog.tsx:5` -> `packages/ui/components/dialog/index.ts`

```ts
import { Dialog, DialogContent, DialogFooter, DialogHeader } from "@calcom/ui/components/dialog";
// L53: <Dialog
// L60: <DialogContent>
// L61: <DialogHeader title={t("rename_segment")} />
// L71: <DialogFooter>
```

- **Level: contract**. Q4 yes/Q4a encapsulates: published component entry point (exports ./components/dialog).

### 13. @calcom/features -> @calcom/dayjs (pair weight 71)

- Site: `packages/features/bookings/lib/handleNewBooking/checkBookingAndDurationLimits.ts:1` -> `packages/dayjs/index.ts`

```ts
import dayjs from "@calcom/dayjs";
// L34: const startAsDate = dayjs(reqBodyStart).toDate();
```

- **Level: contract** (utility convention). Section 4 utility convention: domain-free date helper.

### 14. @calcom/features -> @calcom/feature-auth (pair weight 7)

- Site: `packages/features/bookings/lib/service/RegularBookingService.ts:17` -> `packages/features/auth/lib/verifyCodeUnAuthenticated.ts`

```ts
import { verifyCodeUnAuthenticated } from "@calcom/features/auth/lib/verifyCodeUnAuthenticated";
// L622: await verifyCodeUnAuthenticated(bookerEmail, verificationCode);
```

- **Level: contract**. Q4 no-branch: plain public function call passing two primitives (email, code); the verification rule stays inside the upstream function. Borderline: the call order (verify before booking) admits a functional/sequential reading.

### 15. @calcom/atoms -> @calcom/lib (pair weight 42)

- Site: `packages/platform/atoms/event-types/payments/StripePaymentForm.tsx:2` -> `packages/lib/constants.ts`

```ts
import { WEBAPP_URL } from "@calcom/lib/constants";
// L64: return_url: `${WEBAPP_URL}/booking/${params.uid}`,
```

- **Level: contract** (utility convention). Section 4 utility convention: configuration constant (base URL string).

### 16. @calcom/features -> @calcom/i18n (pair weight 17)

- Site: `packages/features/tasker/tasks/crm/lib/buildCalendarEvent.ts:5` -> `packages/i18n/server.ts`

```ts
import { getTranslation } from "@calcom/i18n/server";
// L63: const organizerT = await getTranslation(booking.user?.locale ?? "en", "common");
// L68: getTranslation(attendee.locale ?? "en", "common").then((tAttendee: Awaited<ReturnType<typeof getTranslation>>) => ({
```

- **Level: contract** (utility convention). Section 4 utility convention: i18n lookup with primitive arguments.

### 17. @calcom/feature-auth -> @calcom/i18n (pair weight 4)

- Site: `packages/features/auth/lib/passwordResetRequest.ts:2` -> `packages/i18n/server.ts`

```ts
import { getTranslation } from "@calcom/i18n/server";
// L51: const t = await getTranslation(user.locale ?? "en", "common");
```

- **Level: contract** (utility convention). Section 4 utility convention: i18n lookup with primitive arguments.

### 18. @calcom/web -> @calcom/ui (pair weight 993)

- Site: `apps/web/components/dialog/EditLocationDialog.tsx:25` -> `packages/ui/components/form/index.ts`

```ts
import { Form, Input } from "@calcom/ui/components/form";
// L63: <Input {...locationFormMethods.register(eventLocationType.variable)} type="text" {...remainingProps} />
// L226: <Form
// L344: </Form>
```

- **Level: contract**. Q4 yes/Q4a encapsulates: published component entry point (exports ./components/form).

### 19. @calcom/web -> @calcom/trpc (pair weight 309)

- Site: `apps/web/modules/settings/components/BookerLayoutSelector.tsx:10` -> `packages/trpc/react/index.ts` (type-only import)

```ts
import type { RouterOutputs } from "@calcom/trpc/react";
// L39: user?: Partial<Pick<RouterOutputs["viewer"]["me"]["get"], "defaultBookerLayouts">>;
// L109: user?: Partial<Pick<RouterOutputs["viewer"]["me"]["get"], "defaultBookerLayouts">>;
```

- **Level: model**. Q4a mirrors 1:1: the router output type is inferred from the handler's return value, so the consumer binds to the upstream's internal result shape.

### 20. @calcom/web -> @calcom/lib (pair weight 843)

- Site: `apps/web/modules/availability/[schedule]/schedule-view.tsx:12` -> `packages/lib/http-error.ts`

```ts
import { HttpError } from "@calcom/lib/http-error";
// L87: if (err instanceof HttpError) {
```

- **Level: contract** (utility convention). Section 4 utility convention: generic error type (instanceof check).
