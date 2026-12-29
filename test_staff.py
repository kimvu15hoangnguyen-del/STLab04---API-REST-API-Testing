"""API test REQ-04 đến REQ-07: đăng nhập, phân quyền STAFF, tạo/sửa/xóa món."""
import uuid

import pytest

from conftest import account, check, dish_payload
from schemas import DISH, ERROR, LOGIN


class TestReq04Login:
    @pytest.mark.parametrize("user,role", [("STAFF", "STAFF"), ("SV1", "STUDENT")])
    def test_positive_login_returns_token_and_role(self, api, user, role):
        body = check(api.post("/auth/login", json=account(user)), 200, LOGIN)
        assert body["role"] == role

    def test_negative_auth_wrong_password_returns_401(self, api):
        r = api.post("/auth/login", json={**account("SV2"), "password": "sai"})
        check(r, 401, ERROR, "INVALID_CREDENTIALS")
        check(api.post("/auth/login", json=account("SV2")), 200, LOGIN)     # đặt lại bộ đếm

    def test_negative_auth_unknown_email_returns_401(self, api):
        r = api.post("/auth/login", json={"email": f"{uuid.uuid4().hex}@edu.vn", "password": "x"})
        check(r, 401, ERROR, "INVALID_CREDENTIALS")

    @pytest.mark.parametrize("body,field", [
        ({}, "email"), ({"email": "a@edu.vn"}, "password"), ({"email": 1, "password": "x"}, "email")])
    def test_negative_missing_or_wrong_type_returns_422(self, api, body, field):
        check(api.post("/auth/login", json=body), 422, ERROR, "VALIDATION_ERROR", field)

    def test_edge_auth_lock_after_3_wrong_passwords(self, api):
        """Dùng riêng SV3; cần bật lại API trước mỗi lượt chạy."""
        wrong = {**account("SV3"), "password": "sai"}
        for _ in range(3):
            check(api.post("/auth/login", json=wrong), 401, ERROR)
        check(api.post("/auth/login", json=account("SV3")), 429, ERROR, "TOO_MANY_ATTEMPTS")


class TestReq05StaffOnly:
    @pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer sai-token"}])
    def test_negative_auth_post_without_valid_token_401(self, api, headers):
        body = dish_payload()
        check(api.post("/dishes", json=body, headers=headers), 401, ERROR, "UNAUTHORIZED")
        names = [d["name"] for d in api.get("/dishes", params={"limit": 20, "category": "SNACK"}).json()["items"]]
        assert body["name"] not in names

    def test_negative_auth_student_cannot_post(self, api, sv1_headers):
        body = dish_payload()
        before = api.get("/dishes").json()["total"]
        check(api.post("/dishes", json=body, headers=sv1_headers), 403, ERROR, "FORBIDDEN")
        assert api.get("/dishes").json()["total"] == before

    def test_negative_auth_student_cannot_patch(self, api, sv1_headers, create_dish):
        dish = create_dish()
        r = api.patch(f"/dishes/{dish['id']}", json={"price": 1000}, headers=sv1_headers)
        check(r, 403, ERROR, "FORBIDDEN")
        assert api.get(f"/dishes/{dish['id']}").json()["price"] == dish["price"]

    def test_negative_auth_student_cannot_delete(self, api, sv1_headers, create_dish):
        dish = create_dish()
        check(api.delete(f"/dishes/{dish['id']}", headers=sv1_headers), 403, ERROR, "FORBIDDEN")
        check(api.get(f"/dishes/{dish['id']}"), 200, DISH)                 # món vẫn còn

    @pytest.mark.parametrize("method", ["patch", "delete"])
    def test_negative_auth_no_token_patch_delete_401(self, api, create_dish, method):
        dish = create_dish()
        r = api.request(method.upper(), f"/dishes/{dish['id']}", json={"price": 1000})
        check(r, 401, ERROR, "UNAUTHORIZED")
        assert check(api.get(f"/dishes/{dish['id']}"), 200, DISH)["price"] == dish["price"]


class TestReq06CreateDish:
    def test_positive_create_returns_201_and_location(self, api, staff_headers):
        body = dish_payload()
        r = api.post("/dishes", json=body, headers=staff_headers)          # Act
        dish = check(r, 201, DISH)                                         # Assert
        try:
            assert r.headers["Location"] == f"/dishes/{dish['id']}"
            saved = check(api.get(r.headers["Location"]), 200, DISH)
            assert {k: saved[k] for k in body} == body
        finally:
            api.delete(f"/dishes/{dish['id']}", headers=staff_headers)

    @pytest.mark.parametrize("field,value", [
        ("price", 1000), ("price", 200_000), ("stock", 0), ("stock", 500), ("name", "Aq"), ("name", "x" * 60)])
    def test_edge_valid_boundaries(self, create_dish, field, value):
        assert create_dish(**{field: value})[field] == value

    @pytest.mark.parametrize("field,value", [
        ("price", 999), ("price", 1500), ("price", 201_000), ("stock", -1), ("stock", 501),
        ("name", "A"), ("name", "x" * 61), ("category", "PIZZA")])
    def test_negative_invalid_field_returns_422(self, api, staff_headers, field, value):
        r = api.post("/dishes", json=dish_payload(**{field: value}), headers=staff_headers)
        check(r, 422, ERROR, "VALIDATION_ERROR", field)

    def test_negative_duplicate_name_ignores_case(self, api, staff_headers):
        r = api.post("/dishes", json=dish_payload(name="cƠM GÀ XỐI MỠ"), headers=staff_headers)
        check(r, 409, ERROR, "DUPLICATE_NAME", "name")

    def test_negative_broken_json_returns_400(self, api, staff_headers):
        headers = {**staff_headers, "Content-Type": "application/json"}
        check(api.post("/dishes", data="{name:", headers=headers), 400, ERROR, "INVALID_JSON")


class TestReq07UpdateDeleteDish:
    def test_positive_patch_changes_only_sent_field(self, api, staff_headers, create_dish):
        dish = create_dish()
        check(api.patch(f"/dishes/{dish['id']}", json={"price": 30_000}, headers=staff_headers), 200, DISH)
        saved = check(api.get(f"/dishes/{dish['id']}"), 200, DISH)
        assert saved == {**dish, "price": 30_000}

    def test_positive_delete_then_get_404(self, api, staff_headers, create_dish):
        dish = create_dish()
        check(api.delete(f"/dishes/{dish['id']}", headers=staff_headers), 204)
        check(api.get(f"/dishes/{dish['id']}"), 404, ERROR, "DISH_NOT_FOUND")

    def test_negative_delete_dish_in_pending_order_409(self, api, staff_headers, sv1_headers, create_dish, order):
        dish = create_dish()
        assert order(sv1_headers, [{"dish_id": dish["id"], "quantity": 1}]).status_code == 201
        check(api.delete(f"/dishes/{dish['id']}", headers=staff_headers), 409, ERROR, "DISH_IN_USE")
        check(api.get(f"/dishes/{dish['id']}"), 200, DISH)

    def test_negative_patch_unknown_dish_404(self, api, staff_headers):
        r = api.patch("/dishes/999999", json={"price": 30_000}, headers=staff_headers)
        check(r, 404, ERROR, "DISH_NOT_FOUND")
