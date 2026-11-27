import json
import os
import socket
import time
from pathlib import Path
from uuid import uuid4

from flask import Flask, Response, abort, g, jsonify, render_template, request
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest


app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 32 * 1024
catalog_file = Path(__file__).parent / "data" / "products.json"
products = {item["id"]: item for item in json.loads(catalog_file.read_text(encoding="utf-8"))}
pod_name = os.getenv("POD_NAME", socket.gethostname())

requests_total = Counter("flashscale_http_requests", "Completed store requests.", ["endpoint", "status_class"])
duration = Histogram(
    "flashscale_http_request_duration_seconds", "Time spent in Flask.", ["endpoint"],
    buckets=(.0025, .005, .01, .025, .05, .1, .25, .5, 1, 2.5, 5, 10),
)
business_endpoints = {"catalog", "sale", "detail", "catalog_api", "order_preview"}


@app.before_request
def start_timer():
    if request.endpoint in business_endpoints:
        g.started = time.perf_counter()


@app.after_request
def record_response(response):
    if "started" in g:
        duration.labels(request.endpoint).observe(time.perf_counter() - g.started)
        requests_total.labels(request.endpoint, f"{response.status_code // 100}xx").inc()
    return response


@app.template_filter("vnd")
def format_vnd(value):
    return f"{value:,}".replace(",", ".") + " ₫"


def selected_products(query="", sale_only=False):
    query = query.strip().casefold()
    return [
        item for item in products.values()
        if (not sale_only or item["sale_price"] is not None)
        and query in f"{item['name']} {item['category']} {item['spec']}".casefold()
    ]


@app.get("/")
def catalog():
    query = request.args.get("q", "")
    return render_template("store.html", title="Thiết bị điện tử", items=selected_products(query), query=query)


@app.get("/flash-sale")
def sale():
    return render_template("store.html", title="Flash Sale", items=selected_products(sale_only=True))


@app.get("/products/<code>")
def detail(code):
    item = products.get(code)
    if item is None:
        abort(404)
    return render_template("store.html", title=item["name"], items=[item])


@app.get("/api/products")
def catalog_api():
    return jsonify(selected_products(request.args.get("q", "")))


@app.post("/api/orders/preview")
def order_preview():
    payload = request.get_json(silent=True)
    cart = payload.get("items") if isinstance(payload, dict) else None
    if not isinstance(cart, dict) or not cart or len(cart) > len(products):
        return jsonify(error="Giỏ hàng trống hoặc sai định dạng."), 400
    total = 0
    units = 0
    for code, quantity in cart.items():
        if code not in products or type(quantity) is not int or not 1 <= quantity <= 99:
            return jsonify(error="Kiểm tra mã sản phẩm và số lượng (1–99)."), 400
        item = products[code]
        price = item["sale_price"] if item["sale_price"] is not None else item["price"]
        total += price * quantity
        units += quantity
    return jsonify(reference=uuid4().hex[:8].upper(), units=units, total_vnd=total)


@app.get("/healthz")
def live():
    return jsonify(status="ok")


@app.get("/readyz")
def ready():
    return jsonify(ready=bool(products)), 200 if products else 503


@app.get("/whoami")
def whoami():
    return Response(pod_name + "\n", mimetype="text/plain")


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), content_type=CONTENT_TYPE_LATEST)
