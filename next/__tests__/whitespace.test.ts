import { isEmptyOrBlank } from "../src/utils/whitespace";

describe("isEmptyOrBlank", () => {
  describe("WhiteSpace and empty string should return true", () => {
    test("Empty string should return true", () => {
      const emptyString = "";
      expect(isEmptyOrBlank(emptyString)).toBe(true);
    });

    test("WhiteSpace string should return true", () => {
      const whiteSpaceString = "    ";
      expect(isEmptyOrBlank(whiteSpaceString)).toBe(true);
    });

    test("NewLine and tab string should return true", () => {
      const newLineString = "\n\n\t\r";
      expect(isEmptyOrBlank(newLineString)).toBe(true);
    });

    test("Unicode whitespace should return true", () => {
      expect(isEmptyOrBlank("\u1680")).toBe(true);
      expect(isEmptyOrBlank("\u180e")).toBe(true);
      expect(isEmptyOrBlank("\u3000")).toBe(true);
      expect(isEmptyOrBlank("\ufeff")).toBe(true);
    });
  });

  describe("Non-empty non-whitespace string should return false", () => {
    test("Standard ASCII printable characters should return false", () => {
      expect(isEmptyOrBlank("a")).toBe(false);
      expect(isEmptyOrBlank("Hello World")).toBe(false);
      expect(isEmptyOrBlank("123")).toBe(false);
      expect(isEmptyOrBlank("!@#$%^&*()")).toBe(false);
    });

    test("String with leading/trailing spaces should return false", () => {
      expect(isEmptyOrBlank("   hello   ")).toBe(false);
      expect(isEmptyOrBlank("\n\ttest\n")).toBe(false);
    });
  });
});
