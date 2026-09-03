## 2026-03-31 - Static RegExp Instantiation on Hot Paths

**Learning:** Declaring helper functions that recreate RegExp objects on every call (e.g., `function regex() { return /.../; }`) causes unnecessary object allocations and regex re-compilation overhead during frequent validation checks.
**Action:** Always hoist RegExp declarations to module scope as static constants (`const FOO_REGEX = /.../`), and add fast-path checks (such as `value.length === 0`) to bypass regex execution whenever possible.
