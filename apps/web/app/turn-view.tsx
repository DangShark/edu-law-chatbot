"use client";

import { Ref, useState } from "react";
import { numberCitations } from "@/lib/answer-text";
import { Citation, QuestionContext, Trace, WorkflowResponse } from "@/lib/client";
import type { Turn } from "@/lib/conversations";
import { citationProvision, documentDisplayName, documentYear } from "@/lib/document-labels";
import { ErrorDisplay, responseErrorDisplay } from "@/lib/error-display";
import { Block, Inline, parseRichText } from "@/lib/rich-text";
import { BranchIcon, ClockIcon, UserIcon } from "./icons";
import { Logo } from "./logo";
import { TraceDetails } from "./trace-details";

export type { Turn } from "@/lib/conversations";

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

function formatSeconds(ms: number): string {
  return `${(ms / 1000).toFixed(1).replace(".", ",")} giây`;
}

function Waiting() {
  return (
    <div className="waiting">
      <span className="spinner" aria-hidden="true" />
      <div>
        <p>Đang tra cứu trong ba quy chế…</p>
        <small>Thường mất từ nửa phút đến vài phút, tùy độ phức tạp của câu hỏi.</small>
      </div>
    </div>
  );
}

const BRANCH_LABEL: Record<string, string> = { HYBRID_RAG: "Hybrid", HIERARCHICAL_RAG: "Hierarchical" };

function verificationStatus(trace: Trace, route: string) {
  const label = BRANCH_LABEL[route] ?? route;
  if (trace.finalVerification === "PASS") return { tone: "verified", text: `Đã kiểm tra nguồn · ${label}` };
  if (trace.finalVerification === "FAIL") return { tone: "unverified", text: `Chưa kiểm chứng được · ${label}` };
  return { tone: "neutral", text: `Có trích dẫn nguồn · ${label}` };
}

type ReferenceProps = {
  numberOf: (evidenceId: string) => number | undefined;
  highlighted: string | null;
  onHighlight: (evidenceId: string | null) => void;
  onOpen: (evidenceId: string) => void;
};

function InlineView({ content, refs }: { content: Inline[]; refs: ReferenceProps }) {
  return (
    <>
      {content.map((part, index) => {
        if (part.kind === "text") return <span key={index}>{part.text}</span>;
        if (part.kind === "break") return <br key={index} />;
        if (part.kind === "strong") return <strong key={index}><InlineView content={part.children} refs={refs} /></strong>;
        const number = refs.numberOf(part.evidenceId);
        return (
          <button
            key={index}
            type="button"
            className={`ref${refs.highlighted === part.evidenceId ? " is-linked" : ""}`}
            aria-label={`Mở căn cứ số ${number}`}
            onMouseEnter={() => refs.onHighlight(part.evidenceId)}
            onMouseLeave={() => refs.onHighlight(null)}
            onFocus={() => refs.onHighlight(part.evidenceId)}
            onBlur={() => refs.onHighlight(null)}
            onClick={() => refs.onOpen(part.evidenceId)}
          >
            {number}
          </button>
        );
      })}
    </>
  );
}

function BlockView({ block, refs }: { block: Block; refs: ReferenceProps }) {
  if (block.kind === "heading") return <h4 className="answer-heading"><InlineView content={block.content} refs={refs} /></h4>;
  if (block.kind === "paragraph") return <p><InlineView content={block.content} refs={refs} /></p>;
  const items = block.items.map((item, index) => <li key={index}><InlineView content={item} refs={refs} /></li>);
  return block.ordered ? <ol start={block.start}>{items}</ol> : <ul>{items}</ul>;
}

function GroundedAnswer({ response, activeCitation, onOpenSource }: {
  response: Extract<WorkflowResponse, { type: "ANSWER" }>;
} & Pick<TurnActions, "activeCitation" | "onOpenSource">) {
  const [highlighted, setHighlighted] = useState<string | null>(null);
  const numbered = numberCitations(response.answer, response.citations);
  const status = verificationStatus(response.trace, response.route);
  const refs: ReferenceProps = {
    numberOf: (evidenceId) => numbered.find((item) => item.citation.evidenceId === evidenceId)?.number,
    highlighted,
    onHighlight: setHighlighted,
    onOpen: (evidenceId) => {
      const target = numbered.find((item) => item.citation.evidenceId === evidenceId);
      if (target) onOpenSource(target.citation, target.number);
    },
  };
  return (
    <>
      <p className={`status status-${status.tone}`}>{status.text}</p>
      {status.tone === "unverified" && (
        <p className="notice notice-warning">
          Bộ kiểm chứng chưa xác nhận được câu trả lời này. Hãy đọc kỹ các căn cứ bên dưới trước khi sử dụng.
        </p>
      )}
      <div className="answer-text">
        {parseRichText(response.answer, response.citations).map((block, index) => <BlockView key={index} block={block} refs={refs} />)}
      </div>
      <div className="citations">
        <h3>Căn cứ ({new Set(numbered.map((item) => item.number)).size})</h3>
        {numbered.map(({ number, citation }) => (
          <button
            type="button"
            key={`${citation.evidenceId}-${citation.nodeId}`}
            className={`citation-card${highlighted === citation.evidenceId ? " is-linked" : ""}`}
            aria-current={citation === activeCitation ? "true" : undefined}
            onMouseEnter={() => setHighlighted(citation.evidenceId)}
            onMouseLeave={() => setHighlighted(null)}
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

/** Short facts under a finished answer; the full record stays in "Chi tiết xử lý". */
function MetaChips({ response }: { response: WorkflowResponse }) {
  const route = response.trace.routeDecision?.route ?? ("route" in response ? response.route : undefined);
  const branch = route ? BRANCH_LABEL[route] : undefined;
  const totalMs = response.trace.stageTimingsMs?.total;
  if (!branch && totalMs === undefined) return null;
  return (
    <div className="meta-chips">
      {branch && <span className="chip"><BranchIcon /> Nhánh {branch}</span>}
      {totalMs !== undefined && <span className="chip"><ClockIcon /> {formatSeconds(totalMs)}</span>}
    </div>
  );
}

export function TurnView({ turn, turnRef, actions }: { turn: Turn; turnRef?: Ref<HTMLElement>; actions: TurnActions }) {
  const context = contextLabel(turn.context);
  return (
    <article className="turn" ref={turnRef}>
      <div className="turn-row turn-row-user">
        <div className="question">
          <p>{turn.question}</p>
          {context && <small>{context}</small>}
        </div>
        <span className="avatar avatar-user" aria-hidden="true"><UserIcon /></span>
      </div>
      <div className="turn-row turn-row-bot">
        <Logo size={38} className="avatar-bot" />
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
          {turn.response && <MetaChips response={turn.response} />}
          {turn.response && <TraceDetails response={turn.response} />}
        </div>
      </div>
    </article>
  );
}
