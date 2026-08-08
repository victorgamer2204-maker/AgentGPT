// Caching the compiled RegExp literal at the module scope level prevents compiling and instantiating
// the regular expression object on every call to `isEmptyOrBlank`. This is especially beneficial
// when called repeatedly in component render cycles (such as input validation on keypresses).
const WHITE_SPACE_REGEX = /^[\s\f\n\r\t\u1680\u180e\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000\ufeff\x09\x0a\x0b\x0c\x0d\x20\xa0]+$/;

export function isEmptyOrBlank(value: string) {
  return WHITE_SPACE_REGEX.test(value) || value === '';
}
