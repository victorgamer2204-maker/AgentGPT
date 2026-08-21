// Static RegExp cached at module initialization to avoid repeated compilation and GC overhead per invocation.
const WHITESPACE_REGEX =
  /^[\s\f\n\r\t\u1680\u180e\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000\ufeff\x09\x0a\x0b\x0c\x0d\x20\xa0]+$/;

/**
 * Checks if a string is empty or contains only whitespace characters.
 * Optimized with fast paths (length check, printable ASCII charCodeAt scan)
 * and statically cached RegExp to avoid regex re-compilation.
 */
export function isEmptyOrBlank(value: string): boolean {
  // Fast-path: Empty string is immediately true without regex testing
  if (value.length === 0) {
    return true;
  }

  // Fast-path: Quick ASCII character scan for non-whitespace characters.
  // Printable ASCII chars (33-126) bypass regex execution completely.
  for (let i = 0; i < value.length; i++) {
    const code = value.charCodeAt(i);
    if (code > 32 && code < 127) {
      return false;
    }
  }

  // Fallback to static regex for non-ASCII or multi-byte unicode whitespace check
  return WHITESPACE_REGEX.test(value);
}
