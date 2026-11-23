# Known false-positive patterns

Prosecutors find real bugs but also produce false positives. Drop or downgrade a charge to
`needs-info` only when it matches a pattern below AND you checked the code that makes it safe.
A loose resemblance is not a match.

| Pattern | Typical charge | Why it's often wrong | Check before dropping |
|---|---|---|---|
| Guarded upstream | "X can be null / negative / empty here" | A type, constraint, validator or earlier branch already excludes it | Find the guard: schema, DB constraint, type, caller check |
| Framework default | "No CSRF / escaping / retry / timeout" | The framework does it by default | Confirm the default in current docs (context7 or WebFetch) and that config doesn't turn it off |
| Design decision | "Price not snapshotted", "falls through unauthenticated" | Intended behaviour, documented in code, tests or plan | Quote the comment, test or plan line that states the intent |
| Test that "passes by accident" | "The mock hides the real path" | The patched name differs from the one the code under test uses, so the real path runs | Trace which object the code actually imports and calls |
| Harmless invalid input | "Accepts a negative id" | It's rejected later (404, no-op) with no side effect | Show the later rejection and that nothing was written before it |
| Dead config | "refetch / retry on focus" | Another setting makes it a no-op | Show the setting that overrides it |
| Scoped patch or mock | "Patching X breaks Y" | The patch rebinds one local reference only | Show Y imports X independently |
| Style as bug | "Should use Y instead of X" | Works correctly; a preference, not a failure | No failing input → low at most, never a blocker. Lens 4 scope charges use their own severity (judgment-rubric.md). |

Add a row here when a charge type proves false twice in real reviews, with the reason.
