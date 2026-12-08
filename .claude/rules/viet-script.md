---
paths:
  - "scripts/**"
---
# Quy ước script
- Dùng hàm trong `scripts/common.py` (cfg, read_mapped, load_csv, save_csv, save_xlsx, summary, money, to_date, mst_hop_le).
- Mỗi bước: tham số `<ky>`, đầu ra trong `ket-qua/<ky>/<NN-ten>/`, kết thúc bằng `summary()` — stdout CHỈ in JSON tóm tắt (đếm, tổng, ≤20 mã), không in dòng dữ liệu.
- CSV trung gian `utf-8-sig`; Excel chỉ cho file người dùng mở.
- Tên cột đầu vào khai báo ở `config/nang-cao/cot-du-lieu.yaml` (người dùng thêm ở `config/cai-dat.yaml` mục 6); đọc cấu hình qua `cfg()`, không hard-code.
