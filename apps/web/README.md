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

Mở `http://127.0.0.1:3000`. Giao diện gồm sidebar lịch sử hội thoại bên trái và khung hỏi đáp bên phải:

- **Các file trong `app/`:**
  - `chat-demo.tsx`: trạng thái phiên, lịch sử và bố cục;
  - `sidebar.tsx`: danh sách hội thoại, tạo mới, tìm kiếm, xóa;
  - `composer.tsx`: ô nhập, có bộ đếm ký tự;
  - `turn-view.tsx`: một lượt hỏi và các loại phản hồi;
  - `source-panel.tsx`: đoạn nguồn;
  - `trace-details.tsx`: chi tiết kỹ thuật thu gọn;
  - `about-dialog.tsx`: hộp "Về hệ thống";
  - `icons.tsx`: icon SVG viết sẵn, không dùng thư viện icon; `logo.tsx`: logo;
  - `theme-toggle.tsx`: nút đổi giao diện sáng/tối.
- **Lịch sử hội thoại** lưu trong `localStorage` của trình duyệt (`lib/conversations.ts`), không gửi lên máy chủ.
  - API không nhớ hội thoại nên mỗi câu vẫn được xử lý riêng; lịch sử chỉ để đọc lại.
  - Dữ liệu đọc lại được coi là không tin cậy: mỗi phản hồi đi qua lại `parseWorkflowResponse`, lượt hỏng bị bỏ.
  - Giữ tối đa 50 cuộc trò chuyện; câu đang chờ khi đóng trang được lưu là "đã dừng".
  - Tìm kiếm không phân biệt hoa thường và dấu.
- **Markdown an toàn** (`lib/rich-text.ts`): đoạn văn, xuống dòng, tiêu đề, danh sách, `**đậm**`. Không có HTML nào được
  render; thẻ HTML trong câu trả lời hiện nguyên chữ.
- **Công thức** (F68, `lib/math.ts`, `app/math-text.tsx`): `$$…$$`, `\[…\]` (hiển thị) và `$…$`, `\(…\)` (cùng dòng)
  trong câu trả lời và trong đoạn nguồn được vẽ bằng KaTeX (dependency `katex` 0.19.1, MIT) với `trust` tắt, nên
  `\href`/`\url`/`\html…` không thành liên kết hay HTML. `$` đứng sát số hoặc sau dấu cách không mở công thức. Ký tự
  điều khiển do JSON nuốt mất dấu `\` (`\frac` → form feed) được đọc lại thành lệnh. Đây là ngoại lệ duy nhất của quy
  tắc "không render HTML".
- **Logo:** `public/logo.png` cho giao diện (sidebar, màn chào, avatar), `app/icon.png` cho icon tab trình duyệt. Cả hai
  cắt từ `logo-AI-removebg-preview.png`.
- **Giao diện sáng/tối** (`lib/theme.ts`, `app/theme-toggle.tsx`):
  - chọn bằng nút ☀/☾ trên thanh trên cùng; lựa chọn được lưu trong trình duyệt, chưa chọn thì theo cài đặt hệ điều hành;
  - `THEME_SCRIPT` trong `<head>` đặt `data-theme` trước khi vẽ trang nên không nháy trắng;
  - nút không giữ state React (CSS chọn icon), để hydrate không render lại trang và không xóa ô người dùng đã điền;
  - màu nằm ở biến CSS trong `:root` và `:root[data-theme="dark"]`.
- **Màn chào** có 4 câu hỏi gợi ý. Đây là câu tự viết theo chủ đề quy chế, không lấy từ bộ benchmark nào; bấm vào chỉ
  điền vào ô nhập, chưa gửi.
- API chỉ phát sự kiện khi workflow xong, nên màn chờ chỉ có vòng xoay và dòng chữ, không vẽ tiến độ giả. Đồng hồ đếm
  giây đã bỏ theo yêu cầu user (21/11). "Dừng" chỉ ngắt ở trình duyệt; server vẫn chạy hết workflow.
- `[E#]` trong câu trả lời thành số chú thích bấm được, đánh số theo thứ tự xuất hiện (`lib/answer-text.ts`).
  - Marker không có citation giữ nguyên chữ, không tự gắn nguồn. Mã `evidenceId` gốc vẫn nằm trong phản hồi API.
  - Rê chuột hoặc focus vào số chú thích làm sáng thẻ căn cứ tương ứng, và ngược lại.
- Chỉ `finalVerification=PASS` mới ghi "Đã kiểm tra nguồn"; `FAIL` có cảnh báo.
- Lỗi (`ERROR` của API, HTTP 503, mất kết nối) hiện bằng tiêu đề và gợi ý dễ hiểu (`lib/error-display.ts`); mã
  lỗi/HTTP nằm trong "Chi tiết kỹ thuật". Hợp đồng API không đổi: `ERROR` vẫn là `ERROR`.

`GENERAL_ANSWER` luôn có notice và không có citation. `ABSTENTION` không được biến
thành câu trả lời pháp lý. `CLARIFICATION` vẫn hiển thị được dù cấu hình nghiên cứu
tắt hỏi lại (ADR-0119). Source panel chỉ trình bày đoạn nguồn/trang PDF; không phục
vụ file PDF tùy ý.

Trace tách **Tổng token (mọi lượt)**, **Prompt lớn nhất/lượt** và **Token lớn nhất/lượt**; bảng dừng ở đó (user
21/11): usage từng call, tổng thời gian (đã có ở tiêu đề) và mã yêu cầu chỉ còn trong phản hồi API. Tổng workflow không phải context của một request; thiếu metadata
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

Lần đầu chạy E2E trên máy mới cần cài trình duyệt cho Playwright: `npx playwright install chromium`.

26 browser test: đa số dùng fixture SSE/source giả lập để phủ các nhánh UI; test
10 chạy qua Next rewrite → FastAPI → AdaptiveWorkflow với `FakeJsonChatProvider`
scripted; các test còn lại kiểm race khi đổi citation, bố cục mobile, tổng token
so với prompt lớn nhất mỗi lượt, số chú thích, nhãn kiểm chứng, lịch sử/thử lại,
màn chờ không đồng hồ, dừng và đóng panel nguồn, lịch sử lưu trong trình duyệt (mở lại, tìm, xóa, bỏ bản ghi bị sửa),
Markdown và hover chú thích, hộp "Về hệ thống", sidebar dạng ngăn kéo trên mobile, giao diện sáng/tối.
Không test nào gọi FPT. Live FPT smoke đã được người thực hiện cho phép và chạy
qua Query API local ngày 2026-09-14; browser E2E vẫn dùng fake provider để xác
định hành vi, không thay thế đánh giá chất lượng pháp lý độc lập.
