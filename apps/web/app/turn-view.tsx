"use client";

import { Ref, useEffect, useState } from "react";
import { numberCitations, parseAnswerParagraphs } from "@/lib/answer-text";
import { Citation, QuestionContext, Trace, WorkflowResponse } from "@/lib/client";
import { citationProvision, documentDisplayName, documentYear } from "@/lib/document-labels";
import { ErrorDisplay, responseErrorDisplay } from "@/lib/error-display";
import { TraceDetails } from "./trace-details";

export type Turn = {
  id: number;
  question: string;
  context: QuestionContext;
  phase: "PENDING" | "DONE" | "FAILED" | "CANCELLED";
  response?: WorkflowResponse;
  failure?: ErrorDisplay;
};

type TurnActions = {
  activeCitation: Citation | null;
  busy: boolean;
  onOpenSource: (citation: Citation, number: number) => void;
  onEdit: (turn: Turn) => void;
  onRetry: (turn: Turn) => void;
};

function contextLabel(context: QuestionContext): string {
  const parts: string[] = [];
  if (context.documentId) parts.push(`Quy chế ${documentYear(context.documentId) ?? context.documentId}`);
  if (context.admissionYear) parts.push(`Năm tuyển sinh ${context.admissionYear}`);
  return parts.join(" · ");
}

