import type { Citation } from "./client";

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
