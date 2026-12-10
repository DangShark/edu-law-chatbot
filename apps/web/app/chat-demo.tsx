"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { Citation, QuestionContext, streamAnswer } from "@/lib/client";
import {
  Conversation, conversationTitle, loadConversations, removeConversation, replaceTurn, saveConversations,
  upsertConversation,
} from "@/lib/conversations";
import { failureDisplay } from "@/lib/error-display";
import { AboutDialog } from "./about-dialog";
import { Composer } from "./composer";
import { ArrowIcon, BookIcon, MenuIcon } from "./icons";
import { Logo } from "./logo";
import { ThemeToggle } from "./theme-toggle";
import { Sidebar } from "./sidebar";
import { SourcePanel } from "./source-panel";
import { Turn, TurnView } from "./turn-view";

/** Written for this demo from the regulations' topics; not taken from any benchmark. */
const SUGGESTIONS = [
  { text: "Muốn tốt nghiệp loại xuất sắc thì điểm trung bình tích lũy phải đạt bao nhiêu theo Quy chế 2022?", note: "Tra ngưỡng xếp hạng tốt nghiệp" },
  { text: "So sánh điều kiện cảnh báo học vụ giữa Quy chế 2014 và Quy chế 2022.", note: "Đối chiếu hai phiên bản quy chế" },
  { text: "Em khóa 2023, muốn xin nghỉ học tạm thời một học kỳ thì cần điều kiện gì?", note: "Quy chế được suy ra từ khóa tuyển sinh" },
  { text: "Sinh viên khóa nào thì áp dụng Quy chế đào tạo năm 2022?", note: "Phạm vi và hiệu lực của quy chế" },
];

type OpenSource = { citation: Citation; number: number };

