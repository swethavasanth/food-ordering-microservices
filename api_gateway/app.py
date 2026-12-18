"""API Gateway (port 5000) - the single entry point for clients.

  /api/users/...        -> User Service       (5001)
  /api/restaurants/...  -> Restaurant Service (5002)
  /api/menu/...         -> Menu Service       (5003)
  /api/cart/...         -> Cart Service       (5004)
  /api/orders/...       -> Order Service      (5005)
  /api/payments/...     -> Payment Service    (5006)
  /api/tracking/...     -> Tracking Service   (5007)
  /api/delivery/...     -> Delivery Service   (5008)

The gateway has no database and no business rules. It only routes, and it
returns a clear 503 when a service is down. The one extra route,
GET /api/orders/<id>/summary, combines four services into one answer.
"""
import os
from concurrent.futures import ThreadPoolExecutor

import requests
from flask import Flask, Response, jsonify, request

TIMEOUT = float(os.environ.get("REQUEST_TIMEOUT", "5"))

SERVICES = {
    "users":       ("USER_SERVICE_URL",       "http://127.0.0.1:5001"),
    "restaurants": ("RESTAURANT_SERVICE_URL", "http://127.0.0.1:5002"),
    "menu":        ("MENU_SERVICE_URL",       "http://127.0.0.1:5003"),
    "cart":        ("CART_SERVICE_URL",       "http://127.0.0.1:5004"),
    "orders":      ("ORDER_SERVICE_URL",      "http://127.0.0.1:5005"),
    "payments":    ("PAYMENT_SERVICE_URL",    "http://127.0.0.1:5006"),
    "tracking":    ("TRACKING_SERVICE_URL",   "http://127.0.0.1:5007"),
    "delivery":    ("DELIVERY_SERVICE_URL",   "http://127.0.0.1:5008"),
}
URLS = {name: os.environ.get(env, default).rstrip("/") for name, (env, default) in SERVICES.items()}

app = Flask(__name__)

HOME = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Food Ordering - API Gateway</title>
<style>body{font-family:Arial,sans-serif;max-width:760px;margin:2rem auto;padding:0 1rem;color:#1b1b1b}
h1{color:#bc2025}code{background:#f4f6f8;padding:2px 6px}li{margin:.3rem 0}
.ok{color:#2e7d32}.down{color:#bc2025}</style></head><body>
<h1>Food Ordering - API Gateway</h1>
<p>Every request below goes <b>browser &rarr; gateway &rarr; service</b>.</p>
<h2>Restaurants (from the Restaurant Service)</h2><ul id="r">loading...</ul>
<h2>Service health</h2><ul id="h">loading...</ul>
<h2>Try these</h2><ul>
<li><a href="/api/restaurants">/api/restaurants</a></li>
<li><a href="/api/menu?restaurant_id=1">/api/menu?restaurant_id=1</a></li>
<li><a href="/api/users">/api/users</a></li>
<li><a href="/api/health">/api/health</a></li></ul>
<script>
fetch('/api/restaurants').then(r=>r.json()).then(d=>{
 document.getElementById('r').innerHTML=d.map(x=>'<li><b>'+x.name+'</b> - '+x.location+'</li>').join('')})
 .catch(()=>{document.getElementById('r').textContent='Restaurant service is not reachable'});
fetch('/api/health').then(r=>r.json()).then(d=>{
 document.getElementById('h').innerHTML=Object.entries(d.services).map(([k,v])=>
 '<li>'+k+': <span class="'+(v=='ok'?'ok':'down')+'">'+v+'</span></li>').join('')});
</script></body></html>"""


@app.get("/")
def home():
    return Response(HOME, mimetype="text/html")


def _check(item):
    name, url = item
    try:
        r = requests.get(f"{url}/health", timeout=TIMEOUT)
        return name, "ok" if r.ok else f"error {r.status_code}"
    except requests.RequestException:
        return name, "down"


@app.get("/api/health")
def health():
    # Checked in parallel. This also wakes up sleeping free-tier services.
    with ThreadPoolExecutor(max_workers=len(URLS)) as pool:
        results = dict(pool.map(_check, URLS.items()))
    overall = "ok" if all(v == "ok" for v in results.values()) else "degraded"
    return jsonify(gateway="ok", overall=overall, services=results)


@app.get("/api/orders/<int:order_id>/summary")
def order_summary(order_id):
    """Combine four services into one response (a 'proxy microservice' idea)."""
    parts = {}
    for key, service in (("order", "orders"), ("payment", "payments"),
                         ("tracking", "tracking"), ("delivery", "delivery")):
        try:
            r = requests.get(f"{URLS[service]}/{order_id}", timeout=TIMEOUT)
            parts[key] = r.json() if r.status_code < 500 else {"error": f"{service} service error"}
            if key == "order" and r.status_code == 404:
                return jsonify(error="Order not found"), 404
        except requests.RequestException:
            parts[key] = {"error": f"{service} service unavailable"}
    return jsonify(parts)


@app.route("/api/<service>", defaults={"rest": ""}, methods=["GET", "POST", "PUT", "DELETE", "PATCH"])
@app.route("/api/<service>/<path:rest>", methods=["GET", "POST", "PUT", "DELETE", "PATCH"])
def proxy(service, rest):
    if service not in URLS:
        return jsonify(error=f"Unknown route /api/{service}", routes=sorted(URLS)), 404
    target = f"{URLS[service]}/{rest}"
    headers = {"Content-Type": request.headers["Content-Type"]} if request.headers.get("Content-Type") else {}
    try:
        r = requests.request(request.method, target, params=request.args,
                             data=request.get_data(), headers=headers, timeout=TIMEOUT)
    except requests.Timeout:
        return jsonify(error=f"{service} service timed out"), 504
    except requests.RequestException:
        return jsonify(error=f"{service} service is unavailable"), 503
    return Response(r.content, status=r.status_code,
                    content_type=r.headers.get("Content-Type", "application/json"))


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
