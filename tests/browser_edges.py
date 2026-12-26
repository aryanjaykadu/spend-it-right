"""Things people do to a web page by accident, in a real browser. Start the server first, then: python tests/browser_edges.py"""
import os
from playwright.sync_api import sync_playwright

URL = os.environ.get("APP_URL", "http://127.0.0.1:8000")


def main():
    errors = []
    with sync_playwright() as p:
        b = p.chromium.launch(channel="msedge"); c = b.new_context(viewport=dict(width=1440, height=900)); g = c.new_page()
        g.on("pageerror", lambda e: errors.append(str(e)))
        idle = lambda: g.wait_for_function("document.getElementById('load').hidden", timeout=90_000)
        ok = lambda name, x: print(("ok   " if x else "FAIL ") + name, flush=True) or x or errors.append(name)
        snack = lambda: g.locator(".snack").inner_text()
        g.goto(URL); g.wait_for_selector(".shapes")
        g.locator("#text textarea").fill("   "); g.click("[data-a=make]"); ok("an empty brief is explained", "Write a short brief" in snack())
        g.locator("#text textarea").fill("Gaming headset for students. <img src=x onerror=window.hacked=1> Tech reviews.")
        for bad in ("0", "abc", "-5", "10", "999999999999"):
            g.locator("#budget input").fill(bad); g.click("[data-a=make]"); g.wait_for_timeout(100); ok(f"budget {bad!r} is refused", "between" in snack())
        g.locator("#budget input").fill("8 lakh"); g.locator("[data-a=make]").dblclick(); g.wait_for_selector("text=Who to pay", timeout=90_000); idle()
        ok("budget typed as 8 lakh works", "8,00,000" in g.inner_text("#bar")); ok("html in a brief stays text", not g.evaluate("window.hacked"))
        name = g.locator(".who .nm").first.inner_text() if g.locator(".who .nm").count() else ""
        g.reload(); g.wait_for_selector("text=Who to pay", timeout=20_000); idle(); ok("the plan survives a refresh", "8,00,000" in g.inner_text("#bar") and name in g.inner_text("#view"))
        n = g.locator("#log .me").count(); g.locator("#msg input").fill("   "); g.click("#send"); ok("an empty message is not sent", g.locator("#log .me").count() == n)
        g.locator("#msg input").fill("x" * 1100); g.click("#send"); ok("a very long message is refused and kept", "1,000" in snack() and len(g.locator("#msg input").input_value()) == 1100)
        g.locator("#msg input").fill("<b>hi</b>"); g.click("#send"); g.wait_for_timeout(1500); ok("html in chat stays text", g.locator("#log b").count() == 0)
        g.click("#float [data-a=approve]"); g.click("#yes"); g.wait_for_selector("#float [data-a=open]", timeout=20_000); idle(); g.reload(); g.wait_for_selector("text=Who to pay", timeout=20_000); idle()
        ok("the approval survives a refresh", g.locator("#float [data-a=open]").count() == 1)
        c.route("**/api/say", lambda r: r.abort()); g.locator("#msg input").fill("budget 6 lakh"); g.click("#send"); g.wait_for_timeout(600); ok("a stopped server is explained in chat", "not answering" in g.inner_text("#log")); c.unroute("**/api/say")
        ok("and the page still works after it", g.evaluate("!document.getElementById('send').disabled"))
        for w in (320, 768, 1024):
            g.set_viewport_size(dict(width=w, height=700)); g.wait_for_timeout(250)
            for t in ("plan", "record"): g.click(f".nav[data-t={t}]"); idle(); ok(f"{t} fits a {w} px screen", g.evaluate("document.documentElement.scrollWidth") <= w)
        g.evaluate("localStorage.setItem('look','{broken')"); g.evaluate("sessionStorage.setItem('plan','gone')"); g.reload(); g.wait_for_selector(".shapes", timeout=20_000); ok("damaged saved settings do no harm", True); b.close()
    print("problems:", errors or "none"); assert not errors


if __name__ == "__main__":
    main()
