"""Smoke test against tests/mock_publish.html in a Chromium with remote debugging.

Usage:
    python tests/smoke_mock.py [--port 9222]

Requires a Chromium/Chrome already running with --remote-debugging-port=9222.
Opens a new tab at the mock page, runs the publisher in dry-run mode, then for real
(the mock's 发布 button only changes the URL), and prints the reports.
"""
import argparse
import json
import pathlib
import sys
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from xianyu_auto_publish.publish import publish  # noqa: E402


def open_mock(port):
    url = (ROOT / "tests" / "mock_publish.html").as_uri()
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/json/new?{url}", method="PUT")
    return json.loads(urllib.request.urlopen(req, timeout=15).read().decode())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=9222)
    a = ap.parse_args()

    open_mock(a.port)
    img = str(ROOT / "tests" / "sample.png")
    spec = {
        "url_match": "mock_publish",
        "publish_url": (ROOT / "tests" / "mock_publish.html").as_uri(),
        "page_wait": 3.0,
        "images": [img],
        "description": "测试描述：整理好的电子资料一份，付款后发链接。",
        "category": "电子资料",
        "price": "19",
        "no_shipping": True,
    }

    r1 = publish(spec, dry_run=True, port=a.port)
    print("DRY  ->", json.dumps(r1, ensure_ascii=False))
    assert r1["status"] == "dry_run", r1
    assert r1["desc_len"] > 0, "description not filled"
    assert r1["fields"]["price"] in ("19", "19.00"), r1["fields"]
    assert "电子资料" in r1["fields"]["category_text"], r1["fields"]

    r2 = publish(spec, dry_run=False, port=a.port)
    print("REAL ->", json.dumps(r2, ensure_ascii=False))
    assert r2["status"] == "ok", r2
    print("SMOKE OK")


if __name__ == "__main__":
    main()
