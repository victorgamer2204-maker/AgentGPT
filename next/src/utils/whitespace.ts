/**
 * Cached regular expression matching all whitespace characters (ASCII and Unicode).
 * Module-scoped to avoid re-instantiating and re-compiling the RegExp on every call.
 */
const WHITESPACE_REGEX =
  /^[\s\f\n\r\t\u1680\u180e\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000\ufeff\x09\x0a\x0b\x0c\x0d\x20\xa0]+$/;

/**
 * Checks whether a string is empty or contains only whitespace characters.
 *
 * Performance optimizations:
 * 1. Early O(1) return for empty strings (value.length === 0).
 * 2. Fast-path check using charCodeAt for printable non-whitespace ASCII characters (33-126)
 *    to bypass regex matching entirely on hot paths (e.g. input validation on keystrokes).
 * 3. Static cached RegExp to prevent regex compilation and object allocation on every invocation.
 */
export function isEmptyOrBlank(value: string): boolean {
  if (value.length === 0) {
    return true;
  }

  // Fast path for non-whitespace ASCII printable characters (33 '!' to 126 '~')
  const firstCode = value.charCodeAt(0);
  if (firstCode > 32 && firstCode < 127) {
    return false;
  }

  return WHITESPACE_REGEX.test(value);
}
