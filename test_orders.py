"""API test REQ-08 đến REQ-12: đặt món, tồn kho, quyền sở hữu đơn, trạng thái và hợp đồng chung."""
import pytest

from conftest import check
from schemas import DISH_PAGE, ERROR, ORDER


def stock_of(api, dish):
    return api.get(f"/dishes/{dish['id']}").json()["stock"]


def line(dish, quantity=1):
    return {"dish_id": dish["id"], "quantity": quantity}


class TestReq08CreateOrder:
    def test_positive_order_totals_and_location(self, api, sv1_headers, create_dish, order):
        a, b = create_dish(price=35_000), create_dish(price=15_000)          # Arrange
        r = order(sv1_headers, [line(a, 2), line(b, 1)])                     # Act
        body = check(r, 201, ORDER)                                          # Assert
        assert r.headers["Location"] == f"/orders/{body['id']}"
        assert [x["line_total"] for x in body["items"]] == [70_000, 15_000]
        assert (body["total"], body["status"], body["student_id"]) == (85_000, "PENDING", 1)

    @pytest.mark.parametrize("quantity", [1, 10])
    def test_edge_quantity_boundaries(self, sv1_headers, create_dish, order, quantity):
        r = order(sv1_headers, [line(create_dish(), quantity)])
        assert check(r, 201, ORDER)["total"] == 25_000 * quantity

    def test_edge_five_lines_accepted(self, sv1_headers, create_dish, order):
        r = order(sv1_headers, [line(create_dish()) for _ in range(5)])
        assert len(check(r, 201, ORDER)["items"]) == 5

    @pytest.mark.parametrize("items", [
        [], [{"dish_id": 1, "quantity": 0}], [{"dish_id": 1, "quantity": 11}],
        [{"dish_id": 1, "quantity": 1}, {"dish_id": 1, "quantity": 1}],
        [{"dish_id": i, "quantity": 1} for i in range(1, 7)], None])
    def test_negative_invalid_items_returns_422(self, sv1_headers, order, items):
        r = order(sv1_headers, items if items is not None else "abc")
        check(r, 422, ERROR, "VALIDATION_ERROR", "items")

    def test_negative_auth_staff_cannot_order(self, staff_headers, order):
        check(order(staff_headers, [{"dish_id": 1, "quantity": 1}]), 403, ERROR, "FORBIDDEN")


class TestReq09Stock:
    def test_positive_order_reduces_stock(self, api, sv1_headers, create_dish, order):
        dish = create_dish(stock=10)
        check(order(sv1_headers, [line(dish, 3)]), 201, ORDER)
        assert stock_of(api, dish) == 7

    def test_edge_order_exact_remaining_stock(self, api, sv1_headers, create_dish, order):
        dish = create_dish(stock=2)
        check(order(sv1_headers, [line(dish, 2)]), 201, ORDER)
        assert stock_of(api, dish) == 0

    def test_negative_over_stock_returns_409(self, api, sv1_headers, create_dish, order):
        dish = create_dish(stock=2)
        body = check(order(sv1_headers, [line(dish, 3)]), 409, ERROR, "OUT_OF_STOCK")
        assert body["error"]["dish_id"] == dish["id"]
        assert stock_of(api, dish) == 2

    def test_negative_over_stock_keeps_all_stock(self, api, sv1_headers, create_dish, order):
        enough, short = create_dish(stock=5), create_dish(stock=1)
        body = check(order(sv1_headers, [line(enough, 2), line(short, 3)]), 409, ERROR, "OUT_OF_STOCK")
        assert body["error"]["dish_id"] == short["id"]
        assert (stock_of(api, enough), stock_of(api, short)) == (5, 1)

    def test_negative_unknown_dish_keeps_stock(self, api, sv1_headers, create_dish, order):
        dish = create_dish(stock=5)
        r = order(sv1_headers, [line(dish, 2), {"dish_id": 999999, "quantity": 1}])
        check(r, 404, ERROR, "DISH_NOT_FOUND")
        assert stock_of(api, dish) == 5


class TestReq10OrderOwnership:
    @pytest.mark.parametrize("viewer", ["sv1_headers", "staff_headers"])
    def test_positive_auth_owner_and_staff_can_view(self, api, request, sv1_headers, order, viewer):
        created = order(sv1_headers).json()
        body = check(api.get(f"/orders/{created['id']}", headers=request.getfixturevalue(viewer)), 200, ORDER)
        assert body == created

    def test_negative_auth_other_student_gets_403(self, api, sv1_headers, sv2_headers, order):
        oid = order(sv1_headers).json()["id"]
        check(api.get(f"/orders/{oid}", headers=sv2_headers), 403, ERROR, "FORBIDDEN")

    def test_negative_auth_no_token_gets_401(self, api, sv1_headers, order):
        oid = order(sv1_headers).json()["id"]
        check(api.get(f"/orders/{oid}"), 401, ERROR, "UNAUTHORIZED")

    def test_negative_unknown_order_404(self, api, sv1_headers):
        check(api.get("/orders/999999", headers=sv1_headers), 404, ERROR, "ORDER_NOT_FOUND")


