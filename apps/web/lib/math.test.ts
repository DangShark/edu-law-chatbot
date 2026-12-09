import { describe, expect, it } from "vitest";
import { renderTex, repairTex, splitMath } from "./math";

describe("splitMath", () => {
  it("finds inline and display formulas in the four LaTeX delimiters", () => {
    expect(splitMath("Công thức $M = a h$ và \\(x^2\\).")).toEqual([
      { kind: "text", text: "Công thức " },
      { kind: "math", tex: "M = a h", display: false },
      { kind: "text", text: " và " },
      { kind: "math", tex: "x^2", display: false },
      { kind: "text", text: "." },
    ]);
    expect(splitMath("Tính theo:\n$$\nS = \\frac{a}{b}\n$$\ntrong đó")).toEqual([
      { kind: "text", text: "Tính theo:\n" },
      { kind: "math", tex: "S = \\frac{a}{b}", display: true },
      { kind: "text", text: "\ntrong đó" },
    ]);
    expect(splitMath("\\[ x \\]")).toEqual([{ kind: "math", tex: "x", display: true }]);
  });

  it("leaves dollar signs that do not open a formula as text", () => {
    expect(splitMath("giá 5$ và 6$ mỗi tín chỉ")).toEqual([{ kind: "text", text: "giá 5$ và 6$ mỗi tín chỉ" }]);
    expect(splitMath("từ $ 5 đến $10")).toEqual([{ kind: "text", text: "từ $ 5 đến $10" }]);
    expect(splitMath("không có công thức")).toEqual([{ kind: "text", text: "không có công thức" }]);
  });

  it("reads back the commands a lost JSON backslash turned into control characters", () => {
    expect(repairTex("\frac{a}{b} \times c \x08eta")).toBe("\\frac{a}{b} \\times c \\beta");
    expect(repairTex("a\nb")).toBe("a\nb");
    expect(splitMath("$\frac{a}{b}$")).toEqual([{ kind: "math", tex: "\\frac{a}{b}", display: false }]);
  });
});

describe("renderTex", () => {
  it("draws a formula with KaTeX, sum limits and subscripts included", () => {
    const html = renderTex("M = a \\sum_{i=1}^{k} h_j n_i", true);
    expect(html).toContain("katex-display");
    // The visible part draws the sign with its limits; the source stays only in the MathML annotation.
    const visible = html.split('class="katex-html"')[1];
    expect(visible).toContain("op-limits");
    expect(visible).toContain("∑");
    expect(visible).not.toContain("\\sum");
  });

  it("never throws and never renders a link from the formula", () => {
    expect(() => renderTex("\\frac{a", false)).not.toThrow();
    const html = renderTex("\\href{javascript:alert(1)}{x}", false);
    expect(html).not.toMatch(/<a\s/);
    expect(html).not.toContain('href="javascript');
  });
});
