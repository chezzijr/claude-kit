# Known False Positives

S++ agents find real bugs but also produce false positives. Always verify before fixing.

| Agent | False positive | Why it's wrong |
|-------|---------------|----------------|
| **Solidity Smart Contract** | "`action_map` undefined for OPTIONS/HEAD" | By design — safe methods correctly fall through to unauthenticated |
| **Solidity Smart Contract** | "cover returns `''` but TS types `string|null`" | DRF `ImageField` serializes empty `FieldFile` as `null`, not `""` — TS type is correct |
| **Solidity Smart Contract** | "Deactivated user passes GracefulAuthMixin" | SimpleJWT's default `USER_AUTHENTICATION_RULE` checks `is_active` — raises `AuthenticationFailed`, caught by mixin, degrades to anonymous |
| **Incident Response Commander** | "null category crashes page" | `Book.category` is `ForeignKey(on_delete=PROTECT)` with no `null=True` — can never be null |
| **Data Engineer** | "UniqueConstraint column order wrong for book-only queries" | Django FK auto-index covers `book_id` queries independently |
| **Firmware Embedded** | "`cart:None` ghost key when no session cookie" | `_update_anon_item`/`_remove_anon_item` raise `ItemNotFoundError` before any `cache.set`, so key is never written |
| **Firmware Embedded** | "`cover.url` on empty FileField raises ValueError" | Django `FieldFile.__bool__` returns `bool(self.name)` — empty string is falsy, so `if book.cover` is False |
| **Blockchain DApp** | "Price not snapshotted (retroactive manipulation)" | Design decision — cart prices should reflect current catalog; order/checkout would snapshot |
| **Game Economy** | "`book_id` accepts negative integers" | Negative book_id passes serializer but `Book.objects.filter(pk=negative).exists()` → False → 404, harmless |
| **Solidity Smart Contract** | "`useQuery` for activation will refetch on focus and re-hit endpoint" | With `staleTime: Infinity` data is always fresh — `refetchOnWindowFocus`/`refetchOnMount` are no-ops. The query will NOT re-hit the endpoint. (Both Solidity and Godot Gameplay flagged this on BOOKL-17 cold pass.) Code smell still valid (use `useMutation` for clarity) but no real bug. |
| **Solidity Smart Contract** | "Checkout phone field accepts empty string — `z.string().max(20)` with no `.min(1)`" | Backend explicitly treats phone as optional: `models.CharField(blank=True, default="")` + serializer `required=False, allow_blank=True`. There is even a `test_phone_optional` backend test asserting this. The frontend schema correctly matches. (BOOKL-17 cold pass) |
| **Godot Gameplay** | "`<input value={NaN}>` triggers React's 'value should not be NaN' warning" | React 19 silently coerces NaN on number inputs to empty string with no warning. Behavior verified by test that pre-asserts both `input.value === ""` and zero NaN warnings — passes without any guard. (BOOKL-17 cold pass 2) |
| **Godot Gameplay** | Same as above — `useQuery` + `staleTime: Infinity` flagged as refetch risk | See above. |
| **Godot Gameplay** | "CSRF `PermissionDenied` swallowed by `_handle_infrastructure_errors` decorator, returning 500 instead of 403" | Decorator order matters: `@method_decorator(csrf_protect)` wraps `@_handle_infrastructure_errors(view_method)`, so `csrf_protect` runs **outermost**. `PermissionDenied` is raised before the inner decorator can see it, and DRF's default exception handler renders it as 403. (BOOKL-10 cold pass) |
| **Godot Gameplay** | "`test_unexpected_error` passes by accident because `stripe.StripeError` is a Mock" | The test patches `apps.orders.services.stripe`, but `views.py` imports `stripe` **independently**. The view's `except stripe.StripeError` uses the real class, so `RuntimeError` correctly falls through to the generic `except Exception`. Test passes for the right reason. (BOOKL-10 cold pass) |
| **SRE (Site Reliability Engineer)** | "No `cache.clear()` fixture visible — throttle counter leaks across tests" | `backend/apps/orders/tests/conftest.py` has an autouse `_clear_cache` fixture that runs `cache.clear()` both before and after each test. Fixture was missed because it lived in conftest, not the test file. (BOOKL-10 cold pass) |
| **DevOps Automator** | "`@patch(\"apps.orders.views.settings\")` corrupts middleware by replacing real settings with MagicMock" | Python module patching is a **local-reference** rebind — only `apps.orders.views.settings` gets the Mock. Django middleware imports `settings` from `django.conf` independently and sees the real settings object. Scoped correctly. (BOOKL-10 cold pass) |
| **Solidity Smart Contract** | "`PaymentIntentResponseSerializer` used without `.is_valid()` — type contract is a lie" | `.is_valid()` is for **input** validation (deserialization). Output serialization via `Serializer(instance).data` is the standard DRF pattern and does not need (nor permit) calling `.is_valid()`. (BOOKL-10 cold pass) |
| **Solidity Smart Contract** | "Book price rounding drift — `ROUND_HALF_UP` on cents may diverge from stored total" | `Book.price` is `DecimalField(max_digits=10, decimal_places=2)`, so >2dp values are impossible. The rounding step is a no-op in practice. (BOOKL-10 cold pass) |

**False positive rate by tier:**
- S++ agents: ~20-50% false positive rate, but their true positives are uniquely valuable
- S+/S agents: lower false positive rate but findings overlap more

**Rule: Never fix an agent's finding without verifying it first.** Agents flag possibilities, not certainties.
