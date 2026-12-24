"""Builds the PDF report (6 pages at most) from the test results: python scripts/make_report.py dev|final. Needs Microsoft Edge and `pip install playwright pypdf`."""
import base64, html, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REP = ROOT / "reports"
S = sys.argv[1] if len(sys.argv) > 1 else "dev"
load = lambda n, s=S: json.loads((REP / f"{s}_{n}.json").read_text(encoding="utf8"))
I, T, A, P, L, C = load("intel"), load("trends"), load("auditor"), load("plan"), load("llm"), load("campaigns", "dev")
V = load("policy", "dev")["policies"]
old, now, none = V["act early (25% and 50%)"], V["chosen (50% and 80%)"], V["no auditor"]
pic = lambda n: "data:image/png;base64," + base64.b64encode((REP / "pictures" / f"{n}.png").read_bytes()).decode()
lk = lambda n: f"{n / 1e7:.2f} crore" if n >= 1e7 else f"{n / 1e5:.1f} lakh"
pc = lambda x, d=0: f"{100 * x:.{d}f}%"
sg = lambda x: f"{100 * x:+.0f}%"
half = lambda f, a, b: f if a and b else f / 2 if a or b else 0
lp, un, t3, O = I["later posts"], I["unseen creators"], I["unseen, three posts only"], P["briefs"][P["official"]]["total"]
R, U, W = C["rehearsal"], C["tuning"], T["average"]
okr = .75 <= lp["inside"] <= .85
pts = [half(12, lp["clear_win"], L["later posts"]["clear_win"]), half(6, un["clear_win"], L["unseen creators"]["clear_win"]), (4 if lp["width"] < lp["baseline_width"] else 2) if okr else 0,
       half(4, W["hits"] > W["last_month"], W["hits"] > W["random"]), 4 if A["ours"]["total"] > A["baseline"]["total"] and A["ours"]["total"] >= 6 else 2 if A["ours"]["total"] > A["baseline"]["total"] else 0,
       half(10, O["ours"] > O["most_followed"], O["ours"] > O["own_planner"])]
won = lambda o: "beat" if o["ours"] > o["own_planner"] else "lost to"
when = "final test weeks (5 August to 29 September 2019), opened once after the code was frozen" if S == "final" else "rehearsal weeks (10 June to 4 August 2019), which form the tuning period of our real split. The final test weeks are still locked, so final scores may differ"
E = I["errors"]
worst = max(E["by_category"].items(), key=lambda x: x[1]["error"])


def bars():
    q = sorted(R["per_brief"].items(), key=lambda x: -x[1]["ours"] / x[1]["most"])
    out = []
    for i, (n, x) in enumerate(q):
        m, y = max(x.values()), i * 21
        out.append(f'<text x="118" y="{y + 12}" text-anchor="end">{html.escape(NAMES.get(n, n))}</text>' + "".join(f'<rect x="124" y="{y + 1 + 5.4 * j}" width="{max(270 * x[k] / m, 1.5):.1f}" height="4.6" rx="1.5" fill="{c}"/>' for j, (k, c) in enumerate((("ours", "#5b2be0"), ("most", "#c2410c"), ("own", "#8a8794")))) + f'<text x="400" y="{y + 12}">{x["ours"] / x["most"]:.1f}×</text>')
    return f'<svg viewBox="0 0 440 {21 * len(q)}" style="width:100%;font-size:9.5px">{"".join(out)}</svg>'


