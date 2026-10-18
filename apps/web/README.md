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

Mở `http://127.0.0.1:3000`. UI hiển thị năm trạng thái workflow, citation card,
source excerpt và trace rút gọn. `GENERAL_ANSWER` luôn có notice và không có
citation. `ABSTENTION` không được biến thành câu trả lời pháp lý. Source panel
chỉ trình bày đoạn nguồn/trang PDF; không phục vụ file PDF tùy ý.

Trace tách **Tổng token (mọi lượt)**, **Prompt lớn nhất/lượt** và usage vào/ra
của từng call. Tổng workflow không phải context của một request; thiếu metadata
thì hiển thị rõ, không ước lượng token từ số ký tự/byte.

Kiểm tra offline:

```powershell
npm test
npm run lint
npm run typecheck
npm run build
npm run e2e
```

Chín browser test dùng fixture SSE/source giả lập để phủ các nhánh UI; test thứ
mười chạy qua Next rewrite → FastAPI → AdaptiveWorkflow với
`FakeJsonChatProvider` scripted; test thứ mười một kiểm race khi đổi citation,
test thứ mười hai kiểm bố cục mobile; test thứ mười ba phân biệt tổng token
workflow với prompt lớn nhất mỗi lượt.
Không test nào gọi FPT. Live FPT smoke đã được người thực hiện cho phép và chạy
qua Query API local ngày 2026-09-14; browser E2E vẫn dùng fake provider để xác
định hành vi, không thay thế đánh giá chất lượng pháp lý độc lập.
