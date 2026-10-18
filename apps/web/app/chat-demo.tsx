"use client";

import { FormEvent, useRef, useState } from "react";
import {
  Citation,
  fetchSource,
  QuestionContext,
  Source,
  SseEvent,
  streamAnswer,
  WorkflowResponse,
} from "@/lib/client";
import { documentDisplayName } from "@/lib/document-labels";

const examples = [
  "Điểm B+ theo quy chế 2014 là bao nhiêu?",
  "So sánh điều kiện cảnh báo học vụ năm 2014 và 2022.",
  "Sinh viên khóa nào được áp dụng quy chế 2022?",
];

type UiState = "IDLE" | "PROCESSING" | "DONE" | "FAILED";

export function ChatDemo() {
  const [question, setQuestion] = useState("");
  const [documentId, setDocumentId] = useState("");
  const [admissionYear, setAdmissionYear] = useState("");
  const [state, setState] = useState<UiState>("IDLE");
  const [response, setResponse] = useState<WorkflowResponse | null>(null);
  const [streamText, setStreamText] = useState("");
  const [streamRoute, setStreamRoute] = useState("");
  const [error, setError] = useState("");
  const [selected, setSelected] = useState<Citation | null>(null);
  const [source, setSource] = useState<Source | null>(null);
  const [sourceError, setSourceError] = useState("");
  const controller = useRef<AbortController | null>(null);
  const sourceController = useRef<AbortController | null>(null);

  function onStreamEvent(event: SseEvent) {
    if (event.event === "delta" && event.data && typeof event.data === "object" && "text" in event.data) {
      setStreamText(String(event.data.text));
    }
    if (event.event === "route" && event.data && typeof event.data === "object" && "route" in event.data) {
      setStreamRoute(String(event.data.route));
    }
  }

  async function ask(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const trimmed = question.trim();
    if (!trimmed) return;
    controller.current?.abort();
    sourceController.current?.abort();
    const pending = new AbortController();
    controller.current = pending;
    const context: QuestionContext = {};
    if (documentId) context.documentId = documentId;
    if (admissionYear) context.admissionYear = Number(admissionYear);
    setResponse(null);
    setSelected(null);
    setSource(null);
    setSourceError("");
    setStreamText("");
    setStreamRoute("");
    setError("");
    setState("PROCESSING");
    try {
      const result = await streamAnswer(trimmed, context, onStreamEvent, pending.signal);
      if (!pending.signal.aborted) {
        setResponse(result);
        setState("DONE");
      }
    } catch (cause) {
      if (!pending.signal.aborted) {
        setError(cause instanceof Error ? cause.message : "Không thể xử lý yêu cầu.");
        setState("FAILED");
      }
    }
  }

  async function openSource(citation: Citation) {
    sourceController.current?.abort();
    const pending = new AbortController();
    sourceController.current = pending;
    setSelected(citation);
    setSource(null);
    setSourceError("");
    try {
      const resolved = await fetchSource(citation, pending.signal);
      if (!pending.signal.aborted) setSource(resolved);
    } catch (cause) {
      if (!pending.signal.aborted) {
        setSourceError(cause instanceof Error ? cause.message : "Không tải được nguồn.");
      }
    }
  }

  return (
    <main className="shell">
      <header className="masthead">
        <div className="brand-mark" aria-hidden="true">E<span>·</span>L</div>
        <div className="brand-copy"><span className="eyebrow">ĐHQGHN · BẢN DEMO NGHIÊN CỨU</span><h1>Edu-Law <em>Adaptive</em></h1></div>
        <div className="header-pill">Corpus khóa · 2010 / 2014 / 2022</div>
      </header>

      <div className="workspace">
        <section className="main-panel" aria-labelledby="page-heading">
          <div className="intro">
            <span className="section-index">01 / HỎI ĐÁP QUY CHẾ</span>
            <h2 id="page-heading">Hỏi một câu.<br /><span>Kiểm từng căn cứ.</span></h2>
            <p>Workflow tự chọn nhánh tra cứu, hỏi lại khi thiếu ngữ cảnh, và chỉ hiển thị trích dẫn khi có căn cứ trong ba quy chế đã khóa.</p>
          </div>

          <div className="prompt-card">
            <form onSubmit={ask}>
              <label htmlFor="question" className="field-label">CÂU HỎI CỦA BẠN</label>
              <textarea id="question" value={question} onChange={(event) => setQuestion(event.target.value)} maxLength={4000} rows={4} placeholder="Ví dụ: Điểm B+ theo quy chế 2014 là bao nhiêu?" required />
              <div className="context-fields">
                <div><label htmlFor="document">Quy chế (nếu biết)</label><select id="document" value={documentId} onChange={(event) => setDocumentId(event.target.value)}><option value="">Để hệ thống xác định</option><option value="vnu_qd_3079_2010">3079/2010</option><option value="vnu_qd_5115_2014">5115/2014</option><option value="vnu_qd_3626_2022">3626/2022</option></select></div>
                <div><label htmlFor="admission-year">Năm tuyển sinh (nếu biết)</label><input id="admission-year" type="number" min="1900" max="2200" value={admissionYear} onChange={(event) => setAdmissionYear(event.target.value)} placeholder="Ví dụ: 2022" /></div>
              </div>
              <div className="prompt-actions"><span className="quiet">Dữ liệu demo · không thay thế tư vấn chính thức</span><button type="submit" disabled={state === "PROCESSING" || !question.trim()}>{state === "PROCESSING" ? "Đang xử lý…" : "Gửi câu hỏi"}<span aria-hidden="true">↗</span></button></div>
            </form>
          </div>

          {state === "IDLE" && <div className="examples"><span className="field-label">THỬ MỘT CÂU HỎI</span><div>{examples.map((item) => <button key={item} type="button" onClick={() => setQuestion(item)}>{item}<span aria-hidden="true">↗</span></button>)}</div></div>}
          <section className="response-panel" aria-live="polite" aria-busy={state === "PROCESSING"}>
            {state === "PROCESSING" && <div className="response-placeholder"><span className="pulse" />Đang phân tích câu hỏi{streamRoute ? ` · ${streamRoute}` : ""}{streamText && <p>{streamText}</p>}</div>}
            {state === "FAILED" && <div className="result error"><span className="result-label">LỖI KẾT NỐI</span><p role="alert">{error}</p></div>}
            {response && <Result response={response} onSource={openSource} />}
          </section>
        </section>

        <aside className="side-panel" aria-label="Nguồn và quy trình">
          <div className="side-section"><span className="section-index">02 / NGUỒN TRÍCH DẪN</span>
            {!selected && <div className="empty-source"><div className="book-icon" aria-hidden="true">§</div><p>Chọn một trích dẫn trong câu trả lời để xem đoạn nguồn và trang PDF canonical.</p></div>}
            {selected && <div className="source-detail"><h3>{documentDisplayName(selected.documentId, selected.documentNumber)}</h3><p className="source-path">{selected.hierarchyPath.join(" › ")} · Trang PDF {selected.canonicalPage}</p>{source ? <><p className="source-title">{source.documentTitle}</p><blockquote>{source.excerpt}</blockquote><p className="source-note">PDF canonical · trang {source.canonicalPageStart}{source.canonicalPageEnd !== source.canonicalPageStart ? `–${source.canonicalPageEnd}` : ""}</p></> : <p role={sourceError ? "alert" : undefined}>{sourceError || "Đang tải đoạn nguồn…"}</p>}</div>}
          </div>
          <div className="side-section trace-section"><span className="section-index">03 / DẤU VẾT XỬ LÝ</span><TracePanel response={response} /></div>
          <div className="side-footer"><span className="status-dot" /> Trích dẫn được đối chiếu với node nguồn; đánh giá ngữ nghĩa vẫn phụ thuộc mô hình.</div>
        </aside>
      </div>
      <footer className="footer">EDU-LAW / ADAPTIVE TREE–GRAPH RAG <span>RESEARCH DEMO · V1</span></footer>
    </main>
  );
}

