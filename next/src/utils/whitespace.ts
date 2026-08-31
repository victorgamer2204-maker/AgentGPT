// Bolt performance optimization: Pre-compile and statically cache the RegExp instance
// to avoid repeated RegExp creation and GC pressure on hot validation paths.
const WHITE_SPACE_REGEX =
  /^[\s\f\n\r\t\u1680\u180e\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000\ufeff\x09\x0a\x0b\x0c\x0d\x20\xa0]+$/;

export function isEmptyOrBlank(value: string) {
  // Fast path 1: Instant return for empty strings (O(1))
  if (value.length === 0) {
    return true;
  }

  // Fast path 2: Instant return for strings starting with standard non-whitespace ASCII
  // (codes 33-126, excluding non-breaking space 160) to bypass expensive regex evaluation
  const firstCharCode = value.charCodeAt(0);
  if (firstCharCode > 32 && firstCharCode !== 160 && firstCharCode < 127) {
    return false;
  }

  return WHITE_SPACE_REGEX.test(value);
}
