"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { Citation, QuestionContext, streamAnswer } from "@/lib/client";
import { failureDisplay } from "@/lib/error-display";
import { Composer } from "./composer";
import { SourcePanel } from "./source-panel";
import { Turn, TurnView } from "./turn-view";

const EXAMPLES = [
  "Điểm B+ theo quy chế 2014 là bao nhiêu?",
  "So sánh điều kiện cảnh báo học vụ năm 2014 và 2022.",
  "Sinh viên khóa nào được áp dụng quy chế 2022?",
];

type OpenSource = { citation: Citation; number: number };

export function ChatDemo() {
  const [question, setQuestion] = useState("");
  const [documentId, setDocumentId] = useState("");
  const [admissionYear, setAdmissionYear] = useState("");
  const [turns, setTurns] = useState<Turn[]>([]);
  const [openSource, setOpenSource] = useState<OpenSource | null>(null);
  const controller = useRef<AbortController | null>(null);
  const nextTurnId = useRef(1);
  const input = useRef<HTMLTextAreaElement>(null);
  const lastTurn = useRef<HTMLElement>(null);
  const sourceTrigger = useRef<HTMLElement | null>(null);

  const pending = turns.some((turn) => turn.phase === "PENDING");
  const empty = turns.length === 0;

  useEffect(() => {
    lastTurn.current?.scrollIntoView({ block: "start" });
  }, [turns.length]);

  function updateTurn(id: number, change: Partial<Turn>) {
    setTurns((current) => current.map((turn) => (turn.id === id ? { ...turn, ...change } : turn)));
  }

  async function ask(text: string, context: QuestionContext) {
    const id = nextTurnId.current++;
    const request = new AbortController();
    controller.current = request;
    setOpenSource(null);
    setTurns((current) => [...current, { id, question: text, context, phase: "PENDING" }]);
    try {
      const response = await streamAnswer(text, context, () => undefined, request.signal);
      if (!request.signal.aborted) updateTurn(id, { phase: "DONE", response });
    } catch (cause) {
      if (!request.signal.aborted) {
        updateTurn(id, { phase: "FAILED", failure: failureDisplay(cause) });
      }
    }
  }

  function submit() {
    const text = question.trim();
    if (!text) return;
    const context: QuestionContext = {};
    if (documentId) context.documentId = documentId;
    if (admissionYear) context.admissionYear = Number(admissionYear);
    setQuestion("");
    void ask(text, context);
  }

  function stop() {
    controller.current?.abort();
    setTurns((current) => current.map((turn) => (turn.phase === "PENDING" ? { ...turn, phase: "CANCELLED" } : turn)));
  }

  function startOver() {
    controller.current?.abort();
    setTurns([]);
    setOpenSource(null);
    setQuestion("");
    input.current?.focus();
  }

  function fillQuestion(text: string) {
    setQuestion(text);
    input.current?.focus();
  }

  function showSource(citation: Citation, number: number) {
    // Remember where the reader came from only when the panel opens, not on each switch inside it.
    if (!openSource) sourceTrigger.current = document.activeElement as HTMLElement | null;
    setOpenSource({ citation, number });
  }

  const closeSource = useCallback(() => {
    setOpenSource(null);
    sourceTrigger.current?.focus();
  }, []);

  const actions = {
    activeCitation: openSource?.citation ?? null,
    busy: pending,
    onOpenSource: showSource,
    onEdit: (turn: Turn) => fillQuestion(turn.question),
    onRetry: (turn: Turn) => void ask(turn.question, turn.context),
  };

  return (
    <div className="app">
      <header className="topbar">
        <span className="brand-mark" aria-hidden="true">§</span>
        <div className="brand">
          <strong>Hỏi đáp Quy chế đào tạo</strong>
          <span>ĐHQGHN · Bản demo nghiên cứu</span>
        </div>
        {!empty && <button type="button" className="ghost-button" onClick={startOver}>Câu hỏi mới</button>}
      </header>

      <div className={`workspace${openSource ? " has-source" : ""}`}>
        <main className={`chat${empty ? " is-empty" : ""}`}>
          {empty && (
            <div className="intro">
              <h1>Bạn muốn hỏi gì về quy chế đào tạo?</h1>
              <p>Câu trả lời dựa trên ba quy chế đào tạo đại học của ĐHQGHN ban hành năm 2010, 2014 và 2022, kèm trích dẫn điều khoản để bạn tự đối chiếu.</p>
            </div>
          )}
          {!empty && (
            <section className="thread" aria-label="Các câu hỏi và trả lời" aria-live="polite" aria-busy={pending}>
              {turns.map((turn, index) => (
                <TurnView key={turn.id} turn={turn} turnRef={index === turns.length - 1 ? lastTurn : undefined} actions={actions} />
              ))}
            </section>
          )}
          <Composer
            question={question}
            documentId={documentId}
            admissionYear={admissionYear}
            pending={pending}
            compact={!empty}
            inputRef={input}
            onQuestionChange={setQuestion}
            onDocumentChange={setDocumentId}
            onAdmissionYearChange={setAdmissionYear}
            onSubmit={submit}
            onStop={stop}
          />
          {empty && (
            <section className="examples" aria-label="Câu hỏi gợi ý">
              <h2>Thử một câu hỏi</h2>
              <ul>
                {EXAMPLES.map((item) => (
                  <li key={item}>
                    <button type="button" onClick={() => fillQuestion(item)}>{item}</button>
                  </li>
                ))}
              </ul>
            </section>
          )}
        </main>
        {openSource && (
          <SourcePanel
            key={`${openSource.citation.evidenceId}-${openSource.citation.nodeId}`}
            citation={openSource.citation}
            number={openSource.number}
            onClose={closeSource}
          />
        )}
      </div>
    </div>
  );
}
