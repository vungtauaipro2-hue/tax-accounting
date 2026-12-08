"""Tạo khung thư mục chứng từ cho một kỳ: python scripts/init_ky.py 2026-11"""
from common import ROOT, lay_ky, ky_range

THU_MUC = ["hoa-don-vao", "hoa-don-ra", "sao-ke", "bang-luong", "hop-dong", "so-sach", "bao-cao", "khac"]

ky = lay_ky()
ky_range(ky)
for t in THU_MUC:
    (ROOT / "ho-so" / ky / t).mkdir(parents=True, exist_ok=True)
print(f"Đã tạo ho-so/{ky}/: {', '.join(THU_MUC)}")