sys.path.insert(0, str(ROOT))
from spendright.campaigns import PRODUCTS
from spendright.service import inr
NAMES = {k: v.brand for k, v in PRODUCTS.items()}
row = lambda *c: "<tr>" + "".join(f"<td>{x}</td>" for x in c) + "</tr>"
brief_rows = "".join(row(("<b>" + NAMES[b] + " (scored)</b>") if b == P["official"] else NAMES[b], lk(v["total"]["ours"]), lk(v["total"]["own_planner"]), lk(v["total"]["most_followed"]), lk(v["total"]["without_intel"]), lk(v["total"]["without_trend"]), lk(v["total"]["without_auditor"])) for b, v in P["briefs"].items())
waste = "".join(row(NAMES[b], "₹" + inr(v["total"]["altered_without_auditor_wasted"]), "₹" + inr(v["total"]["altered_with_auditor_wasted"]), sg(v["total"]["altered_with_auditor"] / v["total"]["altered_without_auditor"] - 1)) for b, v in P["briefs"].items())
dates = "".join(row(x["date"], lk(x["ours"]), lk(x["own_planner"]), lk(x["most_followed"])) for x in P["briefs"][P["official"]]["dates"])
best = max(P["briefs"][P["official"]]["dates"], key=lambda x: x["ours"])
rest = {k: O[k] - best[k] for k in ("ours", "own_planner", "most_followed")}
pts10 = lambda o: half(10, o["ours"] > o["most_followed"], o["ours"] > o["own_planner"])
other = "On the same dates the plan would have earned " + " and ".join(f"{pts10(v['total']):g} of 10 with {NAMES[b].lower()}" for b, v in P["briefs"].items() if b != P["official"]) + "."
gain = lambda k: [b for b, v in P["briefs"].items() if v["total"][f"without_{k}"] >= v["total"]["ours"]]
say = lambda k, n: f"Without {n}, " + (f"{len(gain(k))} of {len(P['briefs'])} briefs earned as much or more" if gain(k) else "every brief earned less") + "."
wr = [b for b, v in P["briefs"].items() if abs(v["total"]["written_rule_only"] - v["total"]["ours"]) > 1]
llmsay = "Its settled decisions gave the same totals as our written rule; its value is in reading titles and explaining." if not wr else f"Compared with our written rule, its settled decisions raised the total in {sum(P['briefs'][b]['total']['ours'] > P['briefs'][b]['total']['written_rule_only'] for b in wr)} of {len(P['briefs'])} briefs and lowered it in {sum(P['briefs'][b]['total']['ours'] < P['briefs'][b]['total']['written_rule_only'] for b in wr)}."
nplans = sum(len(v["dates"]) for v in P["briefs"].values())
beta = P["trend_effect"]["beta"]

