# Kế toán – Thuế tự động theo kỳ

Công cụ giúp kế toán làm các việc định kỳ: thu thập chứng từ → kiểm tra → đối chiếu sổ → lập tờ khai GTGT → quyết toán năm → lưu hồ sơ & giải trình. Bạn làm việc với Claude bằng tiếng Việt, không cần biết lập trình.

> Mọi số liệu công cụ đưa ra chỉ là **đề xuất**. Bạn tự xem lại và duyệt trước khi dùng. Các ngưỡng pháp lý (tiền mặt, hợp đồng…) phải được bạn kiểm tra lại theo văn bản hiện hành.

---

## Bắt đầu nhanh (3 bước)

1. **Cài một lần:** cài Python 3.10 trở lên, rồi mở cửa sổ lệnh tại thư mục này và chạy
   `python -m pip install -r requirements.txt`
2. **Đưa thông tin công ty vào:** chép file vào thư mục `thong-tin/` (tờ khai GTGT kỳ trước dạng XML, giấy ĐKDN, file Excel có ghi "Mã số thuế: …"). **Không cần làm gì thêm**, công cụ tự đọc và tự điền cài đặt.
3. **Chạy quy trình:** chép chứng từ của kỳ vào `ho-so/<kỳ>/`, rồi nhắn Claude, ví dụ:
   `/quy-trinh-thue 2026-11` (cả quy trình) hoặc `/quy-trinh-thue 2026-11 buoc=3` (một bước).

Cách ghi kỳ: `2026-11` (tháng 11), `2026-Q4` (quý 4), `2026` (cả năm, dùng cho quyết toán).

---

## Sửa cài đặt: dùng file Excel

Mở **`thong-tin/CAI-DAT.xlsx`**, sửa các **ô màu vàng**, lưu lại (Ctrl+S). Xong.

| Trang tính | Dùng để |
|---|---|
| **Cài đặt** | MST, tên công ty, tháng/quý, các ngưỡng kiểm tra, tài khoản hạch toán, số nhập tay trên tờ khai ([22], [37], [38], [42]) |
| **Loại trừ chi phí** | Quy tắc lọc chi phí không được trừ khi quyết toán năm. Mỗi dòng là một quy tắc. |
| **TK theo NCC** | Nhà cung cấp nào hạch toán vào tài khoản riêng (MST → TK) |
| **Tên cột riêng** | Chỉ điền khi công cụ báo "không tìm thấy cột" trong file sao kê, sổ sách… của bạn |

**Khi nào thay đổi có hiệu lực?** Lần tới bạn nhắn Claude, công cụ tự nhận ra. Nếu không dùng Claude, bấm đúp file **`CAP-NHAT-CAI-DAT.bat`**.

- Ô nhập sai (VD gõ chữ vào ô số tiền) → công cụ **không ghi** và báo rõ ô nào sai. Cài đặt cũ vẫn giữ nguyên.
- Excel làm mất số 0 đầu của MST (VD `0312345678` → `312345678`) → công cụ tự thêm lại.
- Nếu đang mở file Excel, công cụ vẫn đọc được bản bạn đã lưu. Đóng Excel để công cụ cập nhật ngược lại vào file.

---

## Cấu trúc thư mục

