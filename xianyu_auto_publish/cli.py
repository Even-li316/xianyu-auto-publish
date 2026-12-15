"""CLI for xianyu-auto-publish."""
import argparse
import json
import sys

from .cdp import Page
from .publish import publish


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="xianyu-publish",
        description="Publish a listing to Goofish (闲鱼) through your own browser (CDP).",
    )
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("publish", help="fill (and optionally submit) the publish form")
    p.add_argument("--spec", required=True, help="JSON file: {images, description, category, price, ...}")
    p.add_argument("--port", type=int, default=9222, help="Chrome/Edge remote debugging port")
    p.add_argument("--dry-run", action="store_true", help="fill everything, do not click 发布")
    p.add_argument("--pretty", action="store_true", help="indent the JSON report")

    l = sub.add_parser("pages", help="list open tabs in the debugging browser")
    l.add_argument("--port", type=int, default=9222)

    args = ap.parse_args(argv)

    if args.cmd == "pages":
        for t in Page.list_pages(args.port):
            print(t["id"], t.get("url", "")[:120])
        return 0

    with open(args.spec, encoding="utf-8") as f:
        spec = json.load(f)
    report = publish(spec, dry_run=args.dry_run, port=args.port)
    print(json.dumps(report, ensure_ascii=False, indent=2 if args.pretty else None))
    return 0 if report.get("status") in ("ok", "dry_run") else 1


if __name__ == "__main__":
    sys.exit(main())
