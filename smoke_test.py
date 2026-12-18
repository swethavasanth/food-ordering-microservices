"""End-to-end check through the gateway. Run after the services are up:  python smoke_test.py
Use another gateway:  python smoke_test.py https://your-gateway.onrender.com
"""
import sys
import time

import requests

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:5000").rstrip("/")
TIMEOUT = 90
failures = 0


def check(label, condition, detail=""):
    global failures
    print(("PASS  " if condition else "FAIL  ") + label + (f"  {detail}" if not condition else ""))
    failures += 0 if condition else 1


def call(method, path, **kw):
    return requests.request(method, BASE + path, timeout=TIMEOUT, **kw)


h = call("GET", "/api/health").json()
check("all 8 services healthy", h["overall"] == "ok", str(h["services"]))

email = f"asha{int(time.time())}@example.com"
r = call("POST", "/api/users", json={"name": "Asha", "email": email})
check("create user", r.status_code == 201 and r.json()["message"] == "User created", r.text)
uid = r.json()["id"]
check("duplicate email rejected", call("POST", "/api/users", json={"name": "A", "email": email}).status_code == 409)

rest = call("GET", "/api/restaurants").json()
check("restaurants listed", len(rest) >= 3)
menu = call("GET", "/api/menu", params={"restaurant_id": 1}).json()
check("menu for restaurant 1", len(menu) == 2)

check("empty cart cannot be ordered", call("POST", "/api/orders", json={"user_id": uid}).status_code == 400)
call("POST", f"/api/cart/{uid}/items", json={"menu_item_id": menu[0]["id"], "quantity": 2})
cart = call("POST", f"/api/cart/{uid}/items", json={"menu_item_id": menu[1]["id"]}).json()
expected = sum(i["unit_price"] * i["quantity"] for i in cart["items"])
check("cart total", cart["total"] == expected and expected > 0, str(cart))

order = call("POST", "/api/orders", json={"user_id": uid})
check("place order", order.status_code == 201, order.text)
oid = order.json()["id"]
check("cart emptied after order", call("GET", f"/api/cart/{uid}").json()["items"] == [])

check("payment pending before paying", call("GET", f"/api/payments/{oid}").json()["status"] == "Pending")
p = call("POST", "/api/payments", json={"order_id": oid})
check("demo payment", p.status_code == 201 and p.json()["amount"] == order.json()["total"], p.text)

check("tracking starts at Placed", call("GET", f"/api/tracking/{oid}").json()["status"] == "Placed")
check("bad status rejected", call("PUT", f"/api/tracking/{oid}", json={"status": "Flying"}).status_code == 400)
call("PUT", f"/api/tracking/{oid}", json={"status": "Out for delivery"})
s = call("GET", f"/api/orders/{oid}/summary").json()
check("summary combines four services",
      s["order"]["id"] == oid and s["payment"]["status"] == "Paid (Demo)"
      and s["tracking"]["status"] == "Out for delivery" and s["delivery"]["partner"] == "Demo Partner", str(s))

check("unknown route gives 404", call("GET", "/api/nothing").status_code == 404)
print("\n" + ("All checks passed." if not failures else f"{failures} check(s) failed."))
sys.exit(1 if failures else 0)
