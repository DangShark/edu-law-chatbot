# ADR-0028: Lưu trữ artifact Tree–Graph lịch sử ngoài bộ hiện hành

## Trạng thái

Được chọn ngày 17/09/2026 cho việc dọn `data/processed/`. Không thay corpus,
gold QA, mặc định runtime v4.2 hoặc trạng thái thử nghiệm của Graph v5.

## Bối cảnh

`data/processed/` từng chứa 32 file từ nhiều lần publication. Người thực hiện
muốn chỉ giữ Tree v1.1, Graph/mapping v4.2 và bộ v5 tại đây. Xóa thử 22 file cũ
làm hỏng 58 test vì code và config lịch sử còn tham chiếu chúng; R2 lock còn
khóa hash của một số config, nên không thể sửa đường dẫn trong config mà vẫn
tuyên bố tái lập cùng thí nghiệm.

## Quyết định

1. Chuyển 22 file cũ nguyên byte sang `output/archives/legacy-processed/`, giữ
   thêm ZIP dự phòng `legacy-processed-pre-v4-2-2026-09-17.zip`. Cả hai ở ngoài
   `data/` và bị Git bỏ qua. Đối chiếu SHA-256 từng file với ZIP trước/sau dọn.
2. `data/processed/` chỉ còn đúng 10 artifact v1.1/v4.2/v5. Không thay phiên
   bản đầu vào trong manifest hoặc thí nghiệm cũ; không sửa config đã hash-lock.
3. Các default và test lịch sử do code sở hữu dùng đường dẫn archive tường
   minh. Với config bất biến, retrieval loader có fallback hẹp: chỉ khi đường
   dẫn chính xác `data/processed/<tên cũ cho phép>` không tồn tại và bản archive
   có thật. Đường dẫn hiện hành, tên lạ và file gốc còn tồn tại không bị chuyển.
4. CLI lịch sử nhận path tường minh đến archive. Báo cáo/manifest đã phát hành
   giữ nguyên đường dẫn gốc như dấu vết của lần chạy; không viết lại provenance.

## Hệ quả và kiểm chứng

- Archive là dữ liệu địa phương, không được đóng gói trong Git. Người tái lập
  thí nghiệm cũ phải mang theo archive/ZIP; thiếu archive thì loader fail closed.
- Fallback không công nhận artifact lịch sử là bộ runtime mới và không thay
  nội dung pháp lý. Có test cho allowlist, ưu tiên bản gốc, path lạ, layout và
  artifact binding. Full pytest, Ruff, mypy và smoke offline là gate của T62.
- Nếu công cụ lịch sử yêu cầu đường dẫn gốc bằng byte trong manifest, khôi phục
  đúng file từ ZIP vào vị trí cũ cho lần tái lập đó; không chỉnh manifest để
  làm phép kiểm qua giả tạo.
