"use client";

import { Conversation, filterConversations } from "@/lib/conversations";
import { ChatIcon, CloseIcon, InfoIcon, PlusIcon, SearchIcon, TrashIcon } from "./icons";
import { Logo } from "./logo";

type SidebarProps = {
  conversations: Conversation[];
  activeId: string | null;
  query: string;
  busy: boolean;
  open: boolean;
  onQueryChange: (value: string) => void;
  onNew: () => void;
  onSelect: (id: string) => void;
  onDelete: (conversation: Conversation) => void;
  onAbout: () => void;
  onClose: () => void;
};

function updatedLabel(time: number): string {
  const date = new Date(time);
  const two = (value: number) => String(value).padStart(2, "0");
  return `${two(date.getDate())}/${two(date.getMonth() + 1)} · ${two(date.getHours())}:${two(date.getMinutes())}`;
}

export function Sidebar({
  conversations, activeId, query, busy, open,
  onQueryChange, onNew, onSelect, onDelete, onAbout, onClose,
}: SidebarProps) {
  const shown = filterConversations(conversations, query);
  return (
    <>
      {open && <button type="button" className="sidebar-backdrop" aria-label="Đóng danh sách hội thoại" tabIndex={-1} onClick={onClose} />}
      <aside className={`sidebar${open ? " is-open" : ""}`} aria-label="Lịch sử hội thoại">
        <div className="sidebar-brand">
          {/* The logo leads home: same as "Cuộc trò chuyện mới", so it is unavailable while a question runs. */}
          <button type="button" className="brand-home" aria-label="Về màn hình chính" title="Về màn hình chính" onClick={onNew} disabled={busy}>
            <Logo size={42} className="brand-mark" />
            <span className="brand">
              <strong>Hỏi đáp Quy chế đào tạo</strong>
              <span>ĐHQGHN · AdaptiveRAG</span>
            </span>
          </button>
          <button type="button" className="icon-button sidebar-close" aria-label="Đóng danh sách hội thoại" onClick={onClose}>
            <CloseIcon />
          </button>
        </div>

        <div className="sidebar-actions">
          <button type="button" className="new-chat" onClick={onNew} disabled={busy}>
            <PlusIcon /> Cuộc trò chuyện mới
          </button>
          <label className="history-search">
            <SearchIcon />
            <span className="sr-only">Tìm cuộc trò chuyện</span>
            <input type="search" value={query} onChange={(event) => onQueryChange(event.target.value)} placeholder="Tìm trong lịch sử…" />
          </label>
        </div>

        <nav className="history" aria-label="Cuộc trò chuyện đã lưu">
          {shown.length ? (
            <ul>
              {shown.map((item) => (
                <li key={item.id} className={item.id === activeId ? "is-active" : undefined}>
                  <button
                    type="button"
                    className="history-item"
                    aria-current={item.id === activeId ? "page" : undefined}
                    disabled={busy}
                    onClick={() => onSelect(item.id)}
                  >
                    <ChatIcon />
                    <span className="history-text">
                      <span className="history-title">{item.title}</span>
                      <small>{updatedLabel(item.updatedAt)} · {item.turns.length} câu hỏi</small>
                    </span>
                  </button>
                  <button
                    type="button"
                    className="history-delete"
                    aria-label={`Xóa cuộc trò chuyện: ${item.title}`}
                    disabled={busy}
                    onClick={() => onDelete(item)}
                  >
                    <TrashIcon />
                  </button>
                </li>
              ))}
            </ul>
          ) : (
            <p className="history-empty">{query.trim() ? "Không tìm thấy cuộc trò chuyện nào." : "Chưa có cuộc trò chuyện nào."}</p>
          )}
        </nav>

        <div className="sidebar-foot">
          <button type="button" className="foot-button" onClick={onAbout}>
            <InfoIcon /> Về hệ thống
          </button>
          <p>Lịch sử chỉ lưu trên trình duyệt này.</p>
        </div>
      </aside>
    </>
  );
}
