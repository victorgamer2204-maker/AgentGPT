## 2025-02-23 - Static RegExp Caching in Hot String Validation
**Learning:** In Next.js string utility functions called during input validation or rendering loops (such as `isEmptyOrBlank`), re-instantiating `RegExp` inside helper functions causes unnecessary allocation overhead on every check.
**Action:** Statically cache non-global `RegExp` instances at module level and add fast-path checks (such as `value.length === 0`) before executing regex tests.
