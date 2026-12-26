"""Builds the presentation (PDF, 16:9) from the test results: python scripts/make_slides.py dev|final. Needs Microsoft Edge and `pip install playwright pypdf`."""
import base64, html, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REP = ROOT / "reports"
S = sys.argv[1] if len(sys.argv) > 1 else "dev"
load = lambda n, s=S: json.loads((REP / f"{s}_{n}.json").read_text(encoding="utf8"))
I, T, A, P, L, C, V = load("intel"), load("trends"), load("auditor"), load("plan"), load("llm"), load("campaigns", "dev"), load("policy", "dev")["policies"]
sys.path.insert(0, str(ROOT))
from spendright.campaigns import PRODUCTS
from spendright.service import inr
pic = lambda n: "data:image/png;base64," + base64.b64encode((REP / "pictures" / f"{n}.png").read_bytes()).decode()
logo = (ROOT / "web" / "brand" / "icon.svg").read_text(encoding="utf8").replace("<svg ", '<svg style="width:104px;height:104px;display:block;margin-bottom:22px" ', 1)
font = base64.b64encode((ROOT / "web" / "fonts" / "roboto-flex-latin.woff2").read_bytes()).decode()
lk = lambda n: f"{n / 1e7:.2f} crore" if n >= 1e7 else f"{n / 1e5:.1f} lakh"
pc = lambda x: f"{100 * x:.0f}%"
sg = lambda x: f"{100 * x:+.0f}%"
NAMES = {k: v.brand for k, v in PRODUCTS.items()}
lp, un, W, O = I["later posts"], I["unseen creators"], T["average"], P["briefs"][P["official"]]["total"]
R, U = C["rehearsal"], C["tuning"]
now, none = V["chosen (value falls with doubt)"], V["no auditor"]
stage = "Final test, 5 August to 29 September 2019, opened once after the freeze" if S == "final" else "Rehearsal scores, 10 June to 4 August 2019. The final test weeks are still locked"
OURS, MOST, OWN = "#5b2be0", "#c2410c", "#8a8794"


def bars(rows, fmt, w=520, h=30, label=190):
    """rows: (name, value, colour). One scale, a value at the end of every bar."""
    m = max(v for _, v, _ in rows)
    return f'<svg viewBox="0 0 {label + w + 110} {len(rows) * (h + 12)}" class="ch">' + "".join(
        f'<text x="{label - 12}" y="{i * (h + 12) + h * .68}" text-anchor="end">{html.escape(n)}</text><rect x="{label}" y="{i * (h + 12)}" width="{w * v / m:.1f}" height="{h}" rx="4" fill="{c}"/><text x="{label + w * v / m + 10:.1f}" y="{i * (h + 12) + h * .68}" class="v">{fmt(v)}</text>'
        for i, (n, v, c) in enumerate(rows)) + "</svg>"


