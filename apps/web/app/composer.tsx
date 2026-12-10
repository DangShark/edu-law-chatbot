"use client";

import { FormEvent, KeyboardEvent, RefObject } from "react";
import { LOCKED_DOCUMENTS } from "@/lib/document-labels";

/** The API's question limit (edu_law_rag MAX_QUESTION_CHARACTERS, F70); a longer one is refused there. */
export const MAX_LENGTH = 2000;

type ComposerProps = {
  question: string;
  documentId: string;
  admissionYear: string;
  pending: boolean;
  compact: boolean;
  inputRef: RefObject<HTMLTextAreaElement | null>;
  onQuestionChange: (value: string) => void;
  onDocumentChange: (value: string) => void;
  onAdmissionYearChange: (value: string) => void;
  onSubmit: () => void;
  onStop: () => void;
};

export function Composer({
  question, documentId, admissionYear, pending, compact, inputRef,
  onQuestionChange, onDocumentChange, onAdmissionYearChange, onSubmit, onStop,
}: ComposerProps) {
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!pending) onSubmit();
  }

  function submitOnEnter(event: KeyboardEvent<HTMLTextAreaElement>) {
    // isComposing: Enter that confirms an IME word must not send the question.
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      event.currentTarget.form?.requestSubmit();
    }
  }

  return (
    <div className="composer-dock">
      <form className="composer" onSubmit={submit}>
        <label htmlFor="question" className="sr-only">Câu hỏi của bạn</label>
        <textarea
          id="question"
          ref={inputRef}
          value={question}
          onChange={(event) => onQuestionChange(event.target.value)}
          onKeyDown={submitOnEnter}
          maxLength={MAX_LENGTH}
          rows={2}
          placeholder="Nhập câu hỏi về quy chế đào tạo…"
          required
        />
        <div className="composer-bar">
          <label className="field">
            <span>Quy chế <span className="optional">(nếu biết)</span></span>
            <select value={documentId} onChange={(event) => onDocumentChange(event.target.value)}>
              <option value="">Tự xác định</option>
              {LOCKED_DOCUMENTS.map((document) => (
                <option key={document.id} value={document.id}>{document.year} · {document.number}</option>
              ))}
            </select>
          </label>
          <label className="field field-year">
            <span>Năm tuyển sinh <span className="optional">(nếu biết)</span></span>
            <input
              type="number"
              min="1900"
              max="2200"
              value={admissionYear}
              onChange={(event) => onAdmissionYearChange(event.target.value)}
              placeholder="2022"
            />
          </label>
          <span className="char-count" aria-hidden="true">{question.length}/{MAX_LENGTH}</span>
          {pending ? (
            <button type="button" className="send stop" onClick={onStop}>
              <svg viewBox="0 0 16 16" aria-hidden="true"><rect x="3" y="3" width="10" height="10" rx="1.5" /></svg>
              Dừng
            </button>
          ) : (
            <button type="submit" className="send" aria-label="Gửi câu hỏi" disabled={!question.trim()}>
              Gửi
              <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M3 8h9.2M8.4 4l4 4-4 4" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" /></svg>
            </button>
          )}
        </div>
      </form>
      <p className="composer-note">
        {compact
          ? "Mỗi câu được xử lý riêng. Kết quả chỉ để tham khảo."
          : "Mỗi câu hỏi được xử lý riêng, hãy nêu đủ thông tin. Kết quả chỉ để tham khảo, hãy đối chiếu căn cứ trước khi sử dụng."}
      </p>
    </div>
  );
}
