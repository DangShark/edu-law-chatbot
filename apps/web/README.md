# Edu-Law web demo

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
test thứ mười hai kiểm bố cục mobile.
Không test nào gọi FPT. Live FPT smoke đã được người thực hiện cho phép và chạy
qua Query API local ngày 2026-09-14; browser E2E vẫn dùng fake provider để xác
định hành vi, không thay thế đánh giá chất lượng pháp lý độc lập.
