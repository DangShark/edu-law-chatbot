"use client";

import { useEffect, useRef, useState } from "react";
import { Citation, fetchSource, Source } from "@/lib/client";
import { citationProvision, documentDisplayName } from "@/lib/document-labels";
import { MathText } from "./math-text";

type SourcePanelProps = { citation: Citation; number: number; onClose: () => void };

/** Remount with a new key per citation: aborting the old fetch keeps the latest selection on screen. */
export function SourcePanel({ citation, number, onClose }: SourcePanelProps) {
  const [source, setSource] = useState<Source | null>(null);
  const [error, setError] = useState("");
  const heading = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    const pending = new AbortController();
    fetchSource(citation, pending.signal).then(
      (resolved) => {
        if (!pending.signal.aborted) setSource(resolved);
      },
      (cause: unknown) => {
        if (!pending.signal.aborted) setError(cause instanceof Error ? cause.message : "Không tải được nguồn.");
      },
    );
    return () => pending.abort();
  }, [citation]);

  useEffect(() => {
    heading.current?.focus();
    function closeOnEscape(event: KeyboardEvent) {
      if (event.key === "Escape") onClose();
    }
    window.addEventListener("keydown", closeOnEscape);
    return () => window.removeEventListener("keydown", closeOnEscape);
  }, [onClose]);

  const pageStart = source?.canonicalPageStart;
  const pageEnd = source?.canonicalPageEnd;
  return (
    <>
      <button type="button" className="source-backdrop" aria-label="Đóng đoạn nguồn" tabIndex={-1} onClick={onClose} />
      <aside className="source-panel" aria-label="Đoạn nguồn trích dẫn">
        <div className="source-head">
          <span className="ref-badge" aria-hidden="true">{number}</span>
          <span className="source-kicker">Căn cứ số {number}</span>
          <button type="button" className="icon-button" aria-label="Đóng" onClick={onClose}>
            <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M4 4l8 8M12 4l-8 8" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" /></svg>
          </button>
        </div>
        <div className="source-detail">
          <h2 ref={heading} tabIndex={-1}>{citationProvision(citation.hierarchyPath, citation.documentNumber)}</h2>
          <p className="source-document">{documentDisplayName(citation.documentId, citation.documentNumber)}</p>
          {source ? (
            <>
              <p className="source-title">{source.documentTitle}</p>
              <blockquote><MathText text={source.excerpt} /></blockquote>
              <p className="source-note">
                Bản PDF gốc · trang {pageStart}{pageEnd !== pageStart ? `–${pageEnd}` : ""}
              </p>
            </>
          ) : (
            <p className="source-loading" role={error ? "alert" : undefined}>{error || "Đang tải đoạn nguồn…"}</p>
          )}
        </div>
      </aside>
    </>
  );
}
