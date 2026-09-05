// Bolt ⚡ Optimization: Cache the RegExp object at module scope to prevent re-creation on every invocation.
const WHITE_SPACE_REGEX =
  /^[\s\f\n\r\t\u1680\u180e\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000\ufeff\x09\x0a\x0b\x0c\x0d\x20\xa0]+$/;

export function isEmptyOrBlank(value: string) {
  // Fast path 1: Empty string is trivially empty
  if (value.length === 0) {
    return true;
  }

  // Fast path 2: If the string starts with a non-whitespace printable ASCII character, it cannot be empty or blank.
  const firstCode = value.charCodeAt(0);
  if (firstCode > 32 && firstCode < 127) {
    return false;
  }

  return WHITE_SPACE_REGEX.test(value);
}
