# Bolt's Journal

## 2025-05-24 - Module-Scoped RegExp Instantiation
**Learning:** In Next.js utility functions (like `isEmptyOrBlank`), reinstantiating `RegExp` objects inside function executions causes unnecessary garbage collection pressure and regex recompilation overhead.
**Action:** Always declare static `RegExp` patterns at the module scope or top-level outside function definitions, and prioritize short-circuit checks (like `value === ""`) before executing regex tests.
