import katex from "katex";

/**
 * Formulas in the answers and in the source excerpts (F68). The PDF conversion writes the regulations'
 * formulas in LaTeX, and the answer model is asked to copy them inside $...$. KaTeX draws them with `trust`
 * off, so commands that could carry markup or links (\href, \url, \html…) are never rendered as such, and
 * every other character is escaped by KaTeX itself.
 */
export type MathPart =
  | { kind: "text"; text: string }
  | { kind: "math"; tex: string; display: boolean };

// $$…$$ and \[…\] are display formulas; \(…\) and $…$ inline. A single $ opens only before a non-space and
// closes only after a non-space not followed by a digit (the Pandoc rule), so "5$ và 6$" stays text.
const MATH = /\$\$([\s\S]+?)\$\$|\\\[([\s\S]+?)\\\]|\\\(([\s\S]+?)\\\)|\$(?!\s)([^$\n]*?[^\s$])\$(?!\d)/g;

/**
 * A JSON writer that forgot to double a backslash turns "\frac" into a form feed and "rac", "\beta" into a
 * backspace and "eta", "\times" into a tab and "imes". Inside a formula those characters cannot be meant, so
 * they are read back as commands. A line break is left alone: a display formula may span lines.
 */
export function repairTex(tex: string): string {
  return lostBackslashes(tex).replace(/\t(?=[a-zA-Z])/g, "\\t");
}

/** Form feed and backspace mean nothing in prose either; read back first, or "$\frac" would open no formula. */
function lostBackslashes(text: string): string {
  return text.replace(/\f/g, "\\f").replace(/\x08/g, "\\b");
}

export function splitMath(raw: string): MathPart[] {
  const text = lostBackslashes(raw);
  const parts: MathPart[] = [];
  let cursor = 0;
  for (const match of text.matchAll(MATH)) {
    const [whole, displayDollars, displayBrackets, inlineParens, inlineDollar] = match;
    const tex = (displayDollars ?? displayBrackets ?? inlineParens ?? inlineDollar ?? "").trim();
    if (!tex) continue;
    if (match.index > cursor) parts.push({ kind: "text", text: text.slice(cursor, match.index) });
    parts.push({ kind: "math", tex: repairTex(tex), display: displayDollars !== undefined || displayBrackets !== undefined });
    cursor = match.index + whole.length;
  }
  if (cursor < text.length) parts.push({ kind: "text", text: text.slice(cursor) });
  return parts;
}

/** KaTeX markup of one formula; a formula KaTeX cannot read is shown as its source, never as an error. */
export function renderTex(tex: string, display: boolean): string {
  return katex.renderToString(tex, {
    displayMode: display,
    throwOnError: false,
    trust: false,
    strict: "ignore",
    output: "htmlAndMathml",
  });
}
