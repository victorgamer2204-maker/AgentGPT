// Cache RegExp at module scope to avoid re-compiling/instantiating on every call
const WHITESPACE_REGEX =
  /^[\s\f\n\r\t\u1680\u180e\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000\ufeff\x09\x0a\x0b\x0c\x0d\x20\xa0]+$/;

/**
 * Checks if a given string is empty or contains only whitespace characters.
 *
 * Optimization details:
 * 1. Fast-path empty string check (`value.length === 0`).
 * 2. Fast-path ASCII non-whitespace check (`charCodeAt(0) > 32 && < 127`), avoiding Regex execution on typical string inputs.
 * 3. Module-scoped `WHITESPACE_REGEX` reuse to eliminate redundant Regex instantiation.
 */
export function isEmptyOrBlank(value: string) {
  if (value.length === 0) {
    return true;
  }

  // Fast-path: Standard printable non-whitespace ASCII characters (33 to 126)
  const firstCharCode = value.charCodeAt(0);
  if (firstCharCode > 32 && firstCharCode < 127) {
    return false;
  }

  return WHITESPACE_REGEX.test(value);
}
