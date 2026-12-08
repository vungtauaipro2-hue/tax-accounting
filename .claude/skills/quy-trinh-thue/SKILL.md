---
name: quy-trinh-thue
description: Điều phối quy trình kế toán–thuế theo kỳ (thu thập → kiểm tra → đối chiếu sổ → tờ khai → quyết toán năm → lưu hồ sơ & giải trình) bằng các agent chuyên trách, đọc từ config/nang-cao/workflow.yaml. Dùng khi người dùng muốn chạy toàn bộ hoặc một bước của quy trình cho một kỳ.
argument-hint: "<ky> [buoc=1|1-3|4,6] [tu-dong]"
---
# Điều phối quy trình thuế

Tham số: `$ARGUMENTS` → `<ky>` (2026-11 | 2026-Q4 | 2026), `buoc=` (mặc định: tất cả bước `bat: true`), `tu-dong` (không dừng hỏi giữa các bước).

## Cách chạy
0. Nếu `ma_so_thue` trong `config/cai-dat.yaml` trống → chạy `python scripts/doc_thong_tin.py`. Vẫn trống → hỏi người dùng MST hoặc nhờ chép file vào `thong-tin/`, DỪNG.
1. Đọc `config/nang-cao/workflow.yaml` (file duy nhất cần đọc để biết quy trình). Lọc bước theo `bat`, `buoc=`, và `chi_khi: ky_nam` (chỉ chạy khi kỳ là 4 chữ số).
2. Với mỗi bước theo thứ tự: gọi Agent `subagent_type=<agent>` với prompt ngắn: `Kỳ: <ky>. <yêu cầu thêm nếu có>`.
   - Không chuyển dữ liệu giữa các agent qua prompt — chúng tự đọc `ket-qua/<ky>/`.
   - Các bước phụ thuộc tuần tự (1→2→3→4→6); bước 5 chỉ cần 2–4 của các kỳ trong năm. KHÔNG chạy song song.
3. Sau mỗi bước: in 1–3 dòng tóm tắt từ kết quả agent. Nếu bước có `dung_khi_loi: true` và agent báo `loi_nghiem_trong` → DỪNG, hỏi người dùng.
   Không có `tu-dong` → sau bước 2 và bước 4 hỏi người dùng có tiếp tục không (đây là điểm cần duyệt).
4. Kết thúc: bảng tổng hợp (bước | trạng thái | vấn đề chính | file chính), tối đa 12 dòng.

## Lỗi thường gặp
- `python` không có → báo người dùng cài Python 3.10+ và `pip install -r requirements.txt`. Không tự cài.
- Thiếu `ho-so/<ky>` → chạy `python scripts/init_ky.py <ky>`, hướng dẫn nạp chứng từ, dừng.
- Bước báo "Thiếu kết quả bước N" → chạy bước N trước.

## Mở rộng
Thêm bước mới: tạo agent `.claude/agents/<ten>.md` + script `scripts/<ten>.py` (in `_summary.json` qua `common.summary`) + thêm mục vào `config/nang-cao/workflow.yaml`. Skill này không cần sửa.
