"""Tự động cập nhật cài đặt – chạy mỗi lần nhắn Claude (hook) hoặc bấm đúp CAP-NHAT-CAI-DAT.bat.
- thong-tin/CAI-DAT.xlsx sửa      → ghi sang config/cai-dat.yaml
- file mới/sửa trong thong-tin/   → chạy doc_thong_tin.py (tự điền MST, tên, kỳ trước…)
- cai-dat.yaml sửa tay            → kiểm tra lỗi cú pháp, cập nhật lại Excel
Không có gì thay đổi → không in gì (không tốn token).  --bao-cao: luôn in trạng thái.
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
TT = ROOT / "thong-tin"
CAI_DAT = ROOT / "config" / "cai-dat.yaml"
TRANG_THAI = TT / "_trang_thai.json"
sys.stdout.reconfigure(encoding="utf-8")
bao_cao = "--bao-cao" in sys.argv


def dau_van(p):
    try:
        s = p.stat()
        return f"{s.st_size}:{int(s.st_mtime)}"
    except OSError:
        return None


def file_thong_tin():
    if not TT.exists():
        return {}
    return {p.name: dau_van(p) for p in sorted(TT.iterdir())
            if p.is_file() and not p.name.startswith(("_", "~$")) and p.name.lower() not in ("doc-toi.txt", "cai-dat.xlsx")}


def chup():
    from cai_dat_excel import EXCEL
    return {"yaml": dau_van(CAI_DAT), "excel": dau_van(EXCEL), "files": file_thong_tin()}


def main():
    from cai_dat_excel import EXCEL, nhap_excel, tao_excel
    import yaml

    TT.mkdir(exist_ok=True)
    cu = json.loads(TRANG_THAI.read_text(encoding="utf-8")) if TRANG_THAI.exists() else {}
    nay = chup()
    out = []

    # 1. YAML hỏng → báo bằng lời dễ hiểu, dừng
    try:
        yaml.safe_load(CAI_DAT.read_text(encoding="utf-8"))
    except yaml.YAMLError as e:
        mk = getattr(e, "problem_mark", None)
        if bao_cao or nay["yaml"] != cu.get("yaml"):
            dong = f" dòng {mk.line + 1}" if mk else ""
            print(f"[Cài đặt] ⚠ config/cai-dat.yaml bị lỗi cú pháp ở{dong}: {getattr(e, 'problem', e)}. "
                  "Claude: sửa lỗi này (thường do thiếu ngoặc kép quanh chữ có dấu ':'), báo người dùng.")
            TRANG_THAI.write_text(json.dumps({**cu, "yaml": nay["yaml"]}), encoding="utf-8")
        return

    # 2. Excel do người dùng sửa → ghi vào YAML
    loi_excel = False
    if nay["excel"] and nay["excel"] != cu.get("excel") and cu:
        kq = nhap_excel()
        if kq.get("loi_excel"):
            loi_excel = True
            out.append("⚠ CAI-DAT.xlsx có ô sai, CHƯA ghi: " + "; ".join(kq["loi_excel"][:8]))
        elif kq.get("da_ghi"):
            out.append("Đã ghi từ CAI-DAT.xlsx: " + "; ".join(kq["thay_doi"][:12]))

    # 3. File thông tin mới / thay đổi → đọc
    moi = [n for n, v in nay["files"].items() if cu.get("files", {}).get(n) != v]
    if moi:
        r = subprocess.run([sys.executable, str(ROOT / "scripts" / "doc_thong_tin.py")], capture_output=True,
                           text=True, encoding="utf-8", cwd=ROOT, env={**__import__("os").environ, "PYTHONIOENCODING": "utf-8"})
        try:
            kq = json.loads(r.stdout.strip().splitlines()[-1])
            phan = [f"đọc {len(moi)} file mới ({', '.join(moi[:5])})"]
            if kq.get("da_dien"):
                phan.append("điền: " + "; ".join(f"{k} = {v}" for k, v in kq["da_dien"].items()))
            if kq.get("xung_dot"):
                phan.append("XUNG ĐỘT (cần người dùng chọn): " + json.dumps(kq["xung_dot"], ensure_ascii=False))
            if kq.get("thong_tin_khac"):
                phan.append("; ".join(kq["thong_tin_khac"]))
            if kq.get("khong_doc_duoc"):
                phan.append("KHÔNG ĐỌC ĐƯỢC → Claude đọc trực tiếp file (≤3 trang) rồi điền cai-dat.yaml mục 1: "
                            + "; ".join(kq["khong_doc_duoc"]))
            if kq.get("con_trong"):
                phan.append("còn trống: " + ", ".join(kq["con_trong"]))
            out.append(" | ".join(phan))
        except (ValueError, IndexError):
            out.append(f"⚠ Lỗi khi đọc thong-tin/: {(r.stderr or r.stdout)[-300:]}")

    # 4. Đồng bộ lại Excel cho khớp YAML (trừ khi Excel đang có ô sai – giữ nguyên để người dùng sửa)
    if not loi_excel and (not nay["excel"] or dau_van(CAI_DAT) != cu.get("yaml")):
        try:
            tao_excel()
            if not nay["excel"]:
                out.append("Đã tạo thong-tin/CAI-DAT.xlsx – người dùng sửa cài đặt trong file Excel này")
        except PermissionError:
            out.append("CAI-DAT.xlsx đang mở trong Excel nên chưa cập nhật lại được (sẽ thử lần sau)")
            TRANG_THAI.write_text(json.dumps({**chup(), "yaml": cu.get("yaml")}), encoding="utf-8")
            print("[Cài đặt tự động] " + " || ".join(out))
            return

    TRANG_THAI.write_text(json.dumps(chup()), encoding="utf-8")
    if out:
        print("[Cài đặt tự động] " + " || ".join(out))
    elif bao_cao:
        print("Không có thay đổi. Cài đặt đang dùng: config/cai-dat.yaml · sửa tại thong-tin/CAI-DAT.xlsx")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # noqa: BLE001 – hook không được làm hỏng phiên làm việc
        print(f"[Cài đặt tự động] ⚠ lỗi: {type(e).__name__}: {str(e)[:200]}")
