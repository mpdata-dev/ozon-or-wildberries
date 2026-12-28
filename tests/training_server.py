"""Учебный MCP-сервер mpdata 7.0.4 с выдуманными наушниками. Ключ не нужен, кредиты не тратятся.

Запуск: python3 tests/training_server.py [порт]
Потом:  MPDATA_BASE_URL=http://127.0.0.1:<порт> claude --plugin-dir .
"""

import json
import sys
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).parent
TOOLS = json.loads((HERE / "tools.json").read_text(encoding="utf-8"))
TRAINING = json.loads((HERE / "training.json").read_text(encoding="utf-8"))
DEFAULT_PORT = 18715
LISTING_HIDES = {
    "ozon": ("price", "special_price_for", "brand", "seller", "characteristics", "condition", "image_urls"),
    "wb": ("characteristics", "condition", "image_urls"),
}


def failure(status, code, detail):
    return {"type": f"https://mpdata.dev/docs/errors#{code}", "status": status, "code": code, "detail": detail,
            "credits_charged": 0}


def search(market, products):
    """Повторяет выдачу: на Ozon в ней нет цены для всех."""
    hidden = LISTING_HIDES[market]
    rows = [{k: v for k, v in p.items() if k not in hidden} for p in products]
    if market == "ozon":
        for row in rows:
            row["unknown"] = {"price": "not_loaded", "special_price_for": "not_loaded", "brand": "not_loaded"}
    return {"returned_count": len(rows), "products": rows, "products_complete": True, "next_cursor": None}


def answer(tool, args):
    market = args.get("marketplace")
    products = TRAINING[market]["products"]
    known = {p["id"]: p for p in products}
    if tool == "search_products":
        body = search(market, products)
    elif tool in ("get_products", "get_prices"):
        ids = args["product_ids"]
        hidden = () if "image_urls" in args.get("include", ()) else ("image_urls",)
        body = {"products": [{k: v for k, v in known[i].items() if k not in hidden} for i in ids if i in known],
                "errors": [{"id": i, "code": "not_found"} for i in ids if i not in known], "not_read": []}
    elif tool == "get_reviews" and args["product_id"] in TRAINING["reviews"]:
        body = json.loads(json.dumps(TRAINING["reviews"][args["product_id"]]))
        top = args.get("max_rating", 5)
        body["reviews"] = [r for r in body["reviews"] if r["rating"] <= top]
        body["returned_count"] = len(body["reviews"])
        body["summary"]["matching_count"] = sum(n for stars, n in body["summary"]["by_rating"].items() if int(stars) <= top)
    elif tool == "get_variants" and args["product_id"] in known:
        body = {"returned_count": 1, "products": [known[args["product_id"]]], "next_cursor": None}
    else:
        return failure(404, "not_found", "There is no such id on this marketplace.")
    return body | {"meta": {"marketplace": market, "region": "Moscow", "currency": "RUB",
                            "fetched_at": f"{datetime.now(timezone.utc):%Y-%m-%dT%H:%M:%SZ}"}}


def reply(call):
    if call["method"] == "initialize":
        return {"protocolVersion": call["params"]["protocolVersion"], "capabilities": {"tools": {}},
                "serverInfo": {"name": "mpdata", "version": "7.0.4"}}
    if call["method"] == "tools/list":
        return {"tools": TOOLS}
    if call["method"] == "tools/call":
        print(call["params"]["name"], json.dumps(call["params"].get("arguments"), ensure_ascii=False), flush=True)
        body = answer(call["params"]["name"], call["params"].get("arguments") or {})
        failed = "code" in body
        result = {"content": [{"type": "text", "text": json.dumps(body, ensure_ascii=False)}], "isError": failed}
        return result if failed else result | {"structuredContent": body}
    return {}


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def do_POST(self):
        call = json.loads(self.rfile.read(int(self.headers["content-length"])))
        if "id" not in call:
            return self.send(202, b"")
        body = {"jsonrpc": "2.0", "id": call["id"], "result": reply(call)}
        return self.send(200, json.dumps(body, ensure_ascii=False).encode())

    def do_GET(self):
        self.send(405, b"")

    def send(self, status, data):
        self.send_response(status)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_PORT
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