H = f"""<!DOCTYPE html><meta charset="utf-8"><title>Spend It Right: report</title><style>
@page{{size:A4;margin:14mm 15mm 13mm}}body{{font:9.6pt/1.42 "Roboto Flex","Segoe UI",Arial,sans-serif;color:#1c1b22;margin:0}}h1{{font-size:27pt;line-height:1.08;margin:0 0 5px;letter-spacing:-.5px}}h2{{font-size:14.5pt;margin:13px 0 4px;color:#4316b5}}h3{{font-size:10.5pt;margin:8px 0 2px}}p{{margin:0 0 6px}}ul{{margin:0 0 6px;padding-left:15px}}li{{margin-bottom:2.5px}}
table{{width:100%;border-collapse:collapse;margin:4px 0 8px;font-size:8.8pt}}th{{text-align:left;border-bottom:1.3px solid #1c1b22;padding:3px 6px 3px 0;vertical-align:bottom}}td{{border-bottom:.6px solid #cbc7d6;padding:3px 6px 3px 0;vertical-align:top}}img{{width:100%;border-radius:8px;border:.6px solid #cbc7d6}}.g{{display:grid;grid-template-columns:1fr 1fr;gap:0 18px}}.k{{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin:8px 0}}.k div{{background:#eee8ff;border-radius:12px;padding:8px 11px;font-size:8.6pt;line-height:1.3}}.k b{{display:block;font-size:19pt;line-height:1.15;color:#4316b5}}.s{{font-size:8.4pt;color:#55525f}}h2,h3{{break-after:avoid}}tr,li,img,.keep{{break-inside:avoid}}td:not(:first-child){{white-space:nowrap}}.w td{{white-space:normal!important}}.flow{{display:flex;gap:5px;margin:6px 0 8px;font-size:8.4pt;line-height:1.3}}.flow div{{flex:1;background:#f3f1f8;border-radius:9px;padding:7px 8px}}.flow b{{display:block;color:#4316b5}}</style>
<h1>Spend It Right</h1><p style="font-size:11.5pt">A spending plan for creators that a manager can question, change and approve, and then check against what really happened.</p>
<p class="s">EnCode, Udgam 2027, with Live2.ai. Scores below come from the {when}.</p>
<div class="k"><div><b>{pc(lp['better_by'])}</b>less error than a creator’s usual result</div><div><b>{A['ours']['total']:.1f} of 10</b>planted fakes caught (simple rule: {A['baseline']['total']:.1f})</div><div><b>{1 + R['most']['typical_gain']:.1f} times</b>the views of the most-followed plan, typical of {R['campaigns']} rehearsal campaigns</div><div><b>{sum(pts):g} of 40</b>formula-scored points{'' if S == 'final' else ' in rehearsal'}</div></div>
<h2>What we built</h2><p>A brand manager types a brief and a budget. Three agents study every creator, a planner splits the money inside every limit, and a language model reads, settles disagreements and explains. The manager approves in the app, and nothing is spent before that.</p>
<div class="flow"><div><b>Read</b>The language model turns the brief into topics and things to avoid.</div><div><b>Judge</b>Trend Scout, Influencer Intel and Campaign Auditor each give an opinion.</div><div><b>Settle</b>Where they clash, the language model decides within limits and records why.</div><div><b>Plan</b>An exact optimiser picks creators and posts. Every limit is a hard rule.</div><div><b>Replay</b>The approved plan is sealed, then played against real results.</div></div>
<img src="{pic('plan')}" style="height:86mm;object-fit:cover;object-position:top"><p class="s">The plan screen. Each creator opens to show the evidence: latest results, reasons, doubts and a suggested topic.</p>
<section><h2>The Time Machine: check us, do not trust us</h2><p>The brief says managers can report what happened but struggle to say what to do differently next time. So after approval the plan gets a fingerprint (SHA-256), and the app replays the next 28 days with the videos those creators really published. The plan races the most-followed creators and our own planner without agents. The app then writes a debrief (posts that never appeared, forecasts that missed, creators worth going back to) and plans the next campaign from everything now known. Outcomes in the final test weeks cannot be opened until the code is frozen.</p></section>
<section><h2>Data</h2><p>YouNiverse (Horta Ribeiro and West, EPFL, 2021), CC BY 4.0, Zenodo 4650046: metadata of English-language YouTube channels collected in October and November 2019. The file is ordered by channel ID, an arbitrary code, so its first 3 GB are close to a random sample; band shares match the full list within 1.8 points. We read 1.61 crore videos from 30,655 channels, of which 13,610 qualified, and kept 8,000 at random with 26.5 lakh posts across four price bands.</p>
<div class="g"><ul><li><b>Result measure:</b> views.</li><li><b>Training:</b> to 9 June 2019. <b>Tuning:</b> 10 June to 4 August. <b>Final test:</b> 5 August to 29 September.</li><li><b>Unseen creators:</b> 800, chosen at random (seed 2027), never trained on.</li></ul><ul><li><b>Company channels:</b> 1,268 (such as MediaTek) were labelled by a language model from names and pre-April titles and left out of every plan and baseline. It got 37 of 39 hand-checked channels right.</li><li><b>Gaps:</b> data ends in 2019, no creators under 10,000 followers, English only, no audience data.</li></ul></div><p>As the rules allow, we use later follower counts only for prices and the most-followed baseline, and final results only of posts published at least 7 days before each prediction.</p></section>
<section><h2>Method</h2><h3>Influencer Intel (trained by us)</h3><p>LightGBM predicts log((result + 1) / (usual + 1)) from the creator’s last 50 posts, weekly follower and view growth, similarity to their own earlier titles and lengths, and a ridge model on title words. Quantile models give the 80% range, widened on tuning posts so it holds. A second set of models works before captions exist: the chance of publishing one, two or three posts in 28 days, and what they earn.</p>
<h3>Trend Scout</h3><p>400 topics fixed in advance from creators’ own tags. LightGBM forecasts four-week growth from recent counts and the same weeks in earlier years.</p>
<h3>Campaign Auditor</h3><p>Trained on creators we altered ourselves. Its strongest signal for inflated results is a likelihood test for views that jump while likes do not follow: real surges bring likes with them. It also looks for silent gaps and last posts far in meaning from the rest. </p><h3>Who fits the brief</h3><p>One fixed rule, the same for every plan and baseline. At least half of a creator’s recent posts must be close in meaning to a topic, at most 10% may touch something to avoid, and of these the 160 closest go on. Then the language model reads six of each creator’s earlier titles and says yes or no. We added that step after a test user was offered a safari channel for baby food. When too few creators truly fit, the app says so instead of filling the plan.</p>
<h3>Planner and risk</h3><p>An integer programme chooses zero to three posts per creator. Each post is worth 70% of its expected result plus 30% of its low estimate, times the chance it is published. So of two creators with the same expected result, the one with the better bad case wins. The app’s risk dial goes further and optimises the worst fifth of simulated outcomes for the whole plan.</p>
<h3>Language model</h3><p>{L['model']} runs locally. It may not write a digit: the app prints every figure from the plan data. Limits and money in chat are read by written rules, tested on 183 phrases in English and Hinglish, and the model is asked only when the rules are unsure. The auditor’s doubt limits what it may decide: above 95% nobody can overrule a rejection.</p></section>
<section><h2>Results</h2><table class="w"><tr><th>Part</th><th>Baselines</th><th>Ours</th><th>Points</th></tr>
{row(f"Error on later posts ({lp['posts']:,})", f"usual result {lp['usual_error']:.3f}; language model {L['later posts']['llm']:.3f}*", f"<b>{lp['error']:.3f}</b>, gain {lp['gain'][0]:.3f} [{lp['gain'][1]:.3f}, {lp['gain'][2]:.3f}]; {L['later posts']['ours']:.3f}*", f"{pts[0]:g} of 12")}
{row(f"Error on unseen creators ({un['posts']:,})", f"usual result {un['usual_error']:.3f}; language model {L['unseen creators']['llm']:.3f}*", f"<b>{un['error']:.3f}</b>, gain {un['gain'][0]:.3f} [{un['gain'][1]:.3f}, {un['gain'][2]:.3f}]; {L['unseen creators']['ours']:.3f}*", f"{pts[1]:g} of 6")}
{row("80% ranges", f"width {lp['baseline_width']:.2f}", f"<b>{pc(lp['inside'], 1)} inside</b>, width {lp['width']:.2f}", f"{pts[2]:g} of 4")}
{row("Trend Scout, hits in top 10", f"last month {W['last_month']:.1f}; random {W['random']:.1f}", f"<b>{W['hits']:.1f}</b>", f"{pts[3]:g} of 4")}
{row("Campaign Auditor, caught of 10", f"sudden-jump rule {A['baseline']['total']:.2f}", f"<b>{A['ours']['total']:.2f}</b> (inflated {A['ours']['inflated']:.1f} of 3, missing {A['ours']['missing']:.1f} of 3, unrelated {A['ours']['unrelated']:.1f} of 4)", f"{pts[4]:g} of 4")}
{row("Spending plan, five dates", f"most followed {lk(O['most_followed'])}; own planner {lk(O['own_planner'])}", f"<b>{lk(O['ours'])}</b>", f"{pts[5]:g} of 10")}</table>
<p class="s">Brackets are 95% bootstrap intervals over creators. *On the 200 posts the prompted model was given. With only three earlier posts visible, our error on unseen creators is {t3['error']:.3f}, against {t3['usual_error']:.3f} for the usual result, which sees ten.</p></section>
<section><h3>Spending plan with each agent removed (views over five dates)</h3><table><tr><th>Brief</th><th>Ours</th><th>Own planner, no agents</th><th>Most followed</th><th>Without Intel</th><th>Without Trend</th><th>Without Auditor</th></tr>{brief_rows}</table>
<div class="g"><div><h3>{NAMES[P['official']]}, date by date</h3><table><tr><th>Date</th><th>Ours</th><th>Own planner</th><th>Most followed</th></tr>{dates}</table></div><div><h3>When 20% of creators are altered</h3><table><tr><th>Brief</th><th>Wasted without auditor</th><th>With auditor</th><th>Views</th></tr>{waste}</table></div></div>
<p>We wrote the scored brief in the sample format and chose it because it was then the steadiest of {R['briefs']} products on the tuning and these same rehearsal dates. Its win here is therefore a selected result and flatters us; only the final test is a fair score for it. {other} One viral post can decide five plans. Leaving out our best date ({best['date']}), the totals are {lk(rest['ours'])} for us, {lk(rest['own_planner'])} for our own planner and {lk(rest['most_followed'])} for the most followed. That is why we also ran the larger test below.</p></section>
<section class="keep"><h2>{R['campaigns']} rehearsal campaigns, not five</h2><div class="g" style="grid-template-columns:1.25fr 1fr"><div>{bars()}<p class="s">Views earned over five rehearsal dates, scaled within each product. <span style="color:#5b2be0">■</span> ours <span style="color:#c2410c">■</span> most followed <span style="color:#8a8794">■</span> own planner, no agents. Right: ours against most followed.</p></div>
<div><p>We ran {R['briefs']} products on five dates that were not used to set the planner or the agents (they did help us choose the scored brief).</p><ul><li><b>Against the most-followed plan:</b> {1 + R['most']['typical_gain']:.1f} times the views in a typical campaign, winning {pc(R['most']['wins'])} of them. All views added up: {R['most']['total_ratio']:.1f} times.</li><li><b>Against our own planner without agents:</b> {sg(R['own']['typical_gain'])} on average (95% interval {sg(R['own']['low'])} to {sg(R['own']['high'])}), winning {pc(R['own']['wins'])}, with {pc(R['own']['ties'])} ties and a median gain of {100 * R['own']['median_gain']:.0f}%.{' The interval includes zero, so we cannot claim the agents add views when numbers are honest.' if R['own']['low'] <= 0 else ''} On the tuning dates it was {sg(U['own']['typical_gain'])} ({sg(U['own']['low'])} to {sg(U['own']['high'])}).</li><li><b>Ranges for whole plans:</b> {pc(R['inside'])} of totals fell inside their 80% range ({pc(U['inside'])} on tuning dates).{' They are too narrow, so treat the low estimate with care.' if R['inside'] < .75 else ''}</li></ul>
<h3>The test that changed our system</h3><p>Our first version beat the baselines on three briefs. The larger test, on tuning dates, showed it losing to our own simple planner by about 10% (recorded in <code>docs/development_log.md</code>). The auditor was flagging creators who were truly taking off. We rebuilt it around likes, trained it on more examples and tested when to act. With tampered creators, the policy we chose wastes ₹{inr(now['wasted'])} a campaign against ₹{inr(none['wasted'])} with no auditor. With honest numbers the policies differ by less than the noise ({sg(now['honest_typical'])} for ours, {sg(none['honest_typical'])} with no auditor), so the auditor is insurance, not extra reach.</p></div></div></section>
<section><h2>Errors and limits</h2><div class="g"><ul><li><b>Trend Scout barely helps the plan.</b> A growing topic also brings more competing posts, so a creator on it earns no more per post. Its weight is learned from data ({beta:+.3f} here), and we use it to suggest topics and raise disagreements.</li><li><b>Hits and flops are mostly missed.</b> Error is {E['by_outcome']['normal']['error']:.2f} on normal posts but {E['by_outcome']['hit (over twice usual)']['error']:.2f} on posts that more than double the usual result.</li><li><b>{worst[0]}</b> is our worst category (error {worst[1]['error']:.2f}, only {pc(worst[1]['inside'])} inside the range).</li></ul><ul><li><b>Inflated views are hard to catch:</b> {A['ours']['inflated']:.1f} of 3.</li><li><b>Agents do not help every brief.</b> {say('intel', 'Influencer Intel')} {say('auditor', 'the Campaign Auditor')} The auditor pays off when numbers are faked, not when they are honest.</li><li><b>Our fakes are simple.</b> They raise views but not likes, as the rules describe. Views bought together with likes would probably slip through.</li><li><b>Settling disagreements changes little.</b> {llmsay}</li><li><b>The language model baseline is small.</b> A stronger one would be harder to beat.</li><li><b>Past posts suggest what may work; they do not prove what will.</b> Real brand posts may perform differently from a creator’s own.</li></ul></div></section>
<section class="keep"><div class="g"><div><img src="{pic('fake it')}" style="height:52mm;object-fit:cover;object-position:left bottom"><p class="s">Anyone can fake a creator’s numbers in the app and see whether the auditor notices.</p></div><div><img src="{pic('debrief')}" style="height:52mm;object-fit:cover;object-position:left top"><p class="s">The Time Machine after 28 days, with the forecast range on the right.</p></div></div></section>
<section class="keep"><h2>Running cost</h2><p>Everything runs on one laptop (RTX 5050, 23 GB of memory). A new brief takes about 5 to 25 seconds, mostly for reading creators’ titles, which is done once per topic; a change by chat takes about 2 to 6 seconds. Settling disagreements took {P['arbiter']['calls']} calls over {nplans} test plans, about {P['arbiter']['tokens_in'] / max(P['arbiter']['calls'], 1):.0f} tokens in and {P['arbiter']['tokens_out'] / max(P['arbiter']['calls'], 1):.0f} out per call. API cost per plan is zero. If the language model is unavailable, written rules take over. <code>python scripts/reproduce.py {S}</code> repeats every result.</p>
<p class="s"><b>Declared:</b> YouNiverse (CC BY 4.0); LightGBM, scikit-learn, SciPy with HiGHS, Polars, FastAPI; Qwen 3.5 4B through Ollama (Apache 2.0); Material Web, Material Symbols and Roboto Flex by Google; Claude Code as AI coding tool.</p></section>"""


def main():
    from playwright.sync_api import sync_playwright
    from pypdf import PdfReader
    out = REP / f"report_{S}.pdf"
    with sync_playwright() as p:
        b = p.chromium.launch(channel="msedge"); g = b.new_page(); g.set_content(H, wait_until="load")
        g.pdf(path=out, prefer_css_page_size=True, print_background=True, display_header_footer=True, header_template="<span></span>", footer_template='<div style="font-size:7pt;width:100%;text-align:right;padding-right:15mm;color:#55525f"><span class="pageNumber"></span> of <span class="totalPages"></span></div>'); b.close()
    n = len(PdfReader(out).pages)
    print(out, n, "pages"); assert n <= 6, "the rules allow at most 6 pages"


if __name__ == "__main__":
    main()
