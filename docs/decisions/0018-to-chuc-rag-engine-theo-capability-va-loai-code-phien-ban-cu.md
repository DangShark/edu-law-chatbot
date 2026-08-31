# ADR-0018: Tổ chức `rag_engine` theo capability và loại code phiên bản cũ

## Trạng thái

Đã chấp thuận ngày 31/08/2026.

## Bối cảnh

Sau khi publish Graph v4.1, package `edu_law_rag` có hơn bốn mươi module Python
nằm phẳng trong một thư mục. Offline graph construction, online retrieval, provider,
quality audit và CLI cùng cấp; `cli.py` và `graph_build.py` đồng thời sở hữu nhiều
trách nhiệm. Pipeline entity hiện hành mang hậu tố `v4` nhưng vẫn phụ thuộc contract
nằm trong implementation entity v1.

Artifact phiên bản cũ cần được giữ để so sánh trong khóa luận, nhưng việc giữ nhiều
implementation nguồn song song làm tăng nguy cơ gọi nhầm pipeline và khiến public API
không thể hiện phiên bản đang dùng.

## Quyết định

1. Giữ một Python distribution và một import package `edu_law_rag`; không tách thành
   micro-package.
2. Tổ chức source theo capability: `providers`, `retrieval`, `graph` và `cli`.
3. Trong `graph`, tách tiếp `entities`, `relations`, `review`, `publication` và
   `quality`. Test phản chiếu cùng cấu trúc.
4. Graph v4/v4.1 trở thành implementation canonical; tên module và API source không
   mang hậu tố phiên bản. Phiên bản tiếp tục được ghi ở schema, config, manifest và
   artifact.
5. Loại implementation entity v1, relation context v1 và graph publisher v1–v3 sau
   khi contract dùng chung đã được chuyển và không còn consumer.
6. Giữ nguyên đường dẫn và SHA-256 của Clean Tree, Graph, mapping, redirect cùng mọi
   artifact phiên bản cũ dùng để so sánh. Refactor source không tái chạy LLM extraction.
7. `edu-law-rag` giữ nguyên entry point; package `edu_law_rag.cli` cung cấp `main` và
   chia command registration/dispatch theo capability.
8. Do R2-v2 khóa `implementationSha256`, sau refactor phải chạy lại paired pilot và
   cập nhật technical lock. Artifact hash, evidence và metric theo từng case phải
   giữ nguyên. Vì `resultSignatureSha256` có bao gồm implementation hash, signature
   mới phải ổn định qua hai lần chạy sau refactor thay vì bằng signature trước
   refactor.

## Hệ quả

- Source dễ định vị theo vòng đời: extract → review → publish → retrieve.
- Chỉ còn một implementation đang hoạt động cho mỗi hành vi.
- Import nội bộ và test phải được migrate đồng bộ; đây là thay đổi breaking đối với
  deep import cũ, nhưng public retrieval API ở `edu_law_rag` được giữ ổn định.
- Git history và artifact đã publish giữ lịch sử phiên bản; không cần giữ source trùng
  lặp chỉ để so sánh kết quả.

## Phương án không chọn

### Giữ cấu trúc phẳng và chỉ đổi tên file

Không xử lý được coupling giữa CLI, extraction, publication và retrieval.

### Tách thành nhiều distribution Python

Quá nặng cho phạm vi khóa luận ba văn bản và làm tăng chi phí build/release.

### Giữ compatibility shim cho toàn bộ module v1/v4

Tiếp tục duy trì hai đường gọi và trái với quyết định chỉ có một implementation hiện
hành. Consumer trong repo được migrate nguyên tử và Git history là đường khôi phục.