def products():
    q = sorted(R["per_brief"].items(), key=lambda x: -x[1]["ours"] / x[1]["most"])
    out = ""
    for i, (n, x) in enumerate(q):
        X, y, m = (i // 11) * 385, (i % 11) * 38, max(x.values())
        out += f'<text x="{X + 142}" y="{y + 20}" text-anchor="end">{html.escape(NAMES[n].replace(" for daily use", ""))}</text>' + "".join(f'<rect x="{X + 150}" y="{y + 3 + 9 * j}" width="{max(165 * x[k] / m, 2):.1f}" height="7" rx="2" fill="{c}"/>' for j, (k, c) in enumerate((("ours", OURS), ("most", MOST), ("own", OWN)))) + f'<text x="{X + 324}" y="{y + 20}" class="v">{x["ours"] / x["most"]:.1f}×</text>'
    return f'<svg viewBox="0 0 760 418" class="ch" style="font-size:13px">{out}</svg>'


key = f'<p class="key"><i style="background:{OURS}"></i>Ours <i style="background:{MOST}"></i>Most-followed creators <i style="background:{OWN}"></i>Our own planner without agents</p>'
row = lambda *c: "<tr>" + "".join(f"<td>{x}</td>" for x in c) + "</tr>"
sure = R["own"]["low"] > 0
settled = [(x["date"], d) for x in P["briefs"][P["official"]]["dates"] for d in x["decisions"] if d["action"] != "back"]      # creators are real people, so the slide does not name them
example = f"""<p><b>The clash.</b> {html.escape(settled[0][1]["conflict"])} for one photography creator.</p><p><b>The decision.</b> {dict(limit="Buy one post at most.", reject="Do not pay them.")[settled[0][1]["action"]]}</p><p><b>The recorded reason.</b> {html.escape(settled[0][1]["reason"])}</p><p class="s">{len(settled)} such decisions over the five dates of this brief.</p>""" if settled else "<p>No disagreement restricted spending on this brief.</p>"
idle = [n for n, k in (("Trend Scout", "trend"), ("Influencer Intel", "intel"), ("the auditor", "auditor")) if O[f"without_{k}"] >= O["ours"]]
slides = [
    f"""<div class="two"><div>{logo}<h1 class="big">Spend It Right</h1><p class="lead">A spending plan for creators that a brand manager can question, change and approve, then check against what really happened.</p><p class="s">EnCode 2027, Udgam, IIT Guwahati. Problem statement by Live2.ai.</p></div><img src="{pic('plan')}"></div>""",
    """<h1>Brands pay creators before they know what will work</h1><div class="three"><div><h2>Before</h2><p>Follower counts are easy to see, so money goes to the biggest names. Nobody can say what result to expect.</p></div><div><h2>During</h2><p>Numbers may be inflated, and tools disagree. The manager has no way to weigh one against another.</p></div><div><h2>After</h2><p>The manager can report what happened, but not what to do differently next time.</p></div></div><p class="lead end">We built for all three: a tested forecast, a recorded decision, and a replay that teaches the next plan.</p>""",
    """<h1>From a plain brief to an approved plan</h1><div class="flow"><div><b>Read</b>The brief becomes topics, limits and things to avoid. Creators who do not suit it are left out.</div><div><b>Judge</b>Three agents forecast results, spot rising topics and check for false numbers.</div><div><b>Settle</b>Where they disagree, a decision is made and its reason recorded.</div><div><b>Plan</b>An exact optimiser picks creators and posts. Every limit is a hard rule.</div><div><b>Approve</b>The manager questions it, changes it in plain words and seals it.</div></div><p class="lead end">The language model reads, weighs and points at facts. It never writes a figure or a claim about a creator in chat: the app prints what the plan recorded. The manager can type or speak, and hear the three agents argue over a creator.</p>""",
    f"""<h1>Three agents, each tested against a simple rule</h1><table><tr><th>Agent</th><th>Its question</th><th>How it works</th><th>Ours</th><th>To beat</th></tr>
{row("<b>Influencer Intel</b>", "How will this creator’s next post do?", "Gradient boosting on past results, growth and titles, trained by us, with an 80% range", f"<b>{lp['error']:.3f}</b> error", f"{lp['usual_error']:.3f}")}
{row("<b>Trend Scout</b>", "Which topics will grow in four weeks?", "Forecasts 400 topics from recent weeks and the same season in earlier years", f"<b>{W['hits']:.1f}</b> of 10 right", f"{max(W['last_month'], W['random']):.1f}")}
{row("<b>Campaign Auditor</b>", "Can we trust these numbers?", "Looks for views that jump while likes do not follow, silent gaps and off-topic posts", f"<b>{A['ours']['total']:.1f}</b> of 10 caught", f"{A['baseline']['total']:.1f}")}</table><p class="s end">{stage}.</p>""",
    f"""<h1>Forecasts beat a creator’s usual result, even for new creators</h1><div class="two eq"><div><h2>Later posts ({lp['posts']:,})</h2>{bars([("Our model", lp['error'], OURS), ("Usual result", lp['usual_error'], OWN)], lambda v: f"{v:.3f}", 330, 34, 130)}<p>Better by {pc(lp['better_by'])}. 95% interval of the gain: {lp['gain'][1]:.3f} to {lp['gain'][2]:.3f}.</p></div><div><h2>Creators never seen in training ({un['posts']:,})</h2>{bars([("Our model", un['error'], OURS), ("Usual result", un['usual_error'], OWN)], lambda v: f"{v:.3f}", 330, 34, 130)}<p>Gain interval: {un['gain'][1]:.3f} to {un['gain'][2]:.3f}.</p></div></div><div class="three small"><div><b class="n">{pc(lp['inside'])}</b>of posts landed inside the 80% range, which is narrower than the baseline’s ({lp['width']:.2f} against {lp['baseline_width']:.2f})</div><div><b class="n">{L['later posts']['llm']:.2f}</b>prompted model error on 100 later posts, versus our {L['later posts']['ours']:.2f}</div><div><b class="n">800</b>creators kept out of all training and tuning</div></div>""",
    f"""<h1>The scored plan {'beat both baselines' if O['ours'] > max(O['own_planner'], O['most_followed']) else 'did not beat both baselines'} over five dates</h1><div class="two eq"><div><h2>{NAMES[P['official']]}, views earned</h2>{bars([("Ours", O['ours'], OURS), ("Own planner", O['own_planner'], OWN), ("Most followed", O['most_followed'], MOST)], lk, 300, 34, 140)}<p>Budget ₹10,00,000 on each date. Same eligible creators for every plan.</p></div><div><h2>The three sample briefs</h2><table class="nw"><tr><th>Brief</th><th>Ours</th><th>Own planner</th><th>Most followed</th></tr>{"".join(row(NAMES[b].replace(" for daily use", ""), lk(v["total"]["ours"]), lk(v["total"]["own_planner"]), lk(v["total"]["most_followed"])) for b, v in P["briefs"].items() if b != P["official"])}</table></div></div><p class="note">We wrote the scored brief and chose it because it was then the steadiest of {R['briefs']} products on tuning and rehearsal weeks, so selection may inflate its rehearsal result. The locked test is independent.</p>""",
    f"""<h1>In {R['campaigns']} rehearsals, we beat follower count {pc(R['most']['wins'])} of the time</h1><div class="two wide"><div>{products()}{key}</div><div><b class="n">{1 + R['most']['typical_gain']:.1f} times</b><p>the views of the most-followed plan in a typical campaign. {R['briefs']} products, five start dates each.</p><b class="n">{sg(R['own']['typical_gain'])}</b><p>against our own planner without agents (95% interval {sg(R['own']['low'])} to {sg(R['own']['high'])}). {'A clear gain.' if sure else 'With honest numbers, that is not a clear win.'}</p></div></div>""",
    f"""<h1>When agents disagree, the reason is on record</h1><div class="two eq"><div><h2>A real case from the scored brief</h2>{example}</div><div><h2>The same plan with one agent removed</h2>{bars([("All three agents", O['ours'], OURS), ("Without Intel", O['without_intel'], OWN), ("Without Trend", O['without_trend'], OWN), ("Without Auditor", O['without_auditor'], OWN)], lk, 270, 34, 175)}<p>{("Removing " + " or ".join(idle) + " did not lower the result here. ") if idle else ""}{"Rising topics also draw more competing posts, so Trend Scout’s forecasts change plans very little. It suggests what to post about instead." if "Trend Scout" in idle else ""}</p></div></div>""",
    f"""<h1>The auditor cut spending on simulated problems</h1><div class="two eq"><div><h2>Spend on altered histories per campaign</h2>{bars([("No auditor", none['wasted'], OWN), ("With auditor", now['wasted'], OURS)], lambda v: "₹" + inr(round(v, -3)), 300, 36, 130)}<p>We altered 20% of histories in 21 tuning campaigns. We counted spending on those histories as wasted. A warning is only a suspicion.</p><p>The demo uses aliases to protect creators.</p></div><img src="{pic('fake it')}"></div>""",
    f"""<h1>Do not trust us. Replay it.</h1><div class="two eq"><div><p class="lead">An approved plan is sealed with a fingerprint. Then the next 28 days are played back with the videos those creators really published.</p><ul><li>The plan races the most-followed creators and our own simple planner.</li><li>A debrief lists posts that never appeared, forecasts that missed and creators worth going back to.</li><li>The next campaign starts from what was learned.</li></ul></div><img src="{pic('debrief')}"></div>""",
    f"""<h1>What does not work yet</h1><div class="two eq"><ul><li><b>Whole-plan ranges are {'too narrow' if R['inside'] < .75 else 'close to target'}.</b> {pc(R['inside'])} of totals landed inside, against a target of 80%.</li><li><b>Hits are mostly missed.</b> Error is {I['errors']['by_outcome']['normal']['error']:.2f} on normal posts and {I['errors']['by_outcome']['hit (over twice usual)']['error']:.2f} on posts that double the usual result.</li><li><b>Trend Scout predicts topics well but barely helps the plan,</b> because rising topics also attract more competing posts.</li></ul><ul><li><b>Views bought together with likes</b> would probably slip past the auditor.</li><li><b>The 2019 data</b> covers mostly English channels above 10,000 followers. Later title edits may leak hindsight.</li><li><b>Past posts suggest what may work; they do not prove what will.</b></li></ul></div><p class="note">Our first version won on three briefs, then lost to our own simple planner by about 10% on 105 tuning campaigns. That test made us rebuild the auditor.</p>""",
    """<h1>Clean data, clean test</h1><div class="two eq"><div><h2>Data</h2><p>YouNiverse (EPFL, CC BY 4.0): 8,000 YouTube creators and 26.5 lakh posts, drawn at random from 13,610 that qualified. Nothing was scraped.</p><p>1,268 company channels are left out of every plan and baseline.</p></div><div><h2>Dates</h2><table><tr><td>Training</td><td>to 9 June 2019</td></tr><tr><td>Tuning</td><td>10 June to 4 August 2019</td></tr><tr><td>Final test</td><td>5 August to 29 September 2019</td></tr></table><p>The final weeks sit in a separate file that the code refuses to open until the commit is frozen.</p></div></div>""",
    f"""<h1>Runs on one laptop, at no cost per plan</h1><div class="three"><div><b class="n">5 to 25 s</b><p>for a new brief, and usually under 3 seconds for an answer or change by chat</p></div><div><b class="n">₹0</b><p>in API fees. The language model runs locally, and written rules take over if it stops.</p></div><div><b class="n">1 command</b><p>rebuilds everything from the raw data: <code>python scripts/reproduce.py dev</code></p></div></div><p class="s end"><b>Declared:</b> YouNiverse; LightGBM, scikit-learn, SciPy with HiGHS, Polars, FastAPI; Qwen 3.5 4B through Ollama; Material Web, Material Symbols and Roboto Flex; AI assistance from Claude Code and ChatGPT (OpenAI Codex).<br>Code: github.com/aryanjaykadu/spend-it-right</p>""",
]
CSS = f"""@font-face{{font-family:RF;src:url(data:font/woff2;base64,{font});font-weight:100 1000}}@page{{size:1280px 720px;margin:0}}*{{box-sizing:border-box}}body{{margin:0;font:25px/1.4 RF,"Segoe UI",sans-serif;color:#1c1b22}}
section{{width:1280px;height:720px;padding:52px 64px 48px;position:relative;break-after:page;overflow:hidden;display:flex;flex-direction:column;background:#fdfbff}}section:last-child{{break-after:auto}}section>.pg{{position:absolute;right:64px;bottom:20px;font-size:14px;color:#66626f}}
h1{{font-size:43px;line-height:1.14;font-weight:750;letter-spacing:-.6px;margin:0 0 30px;max-width:1152px}}h1.big{{font-size:78px;margin-bottom:22px}}h2{{font-size:26px;font-weight:700;margin:0 0 12px;color:#4316b5}}p{{margin:0 0 14px}}.lead{{font-size:30px;line-height:1.36}}.end{{margin-top:auto!important;margin-bottom:16px}}.s{{font-size:18px;color:#4c4955}}
.two{{display:grid;grid-template-columns:5fr 7fr;gap:44px;align-items:center;flex:1}}.eq{{grid-template-columns:1fr 1fr;align-items:start;flex:0 1 auto}}.wide{{grid-template-columns:7.6fr 3.4fr;flex:0 1 auto}}.three{{display:grid;grid-template-columns:repeat(3,1fr);gap:22px}}.three>div{{background:#eee8ff;border-radius:22px;padding:30px 32px}}.small{{margin-top:auto;margin-bottom:14px}}.small>div{{padding:20px 26px;font-size:20px}}
.flow{{display:grid;grid-template-columns:repeat(5,1fr);gap:14px}}.flow div{{background:#eee8ff;border-radius:22px;padding:24px 20px;font-size:23px;min-height:330px}}.flow b{{display:block;font-size:31px;color:#4316b5;margin-bottom:12px}}.n{{display:block;font-size:54px;line-height:1.1;font-weight:760;color:#4316b5;margin-bottom:6px}}.small .n{{font-size:36px}}
img{{width:100%;border-radius:18px;border:1px solid #d5d0e2}}table{{border-collapse:collapse;width:100%;font-size:22px}}th{{text-align:left;font-size:18px;color:#4c4955;border-bottom:2px solid #1c1b22;padding:8px 14px 8px 0}}.nw td,.nw th{{white-space:nowrap;font-size:20px}}td{{border-bottom:1px solid #d5d0e2;padding:14px 14px 14px 0;vertical-align:top}}li{{margin-bottom:20px}}ul{{margin:0;padding-left:22px}}.ch{{width:100%;font-size:18px;display:block;margin-bottom:14px}}.ch .v{{font-weight:700}}.key{{font-size:16px}}.key i{{display:inline-block;width:14px;height:14px;border-radius:4px;margin:0 7px 0 16px;vertical-align:-1px}}.key i:first-child{{margin-left:0}}.note{{margin-top:auto;margin-bottom:18px;background:#fff0dc;border-radius:16px;padding:18px 24px;font-size:21px}}code{{font-size:18px}}"""


def main():
    from playwright.sync_api import sync_playwright
    H = f'<!DOCTYPE html><html lang="en"><meta charset="utf-8"><title>Spend It Right</title><style>{CSS}</style>' + "".join(f'<section>{x}<span class="pg">{i}</span></section>' for i, x in enumerate(slides, 1))
    out = REP / f"presentation_{S}.pdf"
    with sync_playwright() as p:
        b = p.chromium.launch(channel="msedge"); g = b.new_page(viewport=dict(width=1280, height=720)); g.set_content(H, wait_until="load"); g.evaluate("document.fonts.ready")
        bad = g.evaluate("[...document.querySelectorAll('section')].map((s,i)=>[i+1,[...s.querySelectorAll('*:not(.pg)')].some(e=>{const a=e.getBoundingClientRect(),b=s.getBoundingClientRect();return a.bottom>b.bottom-34||a.right>b.right-40})]).filter(x=>x[1]).map(x=>x[0])")
        g.pdf(path=out, width="1280px", height="720px", print_background=True); b.close()
    print(out, len(slides), "slides; too full:", bad or "none")


if __name__ == "__main__":
    main()
