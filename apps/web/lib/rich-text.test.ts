import { describe, expect, it } from "vitest";
import type { Citation } from "./client";
import { parseInline, parseRichText } from "./rich-text";

function citation(evidenceId: string): Citation {
  return {
    evidenceId, nodeId: `node-${evidenceId}`, documentId: "vnu_qd_3626_2022",
    documentNumber: "3626/QĐ-ĐHQGHN", hierarchyPath: ["Điều 5"], canonicalPage: 5,
  };
}

const known = new Set(["E1", "E2"]);

describe("parseInline", () => {
  it("turns known markers into references and keeps unknown ones as text", () => {
    expect(parseInline("Ý một [E1], ý hai [E9].", known)).toEqual([
      { kind: "text", text: "Ý một " },
      { kind: "reference", evidenceId: "E1" },
      { kind: "text", text: ", ý hai [E9]." },
    ]);
  });

  it("reads bold spans, including a marker inside them", () => {
    expect(parseInline("Kết luận: **được miễn [E2]** theo quy chế.", known)).toEqual([
      { kind: "text", text: "Kết luận: " },
      { kind: "strong", children: [{ kind: "text", text: "được miễn " }, { kind: "reference", evidenceId: "E2" }] },
      { kind: "text", text: " theo quy chế." },
    ]);
  });

  it("leaves a lone or unbalanced asterisk as text", () => {
    expect(parseInline("Điểm * không đổi, ** cũng vậy", known)).toEqual([
      { kind: "text", text: "Điểm * không đổi, ** cũng vậy" },
    ]);
  });

  it("never produces markup: HTML in the answer stays text", () => {
    expect(parseInline("<b>x</b><script>y</script>", known)).toEqual([
      { kind: "text", text: "<b>x</b><script>y</script>" },
    ]);
  });
});

describe("parseRichText", () => {
  it("splits paragraphs on blank lines and keeps single line breaks", () => {
    expect(parseRichText("Dòng một\nDòng hai\n\nĐoạn hai [E1]", [citation("E1")])).toEqual([
      { kind: "paragraph", content: [
        { kind: "text", text: "Dòng một" }, { kind: "break" }, { kind: "text", text: "Dòng hai" },
      ] },
      { kind: "paragraph", content: [{ kind: "text", text: "Đoạn hai " }, { kind: "reference", evidenceId: "E1" }] },
    ]);
  });

  it("drops empty paragraphs and Windows line endings", () => {
    expect(parseRichText("Ý một\r\n\r\n\n  \n\nÝ hai", [])).toHaveLength(2);
  });

  it("reads bullet and numbered lists, and keeps the first number", () => {
    const blocks = parseRichText("Điều kiện:\n- Có đơn [E1]\n* Được đồng ý\n\n3. Bước ba\n4) Bước bốn", [citation("E1")]);
    expect(blocks).toEqual([
      { kind: "paragraph", content: [{ kind: "text", text: "Điều kiện:" }] },
      { kind: "list", ordered: false, start: 1, items: [
        [{ kind: "text", text: "Có đơn " }, { kind: "reference", evidenceId: "E1" }],
        [{ kind: "text", text: "Được đồng ý" }],
      ] },
      { kind: "list", ordered: true, start: 3, items: [
        [{ kind: "text", text: "Bước ba" }],
        [{ kind: "text", text: "Bước bốn" }],
      ] },
    ]);
  });

  it("joins an indented continuation line to its list item", () => {
    expect(parseRichText("- Ý đầu\n  tiếp ý đầu\nĐoạn sau", [])).toEqual([
      { kind: "list", ordered: false, start: 1, items: [
        [{ kind: "text", text: "Ý đầu" }, { kind: "break" }, { kind: "text", text: "tiếp ý đầu" }],
      ] },
      { kind: "paragraph", content: [{ kind: "text", text: "Đoạn sau" }] },
    ]);
  });

  it("reads headings and drops an empty one", () => {
    expect(parseRichText("## Kết luận\n#\nĐược.", [])).toEqual([
      { kind: "heading", content: [{ kind: "text", text: "Kết luận" }] },
      { kind: "paragraph", content: [{ kind: "text", text: "Được." }] },
    ]);
  });

  it("does not read a decimal number or a hyphenated word as a list", () => {
    expect(parseRichText("2,5 điểm\n-5 độ", [])).toEqual([
      { kind: "paragraph", content: [
        { kind: "text", text: "2,5 điểm" }, { kind: "break" }, { kind: "text", text: "-5 độ" },
      ] },
    ]);
  });
});

describe("formulas (F68)", () => {
  it("keeps a formula whole next to its citation marker and inside bold", () => {
    expect(parseInline("Học phí $M = a \\sum_{i=1}^{k} h_j n_i$ [E1]", known)).toEqual([
      { kind: "text", text: "Học phí " },
      { kind: "math", tex: "M = a \\sum_{i=1}^{k} h_j n_i", display: false },
      { kind: "text", text: " " },
      { kind: "reference", evidenceId: "E1" },
    ]);
    expect(parseInline("**Công thức $x_i$**", known)).toEqual([
      { kind: "strong", children: [{ kind: "text", text: "Công thức " }, { kind: "math", tex: "x_i", display: false }] },
    ]);
  });

  it("joins a display formula written over several lines into one paragraph", () => {
    const blocks = parseRichText("Tính theo công thức:\n$$\nS = \\frac{a}{b}\n$$\ntrong đó a là tổng [E1]", [citation("E1")]);
    expect(blocks).toHaveLength(1);
    expect(blocks[0]).toEqual({ kind: "paragraph", content: [
      { kind: "text", text: "Tính theo công thức:" },
      { kind: "break" },
      { kind: "math", tex: "S = \\frac{a}{b}", display: true },
      { kind: "break" },
      { kind: "text", text: "trong đó a là tổng " },
      { kind: "reference", evidenceId: "E1" },
    ] });
  });
});
