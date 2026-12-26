"""Clicks through the whole app in a real browser (Microsoft Edge). Start the server first, then: python tests/walkthrough.py [folder for pictures]"""
import os, sys, time
from pathlib import Path
from playwright.sync_api import sync_playwright

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "."); OUT.mkdir(parents=True, exist_ok=True)


def main():
    errors, t0 = [], time.time()
    with sync_playwright() as p:
        b = p.chromium.launch(channel="msedge")
        c = b.new_context(viewport=dict(width=1440, height=900)); g = c.new_page()
        g.on("pageerror", lambda e: errors.append(str(e))); g.on("console", lambda m: m.type == "error" and errors.append(m.text))
        snap = lambda n: (g.wait_for_timeout(900), g.screenshot(path=OUT / f"{n}.png"), print(f"{time.time() - t0:5.1f}s {n}", flush=True))
        nav = lambda t: g.click(f".nav[data-t={t}]")
        idle = lambda: g.wait_for_function("document.getElementById('load').hidden", timeout=90_000)
        g.goto(os.environ.get("APP_URL", "http://127.0.0.1:8000")); g.wait_for_selector(".shapes"); snap("1 start")
        g.click("[data-a=make]"); g.wait_for_selector("text=Who to pay", timeout=90_000); idle(); g.click("summary >> nth=0"); g.evaluate("document.getElementById('main').scrollTop = 0"); snap("2 plan")
        nav("agents"); idle(); g.wait_for_timeout(300); g.click("[data-g=auditor]"); assert "is off" in g.inner_text("#view"); snap("3 agents")
        g.click("[data-a=tamper]"); idle(); g.add_style_tag(content=".help~.two .card:first-child .nm{filter:blur(6px)}"); assert "Caught" in g.inner_text("#view") or "Missed" in g.inner_text("#view"); snap("4 fake it")
        nav("risk"); g.wait_for_selector(".lv", timeout=60_000); idle(); snap("5 risk")
        nav("plan"); g.locator("#msg input").fill("back at least nine creators"); g.click("#send"); g.wait_for_selector("text=Done: at least 9 creators", timeout=90_000); assert g.locator(".who").count() >= 9; snap("6 changed")
        g.click("[data-a=undo]"); idle(); assert "undone" in g.inner_text("#log")
        g.click("[data-a=approve]"); g.wait_for_selector("#yes"); snap("7 approve"); g.click("#yes"); idle(); g.wait_for_selector("#float [data-a=open]"); g.click("#float [data-a=open]")
        g.wait_for_selector("#race", timeout=90_000); g.wait_for_timeout(5000); snap("8 time machine"); g.wait_for_selector("#debrief:not([hidden])", timeout=30_000); snap("9 debrief")
        g.locator(".lane").first.scroll_into_view_if_needed(); g.locator("text=Every post you paid for").evaluate("e => e.scrollIntoView()"); snap("10 posts")
        g.locator("[data-a=next]").click(); g.wait_for_selector("text=What changed since", timeout=90_000); idle(); snap("11 next campaign")
        nav("record"); snap("12 record")
        g.evaluate("localStorage.setItem('look', '{\"mode\":\"dark\",\"contrast\":0}')"); g.reload(); g.wait_for_selector("text=Who to pay", timeout=30_000); idle(); g.click("#fab"); g.wait_for_selector(".shapes"); g.click("md-filter-chip[data-k=headset]"); g.click("[data-a=make]"); g.wait_for_selector("text=Who to pay", timeout=90_000); idle(); snap("13 dark")
        g.set_viewport_size(dict(width=390, height=844)); snap("14 phone"); wide = g.evaluate("document.documentElement.scrollWidth"); assert wide <= 390, wide
        g.click("#ask"); snap("15 phone chat"); b.close()
    print("errors:", errors or "none"); assert not errors


if __name__ == "__main__":
    main()
