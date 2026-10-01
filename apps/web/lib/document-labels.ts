const DOCUMENT_YEARS: Record<string, number> = {
  vnu_qd_3079_2010: 2010,
  vnu_qd_5115_2014: 2014,
  vnu_qd_3626_2022: 2022,
};

export function documentDisplayName(documentId: string, documentNumber: string): string {
  const year = DOCUMENT_YEARS[documentId];
  if (!year) return documentNumber;
  if (documentNumber.includes(String(year))) return `Quy chế ${documentNumber}`;
  return `Quy chế ${documentNumber} (${year})`;
}
