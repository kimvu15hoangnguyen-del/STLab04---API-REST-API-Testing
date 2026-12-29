"""Minh chứng cho Phần 3: gửi request thật vào API (bật riêng ở cổng 8300)."""
from concurrent.futures import ThreadPoolExecutor

from api_server import start_server, stop_server
from conftest import account
import requests


def run(module):
    base = "http://127.0.0.1:8300"
    server = start_server(module, 8300, quiet=True)

    def call(method, path, **kw):
        return requests.request(method, base + path, timeout=5, **kw)

    def auth(role):
        token = call("POST", "/auth/login", json=account(role)).json()["access_token"]
        return {"Authorization": f"Bearer {token}"}

    try:
        sv1, sv2 = auth("SV1"), auth("SV2")
        one = {"items": [{"dish_id": 1, "quantity": 1}]}
        a, b = (call("POST", "/orders", json=one, headers=sv1) for _ in range(2))
        print(f"3.1 bấm 2 lần: {a.status_code}, {b.status_code}; id {a.json()['id']} và {b.json()['id']}; "
              f"tồn món 1: {call('GET', '/dishes/1').json()['stock']} (gốc 20)")
        flan = {"items": [{"dish_id": 10, "quantity": 2}]}       # gốc còn 2: mua hết cùng lúc
        with ThreadPoolExecutor(2) as pool:
            codes = list(pool.map(lambda h: call("POST", "/orders", json=flan, headers=h).status_code, [sv1, sv2]))
        print(f"3.2 tranh suất cuối: {sorted(codes)}; tồn flan: {call('GET', '/dishes/10').json()['stock']}")
        oid = a.json()["id"]
        print(f"3.3 SV2 GET đơn SV1: {call('GET', f'/orders/{oid}', headers=sv2).status_code}; "
              f"SV2 hủy đơn SV1: {call('POST', f'/orders/{oid}/cancel', headers=sv2).status_code}")
        for q in ("limit=", "limit=abc"):
            r = call("GET", f"/dishes?{q}")
            print(f"3.4 GET /dishes?{q}: {r.status_code} {r.json().get('error', {}).get('code', '')}")
    finally:
        stop_server(server)
