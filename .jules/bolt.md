# Bolt's Journal

## 2023-10-27 - [Unicode Regex Compilation Overhead on Key Strokes]
**Learning:** In React components or input handlers that validate text on every keystroke, calling functions that dynamically recreate and compile heavy Unicode-based regular expressions (like whitespace validation) leads to repeated CPU overhead and heavy garbage collection.
**Action:** Always move static/global regular expressions outside of functions and component rendering scopes to compile them exactly once during module load.
