# Legacy scripts — không sử dụng

Các script đánh số trong thư mục này thuộc pipeline thử nghiệm cũ: quét toàn bộ
`data/raw`, ghi cạnh nguồn hoặc tạo schema `data/final` đã bỏ. Chúng không còn là
entrypoint hợp lệ và có thể vi phạm allowlist ba tài liệu hiện tại.

Pipeline đang hoạt động nằm trong `packages/data_pipeline/` và được gọi bằng:

```powershell
uv run edu-law data --help
```

Không sửa hay gọi các script cũ. Sau khi xác nhận package đã bao phủ hành vi cần
giữ, xóa toàn bộ thư mục này thay vì duy trì hai implementation song song.

