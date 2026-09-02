// Caching compiled RegExp at module scope avoids repeated instantiations on hot paths.
const WHITE_SPACE_REGEX =
  /^[\s\f\n\r\t\u1680\u180e\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000\ufeff\x09\x0a\x0b\x0c\x0d\x20\xa0]+$/;

/**
 * Checks whether a string is empty or contains only whitespace characters.
 *
 * Optimization:
 * - Uses an early return fast-path (`value.length === 0`) to bypass RegExp matching for empty strings.
 * - Reuses statically cached `WHITE_SPACE_REGEX` to avoid allocating new `RegExp` objects per invocation.
 */
export function isEmptyOrBlank(value: string) {
  if (value.length === 0) {
    return true;
  }
  return WHITE_SPACE_REGEX.test(value);
}
