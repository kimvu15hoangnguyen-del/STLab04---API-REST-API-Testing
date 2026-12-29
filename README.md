# STLab04 – API & REST API Testing: EduCanteen

98 API test (pytest + requests + jsonschema), 12/12 requirement.

| Phiên bản | PASS | FAIL |
|---|---|---|
| v1 (chưa sửa) | 85 | 13 |
| v2 (đã sửa 7 defect) | 98 | 0 |

Mutant: 6/6 bị phát hiện.

## Chạy
Mở `20110048_NguyenBuiMinhHoang_STLab04.ipynb` và Run all (Colab hoặc Jupyter).

Chạy tay: `pip install -r requirements.txt`, đặt biến môi trường `STAFF_EMAIL`, `STAFF_PASSWORD`,
`SV1_*`, `SV2_*`, `SV3_*` (giá trị tài khoản học tập xem trong notebook), rồi:

    python -m uvicorn canteen_api:app --port 8000
    pytest -q test_dishes.py test_staff.py test_orders.py     # terminal khác; API_BASE để đổi địa chỉ

Khởi động lại API trước mỗi lượt chạy (test khóa tài khoản SV3).

## Cấu trúc
`canteen_api_v1.py` bản gốc · `canteen_api.py` bản sửa · `reports/` v1, v2, mutant.
Mật khẩu trong mã API và notebook là tài khoản giả do đề bài cung cấp; file test không chứa mật khẩu hay token.
