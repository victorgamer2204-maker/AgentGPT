// Module-scoped regex instance to avoid re-compilation on every call
const WHITESPACE_REGEX =
  /^[\s\f\n\r\t\u1680\u180e\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000\ufeff\x09\x0a\x0b\x0c\x0d\x20\xa0]+$/;

/**
 * Checks if a given string is empty or contains only whitespace characters.
 *
 * Performance optimizations:
 * 1. Early return for empty string.
 * 2. Fast path for standard ASCII non-whitespace first/last characters using charCodeAt,
 *    bypassing expensive RegExp execution for typical user inputs.
 * 3. Module-scoped RegExp object preventing redundant regex compilation.
 */
export function isEmptyOrBlank(value: string) {
  if (value.length === 0) return true;

  // Fast-path: Check if the first or last character is printable ASCII non-whitespace (char code 33-126)
  const first = value.charCodeAt(0);
  if (first > 32 && first <= 126) return false;

  const last = value.charCodeAt(value.length - 1);
  if (last > 32 && last <= 126) return false;

  return WHITESPACE_REGEX.test(value);
}
