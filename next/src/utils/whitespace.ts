// Static RegExp cached at module level to avoid instantiation on every function call
const WHITE_SPACE_REGEX =
  /^[\s\f\n\r\t\u1680\u180e\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000\ufeff\x09\x0a\x0b\x0c\x0d\x20\xa0]+$/;

/**
 * Checks if a string is empty or contains only whitespace characters.
 *
 * Performance optimizations:
 * 1. Fast-path check for zero-length strings (`value.length === 0`).
 * 2. Fast-path checks using `charCodeAt` for ASCII printable non-space characters
 *    (code > 32 and < 127) at the start or end of the string to bypass RegExp matching entirely.
 * 3. Module-scoped regex compilation avoid recreating RegExp instances on hot code paths.
 */
export function isEmptyOrBlank(value: string) {
  if (value.length === 0) return true;

  // Fast-path: If first character is an ASCII printable character other than space (32)
  const firstCode = value.charCodeAt(0);
  if (firstCode > 32 && firstCode < 127) return false;

  // Fast-path: If last character is an ASCII printable character other than space (32)
  const lastCode = value.charCodeAt(value.length - 1);
  if (lastCode > 32 && lastCode < 127) return false;

  return WHITE_SPACE_REGEX.test(value);
}
