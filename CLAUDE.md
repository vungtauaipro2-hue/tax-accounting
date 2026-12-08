# Dự án Kế toán – Thuế (tự động hoá quy trình kỳ)

Trả lời **tiếng Việt, ngắn gọn**: kết luận + số liệu chính + đường dẫn file. Không lặp lại nội dung file.

## Cấu trúc
- `config/cai-dat.yaml` — **file người dùng sửa**: MST, ngưỡng, TK, số nhập tay tờ khai, quy tắc loại trừ chi phí, tên cột riêng. Người dùng nhờ sửa cấu hình → sửa file này.
- `config/nang-cao/` — kỹ thuật: `workflow.yaml` (các bước, bật/tắt), `chi-tieu-to-khai.yaml`, `cot-du-lieu.yaml`, `danh-muc-ho-so.yaml`, `mau-import.yaml`.
- `thong-tin/` — người dùng chép file thông tin công ty (tờ khai XML kỳ trước, ĐKDN, Excel…). Người dùng nói "đọc thông tin"/đưa file → chạy `python scripts/doc_thong_tin.py`, báo `da_dien`/`xung_dot`/`con_trong`. File trong `khong_doc_duoc` (ảnh scan) → đọc trực tiếp file đó (≤3 trang) rồi điền `cai-dat.yaml` mục 1. Sau đó mọi bước chỉ đọc `cai-dat.yaml`.
- `ho-so/<ky>/` — chứng từ gốc (CHỈ ĐỌC). Tạo khung: `python scripts/init_ky.py <ky>`.
- `ket-qua/<ky>/<buoc>/` — kết quả từng bước + `_summary.json`.
- `luu-tru/<ky>/` — chứng từ đã đặt tên chuẩn (bước 6).
- `scripts/` — xử lý dữ liệu (Python). `.claude/agents/` — 6 agent. `.claude/skills/` — skill điều phối.
- Kỳ `<ky>`: `2026-11` (tháng), `2026-Q4` (quý), `2026` (năm).

## Quy tắc tiết kiệm token (bắt buộc)
1. Dữ liệu lớn → chạy script, chỉ đọc `_summary.json` và file lỗi. KHÔNG mở XML/PDF/sao kê thô hàng loạt.
2. Cần xem chi tiết → `Grep` theo số HĐ/MST trong CSV, không đọc cả file.
3. Agent trả về tối đa 15 dòng: trạng thái, số lỗi theo loại, file đầu ra, việc cần người duyệt.
4. Không tự sửa số liệu gốc; mọi điều chỉnh là **đề xuất** để người dùng duyệt.

## Chạy
- Toàn bộ quy trình: `/quy-trinh-thue <ky>`; một bước: `/quy-trinh-thue <ky> buoc=3`.
- Ngưỡng pháp lý trong `config/cai-dat.yaml` phải được người dùng xác nhận theo văn bản hiện hành.