function Waiting() {
  const [seconds, setSeconds] = useState(0);
  useEffect(() => {
    const startedAt = Date.now();
    const timer = setInterval(() => setSeconds(Math.floor((Date.now() - startedAt) / 1000)), 1000);
    return () => clearInterval(timer);
  }, []);
  const clock = `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;
  return (
    <div className="waiting">
      <span className="spinner" aria-hidden="true" />
      <div>
        <p>Đang tra cứu trong ba quy chế… <span className="clock" role="timer" aria-live="off">{clock}</span></p>
        <small>Thường mất từ nửa phút đến vài phút, tùy độ phức tạp của câu hỏi.</small>
      </div>
    </div>
  );
}

function verificationStatus(trace: Trace, route: string) {
  const label = route === "HYBRID_RAG" ? "Hybrid" : "Hierarchical";
  if (trace.finalVerification === "PASS") return { tone: "verified", text: `Đã kiểm tra nguồn · ${label}` };
  if (trace.finalVerification === "FAIL") return { tone: "unverified", text: `Chưa kiểm chứng được · ${label}` };
  return { tone: "neutral", text: `Có trích dẫn nguồn · ${label}` };
}

function GroundedAnswer({ response, activeCitation, onOpenSource }: {
  response: Extract<WorkflowResponse, { type: "ANSWER" }>;
} & Pick<TurnActions, "activeCitation" | "onOpenSource">) {
  const numbered = numberCitations(response.answer, response.citations);
  const status = verificationStatus(response.trace, response.route);
  function openReference(evidenceId: string) {
    const target = numbered.find((item) => item.citation.evidenceId === evidenceId);
    if (target) onOpenSource(target.citation, target.number);
  }
  return (
    <>
      <p className={`status status-${status.tone}`}>{status.text}</p>
      {status.tone === "unverified" && (
        <p className="notice notice-warning">
          Bộ kiểm chứng chưa xác nhận được câu trả lời này. Hãy đọc kỹ các căn cứ bên dưới trước khi sử dụng.
        </p>
      )}
      <div className="answer-text">
        {parseAnswerParagraphs(response.answer, response.citations).map((segments, paragraph) => (
          <p key={paragraph}>
            {segments.map((segment, index) => {
              if (segment.kind === "text") return <span key={index}>{segment.text}</span>;
              const number = numbered.find((item) => item.citation.evidenceId === segment.evidenceId)?.number;
              return (
                <button key={index} type="button" className="ref" aria-label={`Mở căn cứ số ${number}`} onClick={() => openReference(segment.evidenceId)}>
                  {number}
                </button>
              );
            })}
          </p>
        ))}
      </div>
      <div className="citations">
        <h3>Căn cứ</h3>
        {numbered.map(({ number, citation }) => (
          <button
            type="button"
            key={`${citation.evidenceId}-${citation.nodeId}`}
            className="citation-card"
            aria-current={citation === activeCitation ? "true" : undefined}
            onClick={() => onOpenSource(citation, number)}
          >
            <span className="ref-badge">{number}</span>
            <span className="citation-body">
              <strong>{citationProvision(citation.hierarchyPath, citation.documentNumber)}</strong>
              <small>{documentDisplayName(citation.documentId, citation.documentNumber)}</small>
            </span>
            <span className="citation-page">tr. {citation.canonicalPage}</span>
          </button>
        ))}
      </div>
    </>
  );
}

function FailureNotice({ display, turn, actions }: { display: ErrorDisplay; turn: Turn; actions: TurnActions }) {
  return (
    <>
      <p className="status status-error">{display.title}</p>
      <p className="response-text" role="alert">{display.text}</p>
      <div className="turn-actions">
        <button type="button" className="text-button" disabled={actions.busy} onClick={() => actions.onRetry(turn)}>Thử lại</button>
      </div>
      <details className="trace error-detail">
        <summary>Chi tiết kỹ thuật</summary>
        <p className="error-code">{display.detail}</p>
      </details>
    </>
  );
}

function ResponseBody({ turn, response, actions }: { turn: Turn; response: WorkflowResponse; actions: TurnActions }) {
  const editButton = <button type="button" className="text-button" onClick={() => actions.onEdit(turn)}>Sửa câu hỏi</button>;
  switch (response.type) {
    case "ANSWER":
      return <GroundedAnswer response={response} activeCitation={actions.activeCitation} onOpenSource={actions.onOpenSource} />;
    case "CLARIFICATION":
      return (
        <>
          <p className="status status-info">Cần làm rõ</p>
          <h3 className="response-title">{response.question}</h3>
          {response.missingFacts?.length ? <p>Dữ kiện cần bổ sung: {response.missingFacts.map((fact) => fact.name).join(", ")}</p> : null}
          <div className="turn-actions">{editButton}</div>
        </>
      );
    case "ABSTENTION":
      return (
        <>
          <p className="status status-unverified">Chưa đủ căn cứ để kết luận</p>
          <p className="response-text">{response.reason}</p>
          <div className="turn-actions">{editButton}</div>
        </>
      );
    case "GENERAL_ANSWER":
      return (
        <>
          <p className="status status-neutral">Ngoài phạm vi hỗ trợ</p>
          <p className="response-text">{response.answer}</p>
          <p className="notice">{response.notice}</p>
        </>
      );
    case "ERROR":
      return <FailureNotice display={responseErrorDisplay(response.code)} turn={turn} actions={actions} />;
  }
}

export function TurnView({ turn, turnRef, actions }: { turn: Turn; turnRef?: Ref<HTMLElement>; actions: TurnActions }) {
  const context = contextLabel(turn.context);
  return (
    <article className="turn" ref={turnRef}>
      <div className="question">
        <p>{turn.question}</p>
        {context && <small>{context}</small>}
      </div>
      <div className="response">
        {turn.phase === "PENDING" && <Waiting />}
        {turn.phase === "FAILED" && turn.failure && <FailureNotice display={turn.failure} turn={turn} actions={actions} />}
        {turn.phase === "CANCELLED" && (
          <>
            <p className="response-text muted">Đã dừng câu hỏi này.</p>
            <div className="turn-actions">
              <button type="button" className="text-button" onClick={() => actions.onEdit(turn)}>Sửa câu hỏi</button>
            </div>
          </>
        )}
        {turn.response && <ResponseBody turn={turn} response={turn.response} actions={actions} />}
        {turn.response && <TraceDetails response={turn.response} />}
      </div>
    </article>
  );
}
