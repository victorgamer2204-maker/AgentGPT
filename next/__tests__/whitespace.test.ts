import { isEmptyOrBlank } from "../src/utils/whitespace";

describe("isEmptyOrBlank", () => {
  test("Empty string should return true", () => {
    expect(isEmptyOrBlank("")).toEqual(true);
  });

  test("WhiteSpace string should return true", () => {
    expect(isEmptyOrBlank("    ")).toEqual(true);
  });

  test("NewLine should return true", () => {
    expect(isEmptyOrBlank("\n\n")).toEqual(true);
  });

  test("Tab and mixed whitespace characters should return true", () => {
    expect(isEmptyOrBlank("\t \r \n \f")).toEqual(true);
  });

  test("Unicode whitespace characters should return true", () => {
    expect(isEmptyOrBlank("\u3000\u2000\u2001")).toEqual(true);
  });

  test("String with actual text should return false", () => {
    expect(isEmptyOrBlank("hello")).toEqual(false);
  });

  test("String with text surrounded by whitespace should return false", () => {
    expect(isEmptyOrBlank("  hello  ")).toEqual(false);
  });
});
