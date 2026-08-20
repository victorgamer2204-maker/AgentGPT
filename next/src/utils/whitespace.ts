/**
 * Statically cached regex to avoid re-compiling RegExp on every function call.
 */
const WHITE_SPACE_REGEX =
  /^[\s\f\n\r\t\u1680\u180e\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000\ufeff\x09\x0a\x0b\x0c\x0d\x20\xa0]+$/;

/**
 * Checks if a string is empty or contains only whitespace characters.
 *
 * Performance optimization:
 * - Immediate return for empty strings (length === 0).
 * - Fast-path check for standard non-whitespace ASCII characters (charCodeAt > 32 and < 127)
 *   to bypass expensive regex evaluation for normal user inputs.
 * - Statically cached RegExp instance to avoid instantiation overhead.
 */
export function isEmptyOrBlank(value: string): boolean {
  if (value.length === 0) {
    return true;
  }

  // Fast path: if the first character is standard non-whitespace ASCII, it cannot be empty/blank.
  const firstCode = value.charCodeAt(0);
  if (firstCode > 32 && firstCode < 127) {
    return false;
  }

  return WHITE_SPACE_REGEX.test(value);
}
