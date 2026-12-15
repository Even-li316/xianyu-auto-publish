"""Minimal Chrome DevTools Protocol client (sync wrapper around websockets).

Connects to an already-running Chrome / Edge / Chromium with --remote-debugging-port,
reuses its logged-in profile, so no credentials ever touch this tool.
"""
import asyncio
import json
import urllib.request

import websockets


class Page:
    def __init__(self, ws_url, target_id, loop):
        self.ws_url = ws_url
        self.tid = target_id
        self.loop = loop
        self._id = 0
        self.ws = None

    # ---------- discovery ----------
    @staticmethod
    def _http(port, path, timeout=10):
        url = f"http://127.0.0.1:{port}{path}"
        return json.loads(urllib.request.urlopen(url, timeout=timeout).read().decode("utf-8"))

    @classmethod
    def list_pages(cls, port=9222):
        return [t for t in cls._http(port, "/json/list") if t.get("type") == "page"]

    @classmethod
    def pick(cls, needle="goofish.com", port=9222):
        for t in cls.list_pages(port):
            if needle in t.get("url", ""):
                return cls(t["webSocketDebuggerUrl"], t["id"], asyncio.new_event_loop())
        raise RuntimeError(
            f"no open tab matching {needle!r} on port {port}. "
            "Open a tab first (e.g. https://www.goofish.com/publish) in the debugging browser."
        )

    # ---------- low level ----------
    async def _connect(self):
        if self.ws is None:
            self.ws = await websockets.connect(self.ws_url, max_size=64 * 1024 * 1024)
        return self.ws

    async def _send(self, method, params=None, timeout=30):
        ws = await self._connect()
        self._id += 1
        mid = self._id
        await ws.send(json.dumps({"id": mid, "method": method, "params": params or {}}))
        while True:
            msg = json.loads(await asyncio.wait_for(ws.recv(), timeout=timeout))
            if msg.get("id") == mid:
                if "error" in msg:
                    raise RuntimeError(f"{method}: {msg['error']}")
                return msg.get("result", {})

    def send(self, method, params=None, timeout=30):
        return self.loop.run_until_complete(self._send(method, params, timeout))

    # ---------- convenience ----------
    def eval(self, expression, timeout=15):
        r = self.send(
            "Runtime.evaluate",
            {"expression": expression, "returnByValue": True, "awaitPromise": True},
            timeout=timeout,
        )
        if "exceptionDetails" in r:
            raise RuntimeError(f"JS error: {r['exceptionDetails'].get('text')}")
        return r.get("result", {}).get("value")

    def navigate(self, url, wait=8.0):
        self.send("Page.enable")
        self.send("Page.navigate", {"url": url})
        import time

        time.sleep(wait)

    def url(self):
        return self.eval("location.href")

    def text(self):
        return self.eval("(document.body.innerText||'').replace(/\\s+/g,' ')")

    def click_xy(self, x, y):
        for t in ("mousePressed", "mouseReleased"):
            self.send(
                "Input.dispatchMouseEvent",
                {"type": t, "x": x, "y": y, "button": "left", "clickCount": 1},
            )

    def type_text(self, text):
        self.send("Input.insertText", {"text": text})
