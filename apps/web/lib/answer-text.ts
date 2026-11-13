import type { Citation } from "./client";

export type AnswerSegment =
  | { kind: "text"; text: string }
  | { kind: "reference"; evidenceId: string };

export type NumberedCitation = { number: number; citation: Citation };

const MARKER = /\[(E\d+)\]/g;

function evidenceOrder(answer: string, citations: Citation[]): string[] {
  const known = new Set(citations.map((citation) => citation.evidenceId));
  const order: string[] = [];
  const add = (evidenceId: string) => {
    if (known.has(evidenceId) && !order.includes(evidenceId)) order.push(evidenceId);
  };
  for (const match of answer.matchAll(MARKER)) add(match[1]);
  for (const citation of citations) add(citation.evidenceId);
  return order;
}

/**
 * Numbers citations by first appearance in the answer, so a reader sees 1, 2, 3
 * instead of gaps like E2, E7. One evidence can span several nodes; those share a number.
 */
export function numberCitations(answer: string, citations: Citation[]): NumberedCitation[] {
  const numbers = new Map(evidenceOrder(answer, citations).map((id, index) => [id, index + 1]));
  return citations
    .map((citation) => ({ number: numbers.get(citation.evidenceId) ?? 0, citation }))
    .sort((left, right) => left.number - right.number);
}

/**
 * Splits rendered answer text into paragraphs of text and citation markers.
 * A marker with no matching citation stays literal text: the UI must never link
 * a claim to a source the API did not return.
 */
export function parseAnswerParagraphs(answer: string, citations: Citation[]): AnswerSegment[][] {
  const known = new Set(citations.map((citation) => citation.evidenceId));
  return answer
    .split(/\n{2,}/)
    .map((paragraph) => paragraph.trim())
    .filter(Boolean)
    .map((paragraph) => {
      const segments: AnswerSegment[] = [];
      let text = "";
      let cursor = 0;
      for (const match of paragraph.matchAll(MARKER)) {
        if (!known.has(match[1])) continue;
        text += paragraph.slice(cursor, match.index);
        if (text) segments.push({ kind: "text", text });
        text = "";
        segments.push({ kind: "reference", evidenceId: match[1] });
        cursor = match.index + match[0].length;
      }
      text += paragraph.slice(cursor);
      if (text) segments.push({ kind: "text", text });
      return segments;
    });
}
