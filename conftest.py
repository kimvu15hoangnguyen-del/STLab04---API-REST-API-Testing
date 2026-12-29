"""Cấu hình chung cho test EduCanteen API: base URL, client có timeout, token, dữ liệu tự tạo và tự dọn."""
import itertools
import os
import uuid

import pytest
import requests
from jsonschema import validate

BASE_URL = os.environ.get("API_BASE", "http://127.0.0.1:8000")
TIMEOUT = 5            # giới hạn chờ của client (giây)
MAX_SECONDS = 0.5      # ngưỡng thời gian phản hồi theo REQ-12


class ApiClient(requests.Session):
    """requests.Session gắn sẵn base URL và timeout."""

    def request(self, method, path, **kwargs):
        kwargs.setdefault("timeout", TIMEOUT)
        return super().request(method, BASE_URL + path, **kwargs)


def check(r, status, schema=None, code=None, field=None):
    """Đủ lớp assertion: status, header, thời gian, JSON Schema, giá trị mã lỗi."""
    assert r.status_code == status, f"status {r.status_code} != {status}: {r.text[:200]}"
    assert r.elapsed.total_seconds() < MAX_SECONDS, "phản hồi chậm hơn 500 ms"
    if status == 204:
        assert r.content == b""
        return None
    assert r.headers["Content-Type"].startswith("application/json")
    body = r.json()
    if schema:
        validate(body, schema)
    if code:
        assert body["error"]["code"] == code
    if field:
        assert body["error"]["field"] == field
    return body


@pytest.fixture(scope="session")
def api():
    with ApiClient() as client:
        yield client


def account(role):
    email, password = os.environ.get(f"{role}_EMAIL"), os.environ.get(f"{role}_PASSWORD")
    if not email or not password:
        pytest.exit(f"Chưa đặt biến môi trường {role}_EMAIL / {role}_PASSWORD")
    return {"email": email, "password": password}


def bearer(api, role):
    r = api.post("/auth/login", json=account(role))
    assert r.status_code == 200, f"Không đăng nhập được {role}: {r.text}"
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture(scope="session")
def staff_headers(api):
    return bearer(api, "STAFF")


@pytest.fixture(scope="session")
def sv1_headers(api):
    return bearer(api, "SV1")


@pytest.fixture(scope="session")
def sv2_headers(api):
    return bearer(api, "SV2")


_counter = itertools.count(1)


def dish_payload(**changes):
    """Body hợp lệ, mỗi lần một tên món mới."""
    body = {"name": f"Món test {next(_counter)}-{uuid.uuid4().hex[:8]}",
            "category": "SNACK", "price": 25_000, "stock": 10}
    body.update(changes)
    return body


@pytest.fixture
def create_dish(api, staff_headers):
    """Factory: tạo món bằng API; sau test xóa các món đã tạo (kể cả khi test FAIL)."""
    ids = []

    def _create(**changes):
        r = api.post("/dishes", json=dish_payload(**changes), headers=staff_headers)
        assert r.status_code == 201, r.text
        ids.append(r.json()["id"])
        return r.json()

    yield _create
    for dish_id in ids:
        api.delete(f"/dishes/{dish_id}", headers=staff_headers)


@pytest.fixture
def order(api, staff_headers, create_dish):
    """Factory đặt món; sau test hủy đơn còn PENDING.

    Phụ thuộc create_dish nên được dọn TRƯỚC: hủy đơn xong mới xóa được món.
    """
    ids = []

    def _order(headers, items=None):
        if items is None:
            items = [{"dish_id": create_dish()["id"], "quantity": 1}]
        r = api.post("/orders", json={"items": items}, headers=headers)
        if r.status_code == 201:
            ids.append(r.json()["id"])
        return r

    yield _order
    for order_id in ids:
        current = api.get(f"/orders/{order_id}", headers=staff_headers).json()
        if current.get("status") == "PENDING":
            api.post(f"/orders/{order_id}/cancel", headers=staff_headers)
