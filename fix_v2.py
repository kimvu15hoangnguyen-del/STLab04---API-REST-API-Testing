"""Tạo canteen_api.py (v2) từ canteen_api_v1.py; mỗi chỗ sửa ghi DEF-xx và REQ."""
from pathlib import Path

src = Path("canteen_api_v1.py").read_text(encoding="utf-8")


def fix(old, new):
    global src
    assert src.count(old) == 1, f"Không tìm thấy đúng 1 chỗ: {old!r}"
    src = src.replace(old, new)


# DEF-01 (REQ-03): available phải là stock > 0
fix('"available": dish["stock"] >= 0}', '"available": dish["stock"] > 0}  # DEF-01')

# DEF-02 (REQ-01, REQ-12): limit không phải số làm int() ném lỗi -> 500
fix('page_no, size = parse_id(page), int(limit)\n',
    'page_no, size = parse_id(page), parse_id(limit)  # DEF-02\n'
    '    if size is None:\n'
    '        return error(422, "INVALID_PARAM", "limit phải là số nguyên 1–20", "limit")\n')

# DEF-03 (REQ-12): "²".isdigit() là True nhưng int("²") lỗi -> 500
fix('return int(raw) if raw.isdigit() else None',
    'return int(raw) if raw.isascii() and raw.isdigit() and len(raw) <= 12 else None  # DEF-03')

# DEF-04 (REQ-05): DELETE quên kiểm tra vai trò STAFF
fix('def delete_dish(dish_id: str, request: Request):\n    user, err = require(request)\n',
    'def delete_dish(dish_id: str, request: Request):\n    user, err = require(request, "STAFF")  # DEF-04\n')

# DEF-05 (REQ-09): trừ kho ngay trong vòng kiểm tra -> đơn lỗi vẫn mất kho
fix('        dish["stock"] -= line["quantity"]\n', '')
fix('    oid = NEXT_ID["order"]\n',
    '    for x in lines:  # DEF-05: chỉ trừ kho sau khi mọi dòng đều hợp lệ\n'
    '        DISHES[x["dish_id"]]["stock"] -= x["quantity"]\n'
    '    oid = NEXT_ID["order"]\n')

# DEF-06 (REQ-11): hủy đơn không kiểm tra chủ đơn (BOLA)
fix('    if order["status"] != "PENDING":\n',
    '    if user["role"] != "STAFF" and order["student_id"] != user["id"]:  # DEF-06\n'
    '        return error(403, "FORBIDDEN", "Không phải đơn của bạn")\n'
    '    if order["status"] != "PENDING":\n')

# DEF-07 (REQ-12): đơn DONE/CANCELLED + body thiếu status: None == None -> 500 hoặc ghi status=null
fix('    if body.get("status") != NEXT_STATUS.get(order["status"]):\n',
    '    expected = NEXT_STATUS.get(order["status"])\n'
    '    if expected is None or body.get("status") != expected:  # DEF-07\n')

Path("canteen_api.py").write_text(src, encoding="utf-8")
print("Đã tạo canteen_api.py (v2)")
