## 2025-02-23 - Statically Cache RegExp & Fast-Path String Trim
**Learning:** Instantiating `RegExp` objects inside hot helper functions (like `isEmptyOrBlank`) causes unnecessary RegExp compilation and allocation overhead on every call. Fast-path string length and native `trim()` checks bypass regex evaluation entirely for standard empty/whitespace strings.
**Action:** Always extract regular expressions to module-scoped constants in hot paths, and check simple string properties (`length === 0` / `trim()`) before evaluating regular expressions.
