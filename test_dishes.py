"""API test REQ-01 đến REQ-03. Quy ước: lớp TestReqNN..., hàm test_positive_/negative_/edge_..."""
import pytest

from conftest import check
from schemas import DISH, DISH_PAGE, ERROR


class TestReq01Pagination:
    def test_positive_default_page_has_5_items(self, api):
        r = api.get("/dishes")                                          # Act
        body = check(r, 200, DISH_PAGE)                                 # Assert
        assert (body["page"], body["limit"], len(body["items"])) == (1, 5, 5)
        assert body["total_pages"] == -(-body["total"] // 5)

    def test_positive_second_page_has_different_items(self, api):
        first = check(api.get("/dishes"), 200, DISH_PAGE)
        second = check(api.get("/dishes", params={"page": 2}), 200, DISH_PAGE)
        assert not {d["id"] for d in first["items"]} & {d["id"] for d in second["items"]}

    @pytest.mark.parametrize("limit", [1, 20])
    def test_edge_limit_boundaries(self, api, limit):
        body = check(api.get("/dishes", params={"limit": limit}), 200, DISH_PAGE)
        assert body["limit"] == limit
        assert len(body["items"]) == min(limit, body["total"])

    def test_edge_page_beyond_last_is_empty(self, api):
        body = check(api.get("/dishes", params={"page": 999}), 200, DISH_PAGE)
        assert body["items"] == []

    @pytest.mark.parametrize("field,value", [
        ("page", "0"), ("page", "abc"), ("limit", "0"), ("limit", "21"), ("limit", "abc"), ("limit", "")])
    def test_negative_invalid_paging_returns_422(self, api, field, value):
        check(api.get("/dishes", params={field: value}), 422, ERROR, "INVALID_PARAM", field)


class TestReq02Filter:
    @pytest.mark.parametrize("category", ["RICE", "noodle", "Drink", "SNACK"])
    def test_positive_filter_category_case_insensitive(self, api, category):
        body = check(api.get("/dishes", params={"category": category, "limit": 20}), 200, DISH_PAGE)
        assert body["items"]
        assert {d["category"] for d in body["items"]} == {category.upper()}

    def test_edge_available_true_excludes_out_of_stock(self, api, create_dish):
        sold_out = create_dish(stock=0, category="DRINK")
        body = check(api.get("/dishes", params={"category": "DRINK", "available": "true", "limit": 20}),
                     200, DISH_PAGE)
        assert all(d["stock"] > 0 for d in body["items"])
        assert sold_out["id"] not in [d["id"] for d in body["items"]]

    def test_negative_unknown_category_returns_422(self, api):
        check(api.get("/dishes", params={"category": "PIZZA"}), 422, ERROR, "INVALID_PARAM", "category")


class TestReq03DishDetail:
    def test_positive_detail_matches_seed_data(self, api):
        body = check(api.get("/dishes/1"), 200, DISH)
        assert (body["name"], body["price"], body["category"]) == ("Cơm gà xối mỡ", 35_000, "RICE")

    @pytest.mark.parametrize("stock,available", [(0, False), (1, True)])
    def test_edge_available_follows_stock(self, api, create_dish, stock, available):
        dish = create_dish(stock=stock)
        body = check(api.get(f"/dishes/{dish['id']}"), 200, DISH)
        assert body["available"] is available

    def test_negative_unknown_id_returns_404(self, api):
        check(api.get("/dishes/999999"), 404, ERROR, "DISH_NOT_FOUND")

    @pytest.mark.parametrize("dish_id", ["abc", "-1", "1.5"])
    def test_negative_non_numeric_id_returns_422(self, api, dish_id):
        check(api.get(f"/dishes/{dish_id}"), 422, ERROR, "INVALID_PARAM", "id")
