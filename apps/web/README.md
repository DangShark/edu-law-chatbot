# Edu-Law web demo

Parser/UI accept optional clarification `missingFacts` outside the six legacy
context slots. Empty slots require nonempty facts; malformed/both-empty responses
are rejected. Public facts contain only name/question. Existing responses retain
their shape. This compatibility change does not promote the answer-led profile.

V5 diagnostic dùng `playwright.live.config.ts` + `live-e2e/diagnostic.spec.ts`,
tách khỏi fake E2E hiện có. Chỉ package runner `diagnostic-v5` cấp slot/cổng API
loopback và thư mục receipt; không tự chạy live test để tạo thêm inference.
Retries0/one POST, lưu SSE final, ảnh và canonical source đã mở. Provider key
không truyền sang child process. Không coi UI PASS là legal accuracy.

Next.js App Router demo gọi Query API qua rewrite same-origin tới
`127.0.0.1:8000`; không có API key trong client. Cần chạy API local trước:

```powershell
cd apps/web
npm ci --ignore-scripts
npm run dev -- --hostname 127.0.0.1 --port 3000
```

Mở `http://127.0.0.1:3000`. Giao diện là một cột hỏi đáp trong phiên:

- `app/chat-demo.tsx`: trạng thái phiên và bố cục; `app/composer.tsx`: ô nhập;
  `app/turn-view.tsx`: một lượt hỏi và các loại phản hồi; `app/source-panel.tsx`:
  đoạn nguồn; `app/trace-details.tsx`: chi tiết kỹ thuật thu gọn.
- API không nhớ hội thoại nên mỗi câu được xử lý riêng; lịch sử chỉ để đọc lại.
- API chỉ phát sự kiện khi workflow xong, nên màn chờ dùng đồng hồ thật, không vẽ
  tiến độ giả. "Dừng" chỉ ngắt ở trình duyệt; server vẫn chạy hết workflow.
- `[E#]` trong câu trả lời thành số chú thích bấm được (`lib/answer-text.ts`),
  đánh số theo thứ tự xuất hiện. Marker không có citation giữ nguyên chữ, không tự
  gắn nguồn. Mã `evidenceId` gốc vẫn nằm trong phản hồi API.
- Chỉ `finalVerification=PASS` mới ghi "Đã kiểm tra nguồn"; `FAIL` có cảnh báo.
- Lỗi (`ERROR` của API, HTTP 503, mất kết nối) hiện bằng tiêu đề và gợi ý dễ hiểu (`lib/error-display.ts`); mã
  lỗi/HTTP nằm trong "Chi tiết kỹ thuật". Hợp đồng API không đổi: `ERROR` vẫn là `ERROR`.

`GENERAL_ANSWER` luôn có notice và không có citation. `ABSTENTION` không được biến
thành câu trả lời pháp lý. `CLARIFICATION` vẫn hiển thị được dù cấu hình nghiên cứu
tắt hỏi lại (ADR-0119). Source panel chỉ trình bày đoạn nguồn/trang PDF; không phục
vụ file PDF tùy ý.

Trace tách **Tổng token (mọi lượt)**, **Prompt lớn nhất/lượt** và usage vào/ra
của từng call. Tổng workflow không phải context của một request; thiếu metadata
thì hiển thị rõ, không ước lượng token từ số ký tự/byte.

Font Be Vietnam Pro và Source Serif 4 qua `next/font/google`: tải một lần lúc
`next dev`/`next build`, sau đó tự phục vụ. Build lần đầu cần có mạng.

Kiểm tra offline:

```powershell
npm test
npm run lint
npm run typecheck
npm run build
npm run e2e
```

19 browser test: đa số dùng fixture SSE/source giả lập để phủ các nhánh UI; test
10 chạy qua Next rewrite → FastAPI → AdaptiveWorkflow với `FakeJsonChatProvider`
scripted; các test còn lại kiểm race khi đổi citation, bố cục mobile, tổng token
so với prompt lớn nhất mỗi lượt, số chú thích, nhãn kiểm chứng, lịch sử/thử lại,
dừng và đóng panel nguồn.
Không test nào gọi FPT. Live FPT smoke đã được người thực hiện cho phép và chạy
qua Query API local ngày 2026-09-14; browser E2E vẫn dùng fake provider để xác
định hành vi, không thay thế đánh giá chất lượng pháp lý độc lập.
