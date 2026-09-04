import { isEmptyOrBlank } from "../src/utils/whitespace";

describe("WhiteSpace and empty string tests", () => {
  test("Empty string should return true", () => {
    const emptyString = "";
    expect(isEmptyOrBlank(emptyString)).toEqual(true);
  });

  test("WhiteSpace string should return true", () => {
    const whiteSpaceString = "    ";
    expect(isEmptyOrBlank(whiteSpaceString)).toEqual(true);
  });

  test("NewLine should return true", () => {
    const newLineString = "\n\n";
    expect(isEmptyOrBlank(newLineString)).toEqual(true);
  });

  test("Tab and mixed whitespace should return true", () => {
    expect(isEmptyOrBlank("\t\r\n \f")).toEqual(true);
  });

  test("Unicode whitespace should return true", () => {
    expect(isEmptyOrBlank("\u2000\u3000\ufeff")).toEqual(true);
  });

  test("Non-whitespace string should return false", () => {
    expect(isEmptyOrBlank("hello")).toEqual(false);
    expect(isEmptyOrBlank("  hello  ")).toEqual(false);
    expect(isEmptyOrBlank("a")).toEqual(false);
    expect(isEmptyOrBlank("123")).toEqual(false);
    expect(isEmptyOrBlank("!@#")).toEqual(false);
  });
});