class TestReq11Cancel:
    def test_positive_owner_cancel_returns_stock(self, api, sv1_headers, create_dish, order):
        dish = create_dish(stock=5)
        oid = order(sv1_headers, [line(dish, 2)]).json()["id"]
        body = check(api.post(f"/orders/{oid}/cancel", headers=sv1_headers), 200, ORDER)
        assert body["status"] == "CANCELLED"
        assert stock_of(api, dish) == 5

    def test_edge_cancel_twice_returns_409_stock_once(self, api, sv1_headers, create_dish, order):
        dish = create_dish(stock=5)
        oid = order(sv1_headers, [line(dish, 2)]).json()["id"]
        check(api.post(f"/orders/{oid}/cancel", headers=sv1_headers), 200, ORDER)
        check(api.post(f"/orders/{oid}/cancel", headers=sv1_headers), 409, ERROR, "INVALID_STATUS")
        assert stock_of(api, dish) == 5

    def test_negative_auth_other_student_cannot_cancel(self, api, sv1_headers, sv2_headers, create_dish, order):
        dish = create_dish(stock=5)
        oid = order(sv1_headers, [line(dish, 2)]).json()["id"]
        check(api.post(f"/orders/{oid}/cancel", headers=sv2_headers), 403, ERROR, "FORBIDDEN")
        assert api.get(f"/orders/{oid}", headers=sv1_headers).json()["status"] == "PENDING"
        assert stock_of(api, dish) == 3

    def test_negative_cancel_preparing_returns_409(self, api, staff_headers, sv1_headers, order):
        oid = order(sv1_headers).json()["id"]
        api.patch(f"/orders/{oid}/status", json={"status": "PREPARING"}, headers=staff_headers)
        check(api.post(f"/orders/{oid}/cancel", headers=sv1_headers), 409, ERROR, "INVALID_STATUS")


class TestReq12StatusAndContract:
    def test_positive_status_pending_preparing_done(self, api, staff_headers, sv1_headers, order):
        oid = order(sv1_headers).json()["id"]
        for status in ("PREPARING", "DONE"):
            r = api.patch(f"/orders/{oid}/status", json={"status": status}, headers=staff_headers)
            assert check(r, 200, ORDER)["status"] == status
        assert api.get(f"/orders/{oid}", headers=sv1_headers).json()["status"] == "DONE"

    def test_negative_skip_step_returns_409(self, api, staff_headers, sv1_headers, order):
        oid = order(sv1_headers).json()["id"]
        r = api.patch(f"/orders/{oid}/status", json={"status": "DONE"}, headers=staff_headers)
        check(r, 409, ERROR, "INVALID_TRANSITION", "status")

    def test_negative_auth_student_cannot_change_status(self, api, sv1_headers, order):
        oid = order(sv1_headers).json()["id"]
        r = api.patch(f"/orders/{oid}/status", json={"status": "PREPARING"}, headers=sv1_headers)
        check(r, 403, ERROR, "FORBIDDEN")

    @pytest.mark.parametrize("body", [{}, {"status": None}])
    def test_edge_done_order_without_status_returns_409(self, api, staff_headers, sv1_headers, order, body):
        oid = order(sv1_headers).json()["id"]
        for status in ("PREPARING", "DONE"):
            api.patch(f"/orders/{oid}/status", json={"status": status}, headers=staff_headers)
        r = api.patch(f"/orders/{oid}/status", json=body, headers=staff_headers)
        check(r, 409, ERROR, "INVALID_TRANSITION")
        assert api.get(f"/orders/{oid}", headers=staff_headers).json()["status"] == "DONE"

    @pytest.mark.parametrize("method,path,kwargs", [
        ("GET", "/dishes", {"params": {"limit": "abc"}}),
        ("GET", "/dishes", {"params": {"limit": "2.5"}}),
        ("GET", "/dishes", {"params": {"page": "²"}}),
        ("GET", "/dishes/%C2%B2", {}),
        ("POST", "/auth/login", {"data": "{", "headers": {"Content-Type": "application/json"}}),
        ("POST", "/auth/login", {"data": "x", "headers": {"Content-Type": "text/plain"}}),
        ("POST", "/auth/login", {"json": [1, 2]})])
    def test_negative_bad_request_never_5xx(self, api, method, path, kwargs):
        r = api.request(method, path, **kwargs)
        assert 400 <= r.status_code < 500, f"{r.status_code}: {r.text}"
        check(r, r.status_code, ERROR)
        assert "Traceback" not in r.text

    def test_positive_read_contract_json_and_fast(self, api):
        check(api.get("/dishes"), 200, DISH_PAGE)
