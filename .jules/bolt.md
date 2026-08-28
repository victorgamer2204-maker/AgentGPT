## 2025-02-18 - Static RegExp caching & Fast-Path Short-Circuiting
**Learning:** Re-creating `RegExp` instances inside hot utility functions allocations overhead and unnecessarily executes regex evaluation before simple string checks.
**Action:** Statically cache compiled `RegExp` objects outside functions and short-circuit empty string checks using `value.length === 0` first.
