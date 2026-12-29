"""Làm hỏng API v2 có chủ đích và kiểm tra bộ test có phát hiện không (cổng 8200)."""
from pathlib import Path

import pandas as pd

from test_report import build_report

MUTANTS = [
    ("M01", "available dùng >= thay vì >", '"available": dish["stock"] > 0', '"available": dish["stock"] >= 0'),
    ("M02", "Bỏ kiểm tra chủ đơn ở GET /orders/{id}",
     'return error(403, "FORBIDDEN", "Không phải đơn của bạn")\n    return order\n', 'pass\n    return order\n'),
    ("M03", "total cộng unit_price thay vì line_total", 'sum(x["line_total"] for x in lines)',
     'sum(x["unit_price"] for x in lines)'),
    ("M04", "Hủy đơn không trả lại kho", '["stock"] += line["quantity"]', '["stock"] += 0'),
    ("M05", "Bỏ luật giá chia hết cho 1.000", ' and v % 1_000 == 0', ''),
    ("M06", "Khóa sau 4 lần sai thay vì 3", 'MAX_FAILED = 3', 'MAX_FAILED = 4'),
]


def run_mutants(requirements, tests):
    base = Path("canteen_api.py").read_text(encoding="utf-8")
    rows = []
    for mid, desc, old, new in MUTANTS:
        assert base.count(old) == 1, f"{mid}: không khớp đúng 1 chỗ"
        module = f"canteen_{mid.lower()}"
        Path(f"{module}.py").write_text(base.replace(old, new), encoding="utf-8")
        try:
            df, _, _ = build_report(mid, module, tests, requirements, f"reports/mutants/{mid}", port=8200)
        finally:
            Path(f"{module}.py").unlink()
        bad = df[df.status != "PASS"]
        rows.append({"mutant": mid, "thay_doi": desc, "killed": "YES" if len(bad) else "NO",
                     "so_test_fail": len(bad), "req_phat_hien": ", ".join(sorted(set(bad.requirement))),
                     "test_vi_du": bad.test_name.iloc[0] if len(bad) else ""})
    table = pd.DataFrame(rows)
    table.to_csv("reports/mutants/mutant_table.csv", index=False, encoding="utf-8-sig")
    return table
