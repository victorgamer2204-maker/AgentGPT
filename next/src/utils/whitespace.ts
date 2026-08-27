// Bolt Optimization: Cache the RegExp statically to prevent re-creation/compilation on every call,
// and add a fast path for empty strings and standard printable non-whitespace ASCII strings.
const WHITESPACE_REGEX = /^[\s\f\n\r\t\u1680\u180e\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000\ufeff\x09\x0a\x0b\x0c\x0d\x20\xa0]+$/;

export function isEmptyOrBlank(value: string) {
  if (value.length === 0) return true;
  // Fast path: if the first character is a standard printable ASCII character (non-whitespace), it cannot be blank
  const firstChar = value.charCodeAt(0);
  if (firstChar > 32 && firstChar <= 126) return false;
  return WHITESPACE_REGEX.test(value);
}