function Result({ response, onSource }: { response: WorkflowResponse; onSource: (citation: Citation) => void }) {
  if (response.type === "CLARIFICATION") return <article className="result clarification"><span className="result-label">CẦN LÀM RÕ</span><h3>{response.question}</h3>{response.missingFacts?.length ? <p>Dữ kiện cần bổ sung: {response.missingFacts.map((fact) => fact.name).join(", ")}</p> : null}<p>Bổ sung thông tin trong câu hỏi hoặc các trường ngữ cảnh phù hợp phía trên rồi gửi lại.</p></article>;
  if (response.type === "ABSTENTION") return <article className="result abstention"><span className="result-label">CHƯA ĐỦ CĂN CỨ</span><h3>Chưa thể kết luận từ corpus hiện có.</h3><p>{response.reason}</p></article>;
  if (response.type === "ERROR") return <article className="result error"><span className="result-label">HỆ THỐNG TẠM LỖI</span><h3>Chưa thể hoàn tất yêu cầu.</h3><p role="alert">{response.message}</p><small>Mã lỗi: {response.code}</small></article>;
  if (response.type === "GENERAL_ANSWER") return <article className="result general"><span className="result-label">NGOÀI PHẠM VI HỖ TRỢ</span><h3>Chatbot chưa thể hỗ trợ câu hỏi này</h3><p>{response.answer}</p><div className="notice">{response.notice}</div></article>;
  return <article className="result grounded"><span className="result-label">ĐÃ KIỂM TRA NGUỒN · {response.route === "HYBRID_RAG" ? "HYBRID" : "HIERARCHICAL"}</span><h3>Câu trả lời</h3><p className="answer-text">{response.answer}</p><div className="citations"><span className="field-label">CĂN CỨ ĐƯỢC DẪN</span>{response.citations.map((citation) => <button type="button" key={`${citation.evidenceId}-${citation.nodeId}`} onClick={() => onSource(citation)} className="citation-card"><span className="citation-id">[{citation.evidenceId}]</span><span><strong>{documentDisplayName(citation.documentId, citation.documentNumber)}</strong><small>{citation.hierarchyPath.join(" › ")}</small></span><span className="citation-page">tr. {citation.canonicalPage} ↗</span></button>)}</div></article>;
}

