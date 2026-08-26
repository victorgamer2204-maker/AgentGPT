## 2025-02-26 - Static RegExp & CharCode Fast-Path for String Utility
**Learning:** Instantiating `RegExp` inside hot utility functions like `isEmptyOrBlank` recreates regex instances on every call. Combining a module-level static RegExp cache with `charCodeAt` checks for ASCII non-space printable characters (`32 < charCode < 127`) yields ~50% faster string validation.
**Action:** Always cache RegExp instances at module scope and use direct `charCodeAt` range checks for fast-path validation before falling back to regex.
