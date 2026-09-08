# Bolt's Journal - Critical Learnings

## 2024-05-18 - Static Regex Compilation and Fast Path Range Guarding
**Learning:** Re-creating `RegExp` instances inside helper functions invoked frequently (such as string whitespace checks on user inputs or stream tokens) incurs significant object allocation and compilation overhead. Hoisting to a static module-scoped `RegExp` improves performance. Furthermore, when adding fast-path character code comparisons (`charCodeAt(0)`), ensure character ranges are strictly bounded to ASCII printable range (`0x21` to `0x7E`); otherwise, Unicode whitespace characters above ASCII (e.g., `\u2000` or `\u3000`) will incorrectly trigger early non-whitespace returns.
**Action:** Always hoist regular expression definitions out of function scopes if they don't depend on local variable closures, and strictly bound ASCII character code guards (`firstChar > 0x20 && firstChar < 0x7f`) when checking hot paths.
