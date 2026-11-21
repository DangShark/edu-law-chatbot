"use client";

import { useEffect, useRef } from "react";
import { LOCKED_DOCUMENTS } from "@/lib/document-labels";
import { CloseIcon } from "./icons";

/** Rendered only while open, so its close button never competes with other "Đóng" buttons on the page. */
export function AboutDialog({ onClose }: { onClose: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const element = dialog.current;
    if (element && !element.open) element.showModal();
    return () => element?.close();
  }, []);

  return (
    <dialog
      ref={dialog}
      className="about"
      aria-labelledby="about-title"
      onCancel={(event) => {
        event.preventDefault();
        onClose();
      }}
      onClick={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <div className="about-body">
        <div className="about-head">
          <h2 id="about-title">Về hệ thống</h2>
          <button type="button" className="icon-button" aria-label="Đóng giới thiệu" onClick={onClose}>
            <CloseIcon />
          </button>
        </div>
        <p>
          Chatbot trả lời câu hỏi về ba quy chế đào tạo đại học của ĐHQGHN, kèm trích dẫn đến từng Điều, Khoản và trang
          của bản PDF gốc:
        </p>
        <ul className="about-docs">
          {LOCKED_DOCUMENTS.map((document) => (
            <li key={document.id}>Quy chế {document.year} · {document.number}</li>
          ))}
        </ul>
        <h3>Cách hệ thống trả lời</h3>
        <ul>
          <li><strong>AdaptiveRAG</strong>: một router chọn nhánh truy xuất phù hợp cho từng câu hỏi.</li>
          <li><strong>Nhánh Hybrid</strong> (HybridRAG) tìm theo từ khóa và ngữ nghĩa, hợp với câu hỏi tra cứu trực tiếp.</li>
          <li><strong>Nhánh Hierarchical</strong> (HierarchicalRAG) đi theo cây Chương–Điều–Khoản và đồ thị quan hệ giữa các quy định, hợp với câu cần nhiều căn cứ.</li>
          <li>Câu trả lời được kiểm lại với căn cứ. Chỉ khi kiểm chứng đạt mới ghi “Đã kiểm tra nguồn”.</li>
          <li>Không đủ căn cứ thì hệ thống nói rõ là chưa kết luận được; câu ngoài phạm vi ba quy chế được từ chối.</li>
        </ul>
        <h3>Lưu ý</h3>
        <ul>
          <li>Mỗi câu hỏi được xử lý riêng, hệ thống không nhớ câu trước. Hãy nêu đủ khóa tuyển sinh hoặc quy chế.</li>
          <li>Lịch sử hội thoại chỉ lưu trên trình duyệt này và không gửi lên máy chủ.</li>
          <li>Kết quả chỉ để tham khảo; hãy đối chiếu căn cứ trước khi sử dụng.</li>
        </ul>
        <button type="button" className="about-close" onClick={onClose}>Đã hiểu</button>
      </div>
    </dialog>
  );
}
