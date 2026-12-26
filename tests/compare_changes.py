"""Run with a dev server: python tests/compare_changes.py [url] [screenshots directory]."""
import re
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright


def verify():
    url = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else None
    errors = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge")
        g = browser.new_page(viewport=dict(width=390, height=844), has_touch=True, is_mobile=True)
        g.on("pageerror", lambda e: errors.append(str(e)))
        g.set_default_timeout(16000)

        def plan():
            return g.evaluate("fetch('/api/session/'+sessionStorage.getItem('plan')).then(r=>r.json()).then(r=>r.plan)")

        def capture(tag):
            if out:
                g.screenshot(path=out / f"comparison-{tag}.png")

        try:
            g.goto(url)
            g.wait_for_selector(".shapes")
            g.click("[data-a=make]")
            g.wait_for_selector("text=Who to pay", timeout=90000)
            before = plan()
            assert not g.locator("[data-a=compare]").count()
            g.tap("#ask")
            g.locator("#msg input").fill("back at least nine creators")
            g.tap("#send")
            g.wait_for_selector("#log [data-compare]", timeout=90000)
            after = plan()
            assert after["total"]["creators"] >= 9
            print("Plans", before["total"], after["total"], flush=True)
            g.tap("#log [data-compare]")
            g.wait_for_selector("#compare-plan[open]")
            rows = g.locator("#compare-plan tbody tr")
            for i, key in enumerate(("budget", "cost", "creators", "posts", "expected", "low", "high")):
                section = "limits" if i == 0 else "total"
                a, b = [int(p[section][key] + .5) for p in (before, after)]
                values = rows.nth(i).locator("td").all_text_contents()
                assert [int(re.sub(r"[^\d+-]", "", v.replace("\u2212", "-"))) for v in values] == [a, b, b-a], values
            old, new = [{x["cid"]: (x["posts"], x["cost"]) for x in p["lines"]} for p in (before, after)]
            changed = {x["name"] for p in (before, after) for x in p["lines"] if old.get(x["cid"]) != new.get(x["cid"])}
            assert changed == set(g.locator("#compare-plan li strong").all_text_contents())
            g.wait_for_timeout(300)
            capture("phone")
            g.tap("#compare-close")
            g.tap("#shut")
            g.tap("#view [data-a=compare]")
            for width in (320, 390, 560, 600, 1440):
                g.set_viewport_size(dict(width=width, height=640 if width < 390 else 860))
                g.wait_for_timeout(300)
                assert g.locator("#compare-plan section").evaluate("s => s.scrollWidth <= s.clientWidth")
                assert g.locator("#compare-close").evaluate("s => s.getBoundingClientRect().bottom <= innerHeight")
                capture(width)
            g.keyboard.press("Escape")
            g.wait_for_selector("#compare-plan", state="detached")
            g.click("#view [data-a=compare]")
            g.click("#compare-undo")
            g.wait_for_function("document.querySelector('#log').innerText.includes('undone')", timeout=90000)
            restored = plan()
            assert restored["total"] == before["total"]
            assert restored["lines"] == before["lines"]
            assert not g.locator("[data-compare],[data-a=compare]").count()
            g.locator("#msg input").fill("cut the budget to 6 lakh")
            g.click("#send")
            g.wait_for_selector("#log [data-compare]", timeout=90000)
            assert plan()["limits"]["budget"] == 600000
            g.click("#log [data-compare]")
            assert "6,00,000" in g.locator("#compare-plan tbody tr").first.inner_text()
            g.click("#compare-close")
            g.reload()
            g.wait_for_selector("text=Who to pay", timeout=90000)
            assert not g.locator("[data-compare],[data-a=compare]").count()
            assert plan()["limits"]["budget"] == 600000
            assert not errors, errors
            print("Comparison and undo passed.")
        except Exception:
            print(g.inner_text("#log")[-450:], errors)
            capture("failed")
            raise
        finally:
            browser.close()


if __name__ == "__main__":
    verify()
