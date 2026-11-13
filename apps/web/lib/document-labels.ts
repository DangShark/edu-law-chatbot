export const LOCKED_DOCUMENTS = [
  { id: "vnu_qd_3079_2010", number: "3079/QĐ-ĐHQGHN", year: 2010 },
  { id: "vnu_qd_5115_2014", number: "5115/QĐ-ĐHQGHN", year: 2014 },
  { id: "vnu_qd_3626_2022", number: "3626/QĐ-ĐHQGHN", year: 2022 },
] as const;

const DOCUMENT_YEARS: Record<string, number> = Object.fromEntries(
  LOCKED_DOCUMENTS.map((document) => [document.id, document.year]),
);

export function documentYear(documentId: string): number | undefined {
  return DOCUMENT_YEARS[documentId];
}

/**
 * Short provision label for a citation, e.g. "Điều 17, Khoản 2". Wording comes
 * only from the source path; nothing is reordered or inferred.
 */
export function citationProvision(hierarchyPath: string[], documentNumber: string): string {
  const parts = hierarchyPath.filter((part) => part !== documentNumber && part !== "Quy chế đính kèm");
  const article = parts.findIndex((part) => part.startsWith("Điều"));
  const provision = article === -1 ? parts : parts.slice(article);
  return provision.join(", ") || documentNumber;
}

export function documentDisplayName(documentId: string, documentNumber: string): string {
  const year = DOCUMENT_YEARS[documentId];
  if (!year) return documentNumber;
  if (documentNumber.includes(String(year))) return `Quy chế ${documentNumber}`;
  return `Quy chế ${documentNumber} (${year})`;
}
