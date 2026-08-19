## 2025-02-19 - Avoid Recompiling RegExp on Hot Paths in Helper Functions

**Learning:** Recompiling a complex RegExp inside helper functions on every call introduces unnecessary object instantiation overhead and CPU overhead during string validation on hot UI input paths.
**Action:** Always cache RegExp objects statically at module/file scope and provide fast-path length/character checks where applicable.
