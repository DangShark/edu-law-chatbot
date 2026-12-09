import type { Citation } from "./client";
import { splitMath } from "./math";

/**
 * A small, safe reading of the Markdown an answer model writes: paragraphs, line breaks, headings, bullet and
 * numbered lists, **bold** and formulas. Nothing becomes HTML except a formula, which KaTeX draws with `trust` off
 * (lib/math.ts): the rest is plain data that React renders as text, so a model cannot inject markup. Citation markers such as [E3] become references only when the API returned that
 * citation; any other marker stays literal text, so the UI never links a claim to a source it was not given.
 */
export type Inline =
  | { kind: "text"; text: string }
  | { kind: "strong"; children: Inline[] }
  | { kind: "reference"; evidenceId: string }
  | { kind: "math"; tex: string; display: boolean }
  | { kind: "break" };

export type Block =
  | { kind: "paragraph"; content: Inline[] }
  | { kind: "heading"; content: Inline[] }
  | { kind: "list"; ordered: boolean; start: number; items: Inline[][] };

const MARKER = /\[(E\d+)\]/g;
const HEADING = /^#{1,6}(?:\s+(.*))?$/;
const BULLET = /^[-*•+]\s+(.*)$/;
const NUMBERED = /^(\d{1,3})[.)]\s+(.*)$/;
const BOLD = /\*\*(?=\S)([\s\S]*?\S)\*\*/g;

/** Formulas first (a formula is never searched for markers), then citation markers in the text around them. */
function references(text: string, known: Set<string>): Inline[] {
  return splitMath(text).flatMap((part): Inline[] => (part.kind === "math" ? [part] : markers(part.text, known)));
}

function markers(text: string, known: Set<string>): Inline[] {
  const out: Inline[] = [];
  let cursor = 0;
  for (const match of text.matchAll(MARKER)) {
    if (!known.has(match[1])) continue;
    if (match.index > cursor) out.push({ kind: "text", text: text.slice(cursor, match.index) });
    out.push({ kind: "reference", evidenceId: match[1] });
    cursor = match.index + match[0].length;
  }
  if (cursor < text.length) out.push({ kind: "text", text: text.slice(cursor) });
  return out;
}

/** Inline content of one line: bold spans first, then citation markers inside and outside them. */
export function parseInline(text: string, known: Set<string>): Inline[] {
  const out: Inline[] = [];
  let cursor = 0;
  for (const match of text.matchAll(BOLD)) {
    out.push(...references(text.slice(cursor, match.index), known));
    out.push({ kind: "strong", children: references(match[1], known) });
    cursor = match.index + match[0].length;
  }
  out.push(...references(text.slice(cursor), known));
  return out;
}

function joinLines(lines: string[], known: Set<string>): Inline[] {
  const out: Inline[] = [];
  lines.forEach((line, index) => {
    if (index > 0) out.push({ kind: "break" });
    out.push(...parseInline(line, known));
  });
  return out;
}

// A display formula may span lines; LaTeX reads a line break in it as a space, so it is joined onto one line.
const DISPLAY_MATH = /\$\$[\s\S]+?\$\$|\\\[[\s\S]+?\\\]/g;

export function parseRichText(answer: string, citations: Citation[]): Block[] {
  const known = new Set(citations.map((citation) => citation.evidenceId));
  const blocks: Block[] = [];
  let paragraph: string[] = [];
  let list: { ordered: boolean; start: number; items: string[][] } | null = null;

  const flushParagraph = () => {
    if (paragraph.length) blocks.push({ kind: "paragraph", content: joinLines(paragraph, known) });
    paragraph = [];
  };
  const flushList = () => {
    if (list) {
      blocks.push({
        kind: "list", ordered: list.ordered, start: list.start,
        items: list.items.map((lines) => joinLines(lines, known)),
      });
    }
    list = null;
  };

  const text = answer.replace(/\r\n/g, "\n").replace(DISPLAY_MATH, (formula) => formula.replace(/\s*\n\s*/g, " "));
  for (const raw of text.split("\n")) {
    const line = raw.trim();
    if (!line) {
      flushParagraph();
      flushList();
      continue;
    }
    const heading = HEADING.exec(line);
    if (heading) {
      flushParagraph();
      flushList();
      const title = (heading[1] ?? "").trim();
      if (title) blocks.push({ kind: "heading", content: parseInline(title, known) });
      continue;
    }
    const bullet = BULLET.exec(line);
    const numbered = bullet ? null : NUMBERED.exec(line);
    const itemText = bullet?.[1] ?? numbered?.[2];
    if (itemText !== undefined) {
      const ordered = Boolean(numbered);
      flushParagraph();
      if (!list || list.ordered !== ordered) {
        flushList();
        list = { ordered, start: numbered ? Number(numbered[1]) : 1, items: [] };
      }
      list.items.push([itemText]);
      continue;
    }
    if (list && /^\s/.test(raw)) {
      // An indented line continues the current list item.
      list.items[list.items.length - 1].push(line);
      continue;
    }
    flushList();
    paragraph.push(line);
  }
  flushParagraph();
  flushList();
  return blocks;
}
