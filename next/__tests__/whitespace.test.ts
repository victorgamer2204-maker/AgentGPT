import { isEmptyOrBlank } from "../src/utils/whitespace";

describe("WhiteSpace and empty string should return true", () => {
  test("Empty string should return true", () => {
    const emptyString = "";
    expect(isEmptyOrBlank(emptyString)).toEqual(true);
  })
  test("WhiteSpace string should return true", () => {
    const whiteSpaceString = "    ";
    expect(isEmptyOrBlank(whiteSpaceString)).toEqual(true);
  })
  test("NewLine should return true", () => {
    const newLineString = "\n\n";
    expect(isEmptyOrBlank(newLineString)).toEqual(true);
  })
  test("Unicode whitespace string should return true", () => {
    const unicodeWhitespaceString = "\u2000\u3000";
    expect(isEmptyOrBlank(unicodeWhitespaceString)).toEqual(true);
  })
  test("ASCII non-whitespace string should return false", () => {
    const textString = "hello";
    expect(isEmptyOrBlank(textString)).toEqual(false);
  })
})
