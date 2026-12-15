#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Publish one item to the Goofish (闲鱼) web publish page via CDP.

Known page quirks handled here (learned the hard way):
  * description box is a contenteditable div, not a textarea  -> Input.insertText
  * the category row only appears after images + description  -> wait, then open the ant-select
  * category / country are ant-design Select: dispatch synthetic events, don't click text
  * price box is input[placeholder="0.00"]
  * 发货方式 = 无需邮寄 (virtual goods / services)
  * an auth popup ("完成认证才可继续发布") means NOT published - report, don't retry blindly
"""
import base64
import json
import pathlib
import time

from .cdp import Page

PUBLISH_URL = "https://www.goofish.com/publish"

CATEGORY_SELECTOR = ".ant-select-item-option"


def _qs_center(page, js_selector_expr):
    return page.eval(
        "(() => {const e = %s; if(!e) return null; e.scrollIntoView({block:'center'});"
        "const r = e.getBoundingClientRect(); return {x: r.x + r.width/2, y: r.y + r.height/2};})()"
        % js_selector_expr
    )


def upload_images(page, images):
    b64s = [base64.b64encode(pathlib.Path(p).read_bytes()).decode() for p in images]
    js = """(async (b64s) => {
        const input = document.querySelector('input[type=file]');
        if (!input) return 'no-input';
        const dt = new DataTransfer();
        for (let i = 0; i < b64s.length; i++) {
          const r = await fetch('data:image/png;base64,' + b64s[i]);
          const b = await r.blob();
          dt.items.add(new File([b], 'img' + i + '.png', {type: b.type || 'image/png'}));
        }
        input.files = dt.files;
        input.dispatchEvent(new Event('change', {bubbles: true}));
        return 'ok';
    })""" + f"({json.dumps(b64s)})"
    return page.eval(js, timeout=90)


def fill_description(page, desc):
    center = _qs_center(page, "document.querySelector('[contenteditable=true]')")
    if not center:
        return None
    page.click_xy(center["x"], center["y"])
    time.sleep(1)
    page.type_text(desc)
    time.sleep(2)
    return page.eval(
        "(() => {const e = document.querySelector('[contenteditable=true]');"
        "return e ? (e.innerText || '').length : -1;})()"
    )


def select_option(page, label, opener_js):
    """Open an ant-design Select and choose `label` via synthetic events."""
    c = _qs_center(page, opener_js)
    if not c:
        return False
    page.click_xy(c["x"], c["y"])
    time.sleep(0.8)
    js = """(label => {
        const opts = [...document.querySelectorAll('%s')];
        const o = opts.find(e => (e.innerText || '').trim() === label);
        if (!o) return {ok: false, n: opts.length};
        ['mousedown','mouseup','click'].forEach(t =>
          o.dispatchEvent(new MouseEvent(t, {bubbles:true, cancelable:true, view:window})));
        return {ok: true};
    })(%s)""" % (CATEGORY_SELECTOR, json.dumps(label))
    r = page.eval(js)
    time.sleep(1.2)
    return bool(r and r.get("ok"))


def fill_price(page, price):
    c = _qs_center(
        page,
        "[...document.querySelectorAll('input')].filter(i => i.placeholder === '0.00')[0]",
    )
    if not c:
        return None
    page.click_xy(c["x"], c["y"])
    time.sleep(0.6)
    page.type_text(str(price))
    time.sleep(1.0)
    return page.eval(
        "[...document.querySelectorAll('input')].filter(i => i.placeholder === '0.00')[0]?.value || ''"
    )


def click_no_shipping(page):
    c = _qs_center(
        page,
        "[...document.querySelectorAll('div,span,label')].find(e => /^无需邮寄$/.test((e.innerText||'').trim()))",
    )
    if not c:
        return False
    page.click_xy(c["x"], c["y"])
    time.sleep(1.0)
    return True


def read_back(page):
    return page.eval(
        """(() => {
          const desc = document.querySelector('[contenteditable=true]');
          const price = [...document.querySelectorAll('input')].filter(i => i.placeholder === '0.00')[0];
          const cat = document.querySelector('[class*=categoryList]');
          return {
            desc_len: desc ? (desc.innerText || '').length : -1,
            price: price ? price.value : '',
            category_text: cat ? (cat.innerText || '').replace(/\\s+/g,' ').trim().slice(0, 120) : '',
          };
        })()"""
    )


def publish(spec, dry_run=False, port=9222, page=None):
    """Fill the Goofish publish form. Returns a JSON-serialisable report dict."""
    if page is None:
        page = Page.pick(spec.get("url_match", "goofish.com"), port=port)

    images = spec.get("images") or []
    report = {"status": "started", "dry_run": dry_run}

    page.navigate(spec.get("publish_url", PUBLISH_URL), wait=spec.get("page_wait", 12.0))

    if images:
        report["upload"] = upload_images(page, images)
        time.sleep(4)
    else:
        report["upload"] = "no-images"

    report["desc_len"] = fill_description(page, spec["description"])

    cat = spec.get("category")
    if cat:
        report["category_ok"] = select_option(
            page,
            cat,
            "[...document.querySelectorAll('[class*=categoryList]')][0] "
            "|| document.querySelector('.ant-select-selector')",
        )
        time.sleep(0.6)

    country = spec.get("country")
    if country:
        report["country_ok"] = select_option(
            page,
            country,
            "document.querySelectorAll('.ant-select-selector')[1] "
            "|| document.querySelector('.ant-select-selector')",
        )

    if spec.get("price") is not None:
        report["price"] = fill_price(page, spec["price"])
    if spec.get("no_shipping", True):
        report["no_shipping_ok"] = click_no_shipping(page)

    report["fields"] = read_back(page)

    if dry_run:
        report["status"] = "dry_run"
        return report

    btn = _qs_center(
        page,
        "(() => {const bs = [...document.querySelectorAll('button')].filter(e => "
        "/^发布$/.test((e.innerText||'').trim()));"
        " if (bs.length) return bs[bs.length - 1];"
        " const els = [...document.querySelectorAll('div,span')].filter(e => "
        "/^发布$/.test((e.innerText||'').trim()));"
        " return els.sort((a,b) => b.getBoundingClientRect().width - a.getBoundingClientRect().width)[0] || null;})()",
    )
    if not btn:
        report["status"] = "no_publish_button"
        return report
    page.click_xy(btn["x"], btn["y"])
    time.sleep(6)

    report["url"] = page.url()
    body = page.text() or ""
    if "item?id=" in report["url"]:
        report["status"] = "ok"
    elif "认证" in body or "扫码" in body:
        report["status"] = "need_auth"
    else:
        report["status"] = "unknown"
        report["page_tail"] = body[-200:]
    return report
