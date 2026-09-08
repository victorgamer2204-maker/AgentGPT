// Statically declare the RegExp to avoid instantiating a new RegExp on every function call
const WHITESPACE_REGEX =
  /^[\s\f\n\r\t\u1680\u180e\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000\ufeff\x09\x0a\x0b\x0c\x0d\x20\xa0]+$/;

export function isEmptyOrBlank(value: string) {
  // Fast path for empty strings
  if (value.length === 0) {
    return true;
  }

  // Fast path for non-whitespace ASCII printable characters (0x21 '!' to 0x7E '~') at start of string
  const firstChar = value.charCodeAt(0);
  if (firstChar > 0x20 && firstChar < 0x7f) {
    return false;
  }

  return WHITESPACE_REGEX.test(value);
}
