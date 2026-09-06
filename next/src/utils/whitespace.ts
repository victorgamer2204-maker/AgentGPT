// Static cached RegExp object to avoid expensive re-creation on every validation call.
const WHITE_SPACE_REGEX =
  /^[\s\f\n\r\t\u1680\u180e\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000\ufeff\x09\x0a\x0b\x0c\x0d\x20\xa0]+$/;

/**
 * Checks if a string is empty or contains only whitespace characters.
 * Fast-paths empty string check before running cached regex test.
 */
export function isEmptyOrBlank(value: string) {
  if (value.length === 0) return true;
  return WHITE_SPACE_REGEX.test(value);
}
