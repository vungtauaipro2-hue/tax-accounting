---
paths:
  - "config/**"
  - "ket-qua/**"
---
# Nghiệp vụ thuế
- Ngưỡng, thuế suất, chỉ tiêu tờ khai lấy từ `config/cai-dat.yaml` và `config/nang-cao/` – không hard-code trong câu trả lời hay script. Khi sửa ngưỡng pháp lý: ghi chú văn bản căn cứ và nhắc người dùng xác nhận.
- Không khẳng định căn cứ pháp lý nếu không chắc; ghi `[cần xác nhận]`.
- Mọi bút toán, điều chỉnh, loại trừ chi phí là ĐỀ XUẤT; người dùng duyệt trước khi import/nộp.
- Số tiền: đồng, làm tròn đến đơn vị, phân cách hàng nghìn khi trình bày (1.234.567).
- File trong `ket-qua/` do script sinh – sửa cấu hình rồi chạy lại thay vì sửa tay (ngoại lệ: `but_toan_de_xuat.csv`).