function TracePanel({ response }: { response: WorkflowResponse | null }) {
  if (!response) return <p className="trace-empty">Sau khi trả lời, nhánh xử lý và kết quả kiểm chứng sẽ hiện ở đây.</p>;
  const trace = response.trace;
  const candidates = trace.candidateEvidenceCount ?? trace.evidenceCount ?? 0;
  const selected = trace.selectedEvidenceCount ?? trace.evidenceCount ?? 0;
  const cited = trace.citedEvidenceCount ?? (response.type === "ANSWER" ? response.citations.length : 0);
  const totalMs = trace.stageTimingsMs?.total;
  return <dl className="trace-list">
    <div><dt>Trạng thái</dt><dd>{response.type}</dd></div>
    <div><dt>Nhánh</dt><dd>{trace.routeDecision?.route ?? ("route" in response ? response.route : "—")}</dd></div>
    <div><dt>Chiến lược truy xuất</dt><dd>{trace.routeDecision?.retrievalStrategy ?? "—"}</dd></div>
    <div><dt>Lý do chọn nhánh</dt><dd>{trace.routeDecision?.reason ?? "—"}</dd></div>
    <div><dt>Ứng viên retrieval</dt><dd>{candidates}</dd></div>
    <div><dt>Evidence gửi LLM</dt><dd>{selected}</dd></div>
    <div><dt>Căn cứ được dẫn</dt><dd>{cited}</dd></div>
    <div><dt>Mức suy luận</dt><dd>{trace.reasoningMode ?? "—"}</dd></div>
    <div><dt>Lượt gọi LLM</dt><dd>{trace.providerCallCount ?? "—"}</dd></div>
    <div><dt>Tổng token (mọi lượt)</dt><dd>{trace.providerTotalTokens ?? "Không có metadata"}</dd></div>
    <div><dt>Prompt lớn nhất/lượt</dt><dd>{trace.providerMaxPromptTokens ?? "Không có metadata"}</dd></div>
    <div><dt>Token lớn nhất/lượt</dt><dd>{trace.providerMaxTotalTokens ?? "Không có metadata"}</dd></div>
    {trace.providerCalls?.map((call, index) => <div key={index}><dt>Lượt {index + 1} · {call.stage ?? "LLM"}</dt><dd>{call.promptTokens ?? "?"} vào / {call.completionTokens ?? "?"} ra</dd></div>)}
    <div><dt>Tổng thời gian</dt><dd>{totalMs === undefined ? "—" : `${(totalMs / 1000).toFixed(2)} giây`}</dd></div>
    <div><dt>Kiểm chứng</dt><dd>{trace.finalVerification ?? trace.firstVerification ?? "Không áp dụng"}</dd></div>
    <div><dt>Sửa đáp án</dt><dd>{trace.repairAttempted ? "Đã thử" : "Không"}</dd></div>
  </dl>;
}
