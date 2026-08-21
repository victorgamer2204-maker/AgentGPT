import { isEmptyOrBlank } from "../src/utils/whitespace";

describe("WhiteSpace and empty string should return true", () => {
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
});

describe("Non-empty and non-blank strings should return false", () => {
  test("ASCII text should return false", () => {
    expect(isEmptyOrBlank("hello")).toEqual(false);
  });
  test("ASCII text with leading/trailing whitespace should return false", () => {
    expect(isEmptyOrBlank("  hello  ")).toEqual(false);
  });
  test("Unicode non-whitespace text should return false", () => {
    expect(isEmptyOrBlank("Olá mundo")).toEqual(false);
  });
});