```
tax-accounting/
├── CAP-NHAT-CAI-DAT.bat   ← bấm đúp để cập nhật cài đặt (không cần Claude)
├── README.md              ← file này
├── CLAUDE.md              ← hướng dẫn dành cho Claude (bạn không cần sửa)
├── requirements.txt       ← danh sách thư viện Python cần cài
│
├── thong-tin/             ← ① BẠN CHÉP FILE THÔNG TIN CÔNG TY VÀO ĐÂY
│   ├── CAI-DAT.xlsx       ←    bảng cài đặt, sửa ô vàng
│   ├── DOC-TOI.txt        ←    hướng dẫn ngắn
│   ├── (tờ khai XML, ĐKDN, Excel… của bạn)
│   └── _*.json            ←    công cụ tự tạo, đừng sửa
│
├── ho-so/<kỳ>/            ← ② BẠN CHÉP CHỨNG TỪ GỐC VÀO ĐÂY (công cụ chỉ đọc, không bao giờ sửa)
│   ├── hoa-don-vao/       ←    hoá đơn điện tử mua vào (XML, kèm PDF nếu có)
│   ├── hoa-don-ra/        ←    hoá đơn bán ra
│   ├── sao-ke/            ←    sao kê ngân hàng (xlsx/csv)
│   ├── bang-luong/        ←    bảng lương
│   ├── hop-dong/          ←    sổ theo dõi hợp đồng (so-hop-dong.xlsx)
│   ├── so-sach/           ←    sổ nhật ký chung / sổ cái xuất từ phần mềm kế toán
│   ├── bao-cao/           ←    báo cáo tài chính (chỉ cần cho kỳ năm)
│   └── khac/              ←    giấy tờ khác
│
├── ket-qua/<kỳ>/          ← ③ KẾT QUẢ CÔNG CỤ TẠO RA (mở file Excel ở đây để xem)
│   ├── 01-thu-thap/       ←    bảng kê HĐ mua vào/bán ra, danh sách hồ sơ còn thiếu
│   ├── 02-kiem-tra/       ←    HĐ trùng, sai MST, lệch tiền, chưa thanh toán, tiền mặt vượt ngưỡng
│   ├── 03-doi-chieu/      ←    chênh lệch sổ ↔ sao kê ↔ bảng kê, bút toán đề xuất, file import
│   ├── 04-to-khai/        ←    số liệu tờ khai 01/GTGT, bảng kê kèm theo
│   ├── 05-quyet-toan/     ←    bảng chi phí không được trừ (chỉ kỳ năm)
│   └── 06-luu-tru/        ←    bảng truy vết, nháp văn bản giải trình
│
├── luu-tru/<kỳ>/          ← ④ chứng từ đã được đặt tên chuẩn và xếp gọn (bước 6)
│
├── config/
│   ├── cai-dat.yaml       ←    cài đặt thật mà công cụ dùng. Tự cập nhật từ CAI-DAT.xlsx,
│   │                           người rành máy tính có thể sửa trực tiếp.
│   └── nang-cao/          ←    cấu hình kỹ thuật, thường không cần đụng tới:
│       ├── workflow.yaml          các bước của quy trình, bật/tắt từng bước
│       ├── chi-tieu-to-khai.yaml  công thức các chỉ tiêu tờ khai GTGT
│       ├── cot-du-lieu.yaml       tên cột nhận dạng trong sao kê, sổ sách…
│       ├── danh-muc-ho-so.yaml    danh sách hồ sơ phải có mỗi kỳ
│       └── mau-import.yaml        mẫu file import vào phần mềm kế toán
│
├── scripts/               ← chương trình xử lý (Python), không cần mở
│   ├── b1_thu_thap.py … b6_luu_ho_so.py   6 bước của quy trình
│   ├── doc_thong_tin.py   đọc file trong thong-tin/ → điền cài đặt
│   ├── cai_dat_excel.py   chuyển qua lại CAI-DAT.xlsx ⇄ cai-dat.yaml
│   ├── tu_dong.py         tự kiểm tra và cập nhật mỗi lần bạn nhắn Claude
│   ├── init_ky.py         tạo sẵn các thư mục con trong ho-so/<kỳ>/
│   └── common.py, xuat_import.py   hàm dùng chung
│
└── .claude/               ← cấu hình cho Claude
    ├── agents/            ←    6 "trợ lý" chuyên trách, mỗi trợ lý một bước
    ├── skills/            ←    lệnh /quy-trinh-thue điều phối các bước
    ├── rules/             ←    quy tắc nghiệp vụ, quy ước viết script
    └── settings.json      ←    quyền hạn và việc tự động chạy tu_dong.py
```

**Dữ liệu riêng tư:** `thong-tin/`, `ho-so/`, `ket-qua/`, `luu-tru/` không được đưa lên Git (xem `.gitignore`).

---

## Quy trình 6 bước

| Bước | Việc làm | Kết quả chính |
|---|---|---|
| 1. Thu thập | Quét `ho-so/<kỳ>`, đọc HĐĐT XML/PDF, sao kê, bảng lương | Bảng kê HĐ, danh sách hồ sơ còn thiếu |
| 2. Kiểm tra | Khớp HĐ với hợp đồng và sao kê | Danh sách HĐ có vấn đề |
| 3. Đối chiếu sổ | So sổ cái/sổ chi tiết với sao kê, bảng kê, bảng lương | Chênh lệch, bút toán đề xuất, file import |
| 4. Tờ khai | Tổng hợp chỉ tiêu tờ khai 01/GTGT, kiểm tra chéo | Số liệu tờ khai, bảng kê |
| 5. Quyết toán | (chỉ kỳ năm) Đối chiếu cả năm, lọc chi phí theo quy tắc loại trừ | Bảng chi phí không được trừ |
| 6. Lưu hồ sơ | Đặt tên, xếp chứng từ, truy vết chỉ tiêu → HĐ gốc | `luu-tru/<kỳ>`, nháp giải trình |

[22] trên tờ khai tự lấy từ [43] kỳ trước. Kỳ trước lấy từ `ket-qua/` hoặc từ tờ khai XML bạn chép vào `thong-tin/`.

---

## Câu hỏi thường gặp

- **File ảnh scan (PDF không có chữ) không đọc được?** Claude sẽ tự mở và đọc trực tiếp, rồi điền giúp.
- **Hai file ghi hai MST khác nhau?** Công cụ giữ giá trị cũ và báo "xung đột" để bạn chọn.
- **Muốn thay MST đã điền?** Sửa trong `CAI-DAT.xlsx`.
- **Báo lỗi cú pháp `cai-dat.yaml`?** Thường do sửa tay file YAML. Nhắn Claude "sửa lỗi cài đặt", hoặc chuyển sang sửa bằng `CAI-DAT.xlsx`.