function newConversationId(): string {
  return typeof crypto !== "undefined" && "randomUUID" in crypto
    ? crypto.randomUUID()
    : `c-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
}

function browserStorage(): Storage | null {
  try {
    return window.localStorage;
  } catch {
    return null;
  }
}

export function ChatDemo() {
  const [question, setQuestion] = useState("");
  const [documentId, setDocumentId] = useState("");
  const [admissionYear, setAdmissionYear] = useState("");
  const [turns, setTurns] = useState<Turn[]>([]);
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [aboutOpen, setAboutOpen] = useState(false);
  const [openSource, setOpenSource] = useState<OpenSource | null>(null);
  // The turn whose question is being edited in place, if any.
  const [editingId, setEditingId] = useState<number | null>(null);
  const controller = useRef<AbortController | null>(null);
  const nextTurnId = useRef(1);
  const input = useRef<HTMLTextAreaElement>(null);
  const lastTurn = useRef<HTMLElement>(null);
  const sourceTrigger = useRef<HTMLElement | null>(null);
  // Set only by asking or by an answer arriving, so opening an old conversation never reorders the list.
  const changed = useRef(false);

  const pending = turns.some((turn) => turn.phase === "PENDING");
  const empty = turns.length === 0;
  const active = conversations.find((item) => item.id === activeId);

  useEffect(() => {
    // Browser storage exists only after hydration; the server render always starts with no history.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setConversations(loadConversations(browserStorage()));
  }, []);

  useEffect(() => {
    lastTurn.current?.scrollIntoView({ block: "start" });
  }, [turns.length, activeId]);

  useEffect(() => {
    if (!changed.current || !activeId || !turns.length) return;
    changed.current = false;
    const previous = conversations.find((item) => item.id === activeId);
    const now = Date.now();
    const next = upsertConversation(conversations, {
      id: activeId,
      // Always the first question, so editing it in place renames the conversation too.
      title: conversationTitle(turns[0].question),
      createdAt: previous?.createdAt ?? now,
      updatedAt: now,
      turns,
    });
    saveConversations(browserStorage(), next);
    // Syncs the saved list with the turn that just changed; `changed` makes it run once per change.
    setConversations(next);
  }, [turns, activeId, conversations]);

  function updateTurn(id: number, change: Partial<Turn>) {
    changed.current = true;
    setTurns((current) => current.map((turn) => (turn.id === id ? { ...turn, ...change } : turn)));
  }

  /** Asks `text`; with `replaces`, the edited turn is replaced in place and the turns after it dropped. */
  async function ask(text: string, context: QuestionContext, replaces?: number) {
    const id = nextTurnId.current++;
    const request = new AbortController();
    controller.current = request;
    setOpenSource(null);
    setEditingId(null);
    if (!activeId) setActiveId(newConversationId());
    changed.current = true;
    const asked: Turn = { id, question: text, context, phase: "PENDING" };
    setTurns((current) => (replaces === undefined ? [...current, asked] : replaceTurn(current, replaces, asked)));
    try {
      const response = await streamAnswer(text, context, () => undefined, request.signal);
      if (!request.signal.aborted) updateTurn(id, { phase: "DONE", response });
    } catch (cause) {
      if (!request.signal.aborted) updateTurn(id, { phase: "FAILED", failure: failureDisplay(cause) });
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
    changed.current = true;
    setTurns((current) => current.map((turn) => (turn.phase === "PENDING" ? { ...turn, phase: "CANCELLED" } : turn)));
  }

  function showConversation(id: string | null, shown: Turn[]) {
    controller.current?.abort();
    changed.current = false;
    setActiveId(id);
    setTurns(shown);
    setEditingId(null);
    nextTurnId.current = shown.reduce((max, turn) => Math.max(max, turn.id), 0) + 1;
    setOpenSource(null);
    setSidebarOpen(false);
  }

  function startNew() {
    showConversation(null, []);
    setQuestion("");
    input.current?.focus();
  }

  function selectConversation(id: string) {
    const item = conversations.find((conversation) => conversation.id === id);
    if (item) showConversation(item.id, item.turns);
  }

  function deleteConversation(item: Conversation) {
    if (!window.confirm(`Xóa cuộc trò chuyện "${item.title}"? Thao tác này không hoàn tác được.`)) return;
    const next = removeConversation(conversations, item.id);
    setConversations(next);
    saveConversations(browserStorage(), next);
    if (item.id === activeId) showConversation(null, []);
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

  const closeAbout = useCallback(() => setAboutOpen(false), []);

  const actions = {
    activeCitation: openSource?.citation ?? null,
    busy: pending,
    editingId,
    onOpenSource: showSource,
    onEdit: (turn: Turn) => setEditingId(turn.id),
    onCancelEdit: () => setEditingId(null),
    onResubmit: (turn: Turn, text: string) => void ask(text, turn.context, turn.id),
    onRetry: (turn: Turn) => void ask(turn.question, turn.context),
  };

  return (
    <div className="app">
      <Sidebar
        conversations={conversations}
        activeId={activeId}
        query={query}
        busy={pending}
        open={sidebarOpen}
        onQueryChange={setQuery}
        onNew={startNew}
        onSelect={selectConversation}
        onDelete={deleteConversation}
        onAbout={() => setAboutOpen(true)}
        onClose={() => setSidebarOpen(false)}
      />

      <div className="main">
        <header className="topbar">
          <button type="button" className="icon-button menu-button" aria-label="Mở danh sách hội thoại" onClick={() => setSidebarOpen(true)}>
            <MenuIcon />
          </button>
          <div className="topbar-title">
            <strong>{empty ? "Cuộc trò chuyện mới" : active?.title ?? conversationTitle(turns[0].question)}</strong>
            <span>Quy chế đào tạo đại học ĐHQGHN · 2010, 2014, 2022</span>
          </div>
          <span className="topbar-chip"><BookIcon /> Có trích dẫn nguồn</span>
          <ThemeToggle />
        </header>

        <div className={`workspace${openSource ? " has-source" : ""}`}>
          <main className={`chat${empty ? " is-empty" : ""}`}>
            {empty && (
              <div className="intro">
                <Logo size={104} className="intro-mark" />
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
                  {SUGGESTIONS.map((item) => (
                    <li key={item.text}>
                      <button type="button" onClick={() => fillQuestion(item.text)}>
                        <span className="example-text">{item.text}</span>
                        <small>{item.note}</small>
                        <span className="example-go" aria-hidden="true">Dùng câu này <ArrowIcon /></span>
                      </button>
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

      {aboutOpen && <AboutDialog onClose={closeAbout} />}
    </div>
  );
}
