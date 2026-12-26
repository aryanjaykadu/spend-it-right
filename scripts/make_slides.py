"""Build a searchable PDF from local result files and optionally export the PowerPoint layout."""
import argparse
import base64
import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REP = ROOT / 'reports'
arg = argparse.ArgumentParser(description=__doc__)
arg.add_argument('split', choices=['dev', 'final'], default='dev', nargs='?')
arg.add_argument('--layout', type=Path, help='Optional JSON for scripts/pitch.mjs')
args = arg.parse_args()


def read(name, split=args.split):
    return json.loads((REP / f'{split}_{name}.json').read_text(encoding='utf8'))


I, T, A, P, L = map(read, ['intel', 'trends', 'auditor', 'plan', 'llm'])
R = read('campaigns', 'dev')['rehearsal']
V = read('policy', 'dev')['policies']
lp, un, t3 = I['later posts'], I['unseen creators'], I['unseen, three posts only']
camera = P['briefs']['camera']
O = camera['total']
W = T['average']
period = 'Rehearsal, 10 June to 4 August 2019' if args.split == 'dev' else 'Final test, 5 August to 29 September 2019'
blue, red, navy, white = '#436397', '#A74660', '#2B3757', '#FFFFFF'
pale, rose = '#E7EEF8', '#F8E6EB'
slides = []


def add(kind, x, y, w, h, **kw):
    assert 0 <= x < x+w <= 1601 and 0 <= y < y+h <= 901, (kind, x, y, w, h)
    slides[-1]['items'].append(dict(kind=kind, x=x, y=y, w=w, h=h, **kw))


def txt(x, y, w, h, text, size=26, color=navy, bold=False, align='left', role='other', heavy=False):
    add('text', x, y, w, h, text=str(text), size=round(size*1.5)/1.5, color=color,
        bold=bold, align=align, role=role, font='Arial Black' if heavy else 'Arial')


def shape(x, y, w, h, fill, line='none', geometry='roundRect', dashed=False, stroke=1.6):
    add('shape', x, y, w, h, geometry=geometry, fill=fill, line=line, dashed=dashed, stroke=stroke)


def image(x, y, w, h, name, alt):
    path = 'web/brand/icon-192.png' if name == 'icon' else f'reports/pictures/{name}.png'
    add('image', x, y, w, h, path=path, alt=alt)


def table(x, y, h, widths, values, size=23):
    add('table', x, y, sum(widths), h, widths=widths, values=values, size=round(size*1.5)/1.5)


def panel(x, y, w, h, label, tone=blue):
    shape(x, y, w, h, 'none', '#99B2DE' if tone == blue else '#DB9BAD', dashed=True, stroke=2)
    a = min(w-40, max(240, len(label)*13+60))
    left = x+(w-a)/2
    shape(left, y-23, a, 46, tone)
    txt(left+3, y-22, a-6, 44, label, 23, white, True, 'center')


def point(x, y, w, h, heading, body, tone=blue, size=25):
    shape(x, y, w, h, pale if tone == blue else rose)
    txt(x+22, y+12, w-44, 40, heading, 27, tone, True)
    txt(x+22, y+58, w-44, h-76, body, size)


def start(section, title, source, notes):
    slides.append(dict(source=source, notes=notes, items=[]))
    for i, tab in enumerate(['The brief', 'The plan', 'The agents', 'Results', 'Live demo', 'Appendix']):
        x = 31 + i*212
        active = i == section
        shape(x, 17, 210, 49, blue if active else white, blue if active else '#88A2D4', 'chevron')
        txt(x+16, 18, 180, 47, tab, 21, white if active else blue, True, 'center')
    image(1325, 13, 56, 56, 'icon', 'Spend It Right app')
    txt(1388, 13, 137, 30, 'Spend It Right', 19, blue, True)
    txt(1388, 41, 137, 26, 'TheMentalist', 17)
    image(1531, 12, 57, 57, 'iit-patna', 'IIT Patna')
    txt(36, 75, 1528, 61, title, 38, navy, True, 'center', role='title', heavy=True)
    txt(38, 849, 1470, 35, source, 18, '#45506A')
    txt(1518, 848, 54, 36, len(slides), 20, navy, True, 'right', role='page')
    for i, shade in enumerate(['#A2B8E1','#A7ADDA','#C1A9C8','#E7A2B8']):
        shape(i*400, 890, 400, 10, shade, geometry='rect')


slides.append(dict(items=[], source='EnCode 2027 • Live2.ai. Team photos and IIT Patna seal supplied by the team.',
                   notes='Imagine you manage a camera launch. Your budget is fixed today. In 28 days you will have to defend every purchase.'))
image(0, 0, 1600, 900, 'skyline', 'The team’s illustrated skyline and road')
image(77, 36, 109, 109, 'icon', 'Spend It Right app')
txt(207, 31, 700, 73, 'Spend It Right', 56, blue, True, heavy=True)
txt(210, 105, 765, 40, 'EnCode 2027  •  IIT Guwahati  •  Live2.ai', 26, navy, True)
txt(73, 171, 985, 99, 'Which creators get', 80, navy, True, heavy=True)
txt(73, 268, 995, 112, 'your ₹10 lakh?', 86, navy, True, heavy=True)
txt(79, 395, 840, 91, 'Choose who to pay, challenge the forecast and see what happened over the next 28 days.', 32)
txt(1114, 74, 411, 48, 'A beginner camera launch', 26, navy, True, 'center')
txt(1113, 121, 413, 64, 'Who gets the shot?', 33, red, True, 'center')
image(914, 241, 547, 602, 'creator', 'A creator demonstrates a camera')
txt(1489, 721, 76, 30, 'Day', 22, navy, True, 'center')
txt(1489, 750, 76, 42, '28', 30, red, True, 'center')
txt(98, 521, 462, 56, 'TheMentalist', 38, white, True, heavy=True)
image(665, 522, 55, 55, 'iit-patna', 'IIT Patna seal')
txt(728, 525, 141, 49, 'IIT Patna', 27, white, True, 'center')
for i, (photo, name, role, tag, tone) in enumerate([
    ('deepanshu', 'Deepanshu Dash', 'Designer', 'Astronomy Specialist', '#B83356'),
    ('aryan', 'Aryan Ajay Kadu', 'Team Lead', 'Motorsport Expert', '#305DB2'),
    ('shantanu', 'Shantanu Sardar', 'Market Research', 'Chem Engineer', '#965700'),
    ('anirudh', 'Anirudh Karthikeyan', 'Analyst', 'Proficient Physicist', '#077C6B')
]):
    x = 179+200*i
    image(x-49.5, 607.5, 99, 99, photo, name)
    txt(x-99, 716, 198, 29, name, 18 if i == 3 else 20, navy, True, 'center')
    txt(x-99, 746, 198, 25, role, 18, tone, True, 'center')
    txt(x-99, 770, 198, 27, tag, 17, tone, False, 'center')


start(0, 'A camera launch has a fixed budget and an uncertain audience',
      'EnCode 2027 problem statement and the beginner camera brief. Prices follow the challenge rules.',
      'Ask the audience to choose between buying the largest accounts and backing creators likely to publish relevant videos. Each plan faces the same limits.')
panel(36, 183, 600, 638, 'The manager’s brief', red)
txt(65, 232, 542, 95, '₹10 lakh', 68, red, True, 'center', heavy=True)
txt(72, 330, 528, 106, 'Reach first-time camera buyers through creators who teach photography.', 29, navy, True, 'center')
point(60, 468, 552, 148, 'Before approval', 'How likely is each creator to post, and how many views could those videos earn?')
point(60, 635, 552, 163, 'After 28 days', 'Which posts appeared? Who performed well enough to hire again?', red)
panel(663, 183, 899, 638, 'Rules for each plan')
table(688, 229, 387, [345, 504], [
    ['Decision', 'Limit'],
    ['Campaign length', '28 days'],
    ['Creator count', 'At least 4 creators'],
    ['Large accounts', 'At most 2 with 10 lakh or more followers'],
    ['Posts per creator', 'Up to 3'],
    ['Spend per creator', 'Up to 35% of the budget (₹3.5 lakh)']
], 23)
point(688, 640, 849, 156, 'How we judge a plan', 'We count views on the creators’ next eligible uploads. If a creator never publishes, the paid slot earns zero views.')

start(1, 'The manager can change the plan before approving it',
      'Sunscreen demo, 10 June 2019. Creator names in the screenshot are aliases. The app simulates purchases.',
      'Open the first recommendation. Show the price, prior results and expected views. Invite the judge to change one limit before you approve.')
panel(36, 183, 1010, 638, 'The original sunscreen plan')
image(56, 226, 970, 505, 'plan', 'The sunscreen plan with six creators and 11 posts')
txt(65, 743, 952, 54, 'Six creators can publish 11 posts for ₹9,92,000.', 27, blue, True, 'center')
panel(1070, 183, 492, 638, 'Questions to ask', red)
point(1091, 226, 450, 174, 'Why this creator?', 'Open their recent results and see how the forecast compares with their usual views.')
point(1091, 417, 450, 174, 'What if I want nine?', 'Ask for at least nine creators. The planner recalculates the purchases under the same budget.', red, 24)
point(1091, 608, 450, 188, 'What changed?', 'Check fees, posts and expected views side by side. Undo the change or approve it.')

start(2, 'Three agents weigh reach, timing and reliability',
      'Camera rehearsal decision log and planner rules. The example is anonymous. A warning calls for review.',
      'A strong forecast and an unusual spike can both be true. The decision record explains how the planner controls the amount at risk.')
for i, (label, q, evidence, use) in enumerate([
    ('Influencer Intel', 'Will they publish?', 'LightGBM estimates how many posts a creator will publish and the views each could earn.', 'Inputs include past uploads, channel growth and results for similar titles.'),
    ('Trend Scout', 'Is interest growing?', 'The model ranks 400 topics by expected growth over the next four weeks.', 'It uses recent activity and seasonal patterns to suggest angles for a post.'),
    ('Campaign Auditor', 'Do the numbers add up?', 'The auditor checks for spikes in views without a similar rise in likes, missing posts and changes in topic.', 'A warning reduces how much the planner is willing to spend.')
]):
    x = 36+i*516
    tone = red if i == 1 else blue
    panel(x, 183, 494, 363, label, tone)
    txt(x+20, 224, 454, 51, q, 29, tone, True, 'center')
    txt(x+24, 285, 446, 121, evidence, 25)
    txt(x+24, 413, 446, 112, use, 24)
panel(36, 593, 1526, 228, 'One camera recommendation', red)
for i,(head, body) in enumerate([
    ('The disagreement', 'Intel expected strong views. The auditor flagged a sudden rise in the creator’s history.'),
    ('The decision', 'Qwen capped the purchase at one post and saved its reason for the manager.'),
    ('The allocation', 'The optimiser selects whole posts and checks every budget and creator limit.')]):
    point(56+i*502, 631, 482, 166, head, body, red if i == 1 else blue, 23)

start(2, 'The auditor cut spending on altered histories by about 90%',
      'Policy study on 21 tuning campaigns with 20% of histories altered. Detection averages use 20 separate rehearsal draws.',
      'We first penalised ordinary growth too aggressively. The revised approach lowers a creator’s estimated value as doubt rises. The tests only cover the changes we simulated.')
panel(36, 183, 741, 638, 'Average spend on altered histories')
for i,(label, key) in enumerate([('Without the auditor','no auditor'), ('With the auditor','chosen (value falls with doubt)')]):
    y=235+i*166
    value = round(V[key]['wasted'])
    amount = f'₹{value//100000},{value//1000%100:02},{value%1000:03}' if value>=100000 else f'₹{value:,}'
    txt(72, y, 669, 41, label, 28, navy, True, 'center')
    txt(72, y+41, 669, 103, amount, 62, red if not i else blue, True, 'center', heavy=True)
point(61, 588, 691, 209, 'What the test measures', 'We deliberately changed one in five creator histories, then reran the same briefs. We counted the rupees each plan allocated to those histories.', blue, 25)
panel(803, 183, 759, 638, 'How many changes did it find?', red)
dev_a=read('auditor','dev')
table(830, 230, 355, [286, 214, 205], [['Change', 'Jump rule', 'Auditor']]+[
    [label, f"{dev_a['baseline'][key]:.2f}", f"{dev_a['ours'][key]:.2f}"] for label,key in [
        ('Inflated views (3)','inflated'), ('Missing posts (3)','missing'), ('Off-topic posts (4)','unrelated'), ('Total out of 10','total')]], 23)
point(830, 607, 705, 190, 'The hardest case', 'On average, the auditor missed one of three inflated histories. A manager should verify evidence before acting on a warning.', red)

start(3, 'The camera plan earned '+f"{O['ours']/1e5:.1f} lakh views across five starts",
      period+'. Each row starts a separate 28-day campaign. Overlapping campaigns can include the same post.',
      'We selected this brief after looking at the rehearsal dates. Show the week it lost to the simple planner. The broader product comparison is more informative.')
panel(36, 183, 978, 638, 'Views by start date, in lakh')
cols = ['ours','own_planner','most_followed']
rows = [[d['date'][8:]+' '+('June' if d['date'][5:7]=='06' else 'July')]+[f'{d[k]/1e5:.1f}' for k in cols] for d in camera['dates']]
table(63, 236, 482, [192, 228, 250, 254],
      [['Start', 'Our plan', 'Simple planner', 'Most followed']]+rows+[['Total']+[f'{O[k]/1e5:.1f}' for k in cols]], 24)
txt(68, 731, 912, 73, 'The simple planner uses the same spending limits without the three agents.', 23, blue, True, 'center')
panel(1038, 183, 524, 638, 'What the total hides', red)
point(1061, 226, 478, 173, 'One strong week', f"The last start contributed {camera['dates'][-1]['ours']/O['ours']:.0%} of the views our camera plan earned across all five starts.")
point(1061, 417, 478, 178, 'A selection effect', 'We chose the camera after seeing rehearsal results across 21 products. This choice may flatter the planner.', red, 24)
point(1061, 613, 478, 184, 'A harder comparison', 'We also ran all 21 products on each of five rehearsal dates using the same written decision rule.', blue, 24)

m, a = R['most'], R['own']
n = R['campaigns']
start(3, f"The plan beat follower count in {round(n*m['wins'])} of {n} rehearsals",
      'June to August 2019. Typical gain uses the geometric mean of view ratios. The 95% interval resamples products. Start dates overlap.',
      'Against the simple planner, the median gain is zero. We cannot establish that the agents increased views on unaltered histories. The auditor is most useful in the stress test.')
panel(36, 183, 735, 638, 'Two ways to spend the same budget')
txt(68, 222, 671, 102, f"{1+m['typical_gain']:.2f}×", 72, blue, True, 'center', heavy=True)
txt(68, 326, 671, 78, 'the typical views of a plan that buys the most-followed creators first', 28, navy, True, 'center')
txt(68, 433, 671, 96, f"{a['typical_gain']:+.1%}", 67, red, True, 'center', heavy=True)
txt(65, 530, 677, 73, 'typical gain over the simple planner', 28, navy, True, 'center')
point(60, 626, 687, 170, 'Do the agents add views?', f"The 95% interval runs from {a['low']:.1%} to {a['high']:+.1%}. It includes zero, so the agents may add no views.", red, 25)
panel(797, 183, 765, 638, 'Win, tie or loss across 105 campaigns', red)
def record(label, stats):
    w, t = [round(n*stats[k]) for k in ('wins','ties')]
    return [label, str(w), str(t), str(n-w-t)]
table(823, 233, 236, [304,134,126,149], [['Compared with','Wins','Ties','Losses'],record('Most followed',m),record('Simple planner',a)], 24)
point(823, 489, 713, 148, 'One loss worth opening', 'On 24 June, the hair oil plan earned 8.7 lakh views. The most-followed creators earned 11.4 lakh.', red, 23)
point(823, 654, 713, 142, 'What a view can tell us', 'The replay counts real uploads. It cannot tell us how many extra sales a sponsorship would generate.', blue, 23)

start(4, 'Three more creators cost ₹8,000 and trim the forecast by 3,621 views',
      'Mobile web demo, 10 June 2019. The manager changes the minimum from four to nine. The ₹10 lakh ceiling stays fixed.',
      'Let a judge make the change. Show Compare changes from chat and explain why spreading the budget more widely may still be worth the small loss of forecast reach.')
panel(36, 183, 450, 638, 'Mobile comparison')
image(65, 222, 392, 575, 'mobile', 'Mobile comparison of forecast, spend and post count')
panel(511, 183, 1051, 638, 'The sunscreen decision', red)
table(536, 230, 353, [299,244,246,212], [
    ['Measure', 'Original', 'Revised', 'Change'],
    ['Spend', '₹9,92,000', '₹10,00,000', '+₹8,000'],
    ['Creators', '6', '9', '+3'],
    ['Posts', '11', '14', '+3'],
    ['Expected views', '17,22,960', '17,19,339', '−3,621']], 25)
point(536, 608, 487, 187, 'Keep the revision', 'Choose nine creators if a wider mix of voices matters more than a 0.21% drop in expected views.', blue, 24)
point(1041, 608, 496, 187, 'Undo the change', 'Return to six creators if reach comes first. Compare changes shows each fee and post count before approval.', red, 24)

start(4, 'One paid post never appeared. Next time, pay on publication',
      'Sunscreen replay, 10 June to 7 July 2019. The screenshot uses aliases. No real payments took place.',
      'Approve the revision first. The app records a fingerprint of the plan before revealing outcomes. A missing post cost the plan ₹12,000. Ask the judges which contract term they would change.')
panel(36, 183, 1010, 638, 'The approved plan after 28 days')
image(56, 226, 970, 506, 'debrief', 'Replay comparing actual sunscreen views against both benchmarks')
txt(56, 738, 970, 63, '16.8 lakh views came in against a forecast of 17.2 lakh.', 26, blue, True, 'center')
panel(1070, 183, 492, 638, 'Try the next decision', red)
point(1091, 229, 450, 179, 'On the laptop', 'Give the planner a new brief. Ask why a creator made the cut, change one rule and approve the result.', blue, 24)
point(1091, 425, 450, 177, 'On Android', 'Choose a product, date and strategy offline. Reveal the results or explore the three losses to follower count.', red, 24)
point(1091, 619, 450, 176, 'On a phone browser', 'Connect to the laptop for a fresh forecast. The Android app carries all 105 historical replays.', blue, 24)


start(5, f"Forecast error fell {lp['better_by']:.0%} against creators’ usual views",
      period+'. Mean absolute log error. Lower values are better. The Qwen tests use 100 posts per group.',
      'The usual baseline uses ten earlier posts. Qwen saw a smaller sample, so compare the model only on the same 100 examples. Discuss the weak result with just three posts.')
panel(36, 183, 935, 638, 'Post forecasts')
table(61, 230, 310, [350, 188, 170, 177], [['Test set', 'Posts', 'Usual', 'Our model']]+[
    [label, f"{v['posts']:,}", f"{v['usual_error']:.3f}", f"{v['error']:.3f}"]
    for label,v in [('Later posts',lp),('Unseen creators',un),('Three posts of history',t3)]], 23)
point(61, 563, 885, 234, 'The limit of a short history',
      f"With only three earlier posts to learn from, the model scored {t3['error']:.3f}. The ten-post baseline scored {t3['usual_error']:.3f}. A manager should treat a recommendation for a new creator with extra caution.", red, 26)
panel(997, 183, 565, 638, 'Matched Qwen samples', red)
table(1019, 232, 249, [201, 146, 174], [['Sample', 'Qwen', 'Our model']]+[
    [label, f"{L[k]['llm']:.3f}", f"{L[k]['ours']:.3f}"] for label,k in [('Later','later posts'), ('Unseen','unseen creators')]], 22)
point(1019, 501, 521, 296, 'What improved the forecasts?',
      'The model learns how similar titles performed for each creator. It also sees publishing frequency and channel growth. We wait seven days before using a post’s result.', blue, 25)

start(5, 'How each agent affected the four campaign totals',
      period+'. The table totals views in lakh over five starts for each brief. Each test removes one agent at a time.',
      'The camera total barely changes without the auditor. Do not attribute the clean-data improvement to fraud detection. The headset example shows that a simpler plan can win.')
panel(36, 183, 1526, 371, 'What changes when one agent steps out?')
table(59, 227, 300, [285,179,231,241,250,294], [
    ['Product', 'All agents', 'No Intel', 'No Trend Scout', 'No Auditor', 'Simple planner']]+[
    [label]+[f"{P['briefs'][key]['total'][k]/1e5:.1f}" for k in ['ours','without_intel','without_trend','without_auditor','own_planner']]
    for label,key in [('Beginner camera','camera'),('Sunscreen','sunscreen'),('Gaming headset','headset'),('Protein snack','snack')]], 23)
panel(36, 601, 1526, 220, 'What each test tells us', red)
point(56, 639, 481, 162, 'Trend Scout', f"It found {W['hits']:.1f} of the top ten topics against {W['last_month']:.1f} from last month’s list. It rarely changed spending.", blue, 23)
point(558, 639, 481, 162, 'Campaign Auditor', 'The auditor protects the budget in the altered-history test. That protection can cost views on ordinary histories.', red, 23)
point(1060, 639, 481, 162, 'The headset case', 'In the rehearsal, the simple planner earned 1.34 crore views. Our full plan earned 1.26 crore.', blue, 23)

start(5, 'Campaign forecasts still understate the risk',
      'YouNiverse, Horta Ribeiro and West (2021), CC BY 4.0, Zenodo 4650046. Early model checks and rehearsal logs.',
      'We tested corrections on earlier periods only and kept the deployed model unchanged. Do not present a low estimate as a guarantee. The rehearsal uses 2019 outcomes.')
panel(36, 183, 740, 638, 'How often did the 80% range hold?', red)
dev_lp = read('intel', 'dev')['later posts']
table(60, 232, 227, [320, 183, 189], [
    ['Rehearsal', 'Target', 'Actual'],
    ['Individual posts', '80%', f"{dev_lp['inside']:.1%}"],
    ['Whole campaigns', '80%', f"{R['inside']:.1%}"]], 24)
point(60, 480, 692, 143, 'Only 69 of 105 campaigns landed inside', 'A manager should budget for outcomes below the low estimate, even when individual forecasts look reliable.', red, 23)
point(60, 639, 692, 158, 'We tested two corrections', 'Across 315 earlier campaigns, both widened the ranges and covered fewer outcomes. We kept the original simulator.', blue, 23)
panel(803, 183, 759, 638, 'Data, spending rules and cost')
point(827, 225, 711, 175, '8,000 creators and 26.5 lakh posts', 'We held out 800 creators from training. The dataset ends in 2019 and contains mostly English content. Titles may have changed after upload.', blue, 23)
point(827, 417, 711, 182, 'How the optimiser values each post', 'It weights expected views at 70% and the low estimate at 30%. It then adjusts for the chance of publication and the reliability of the numbers.', red, 23)
point(827, 616, 711, 181, '5 to 25 seconds for a new brief', 'Qwen 3.5 4B runs locally on the test laptop with an RTX 5050. The planner pays no API fees. Written rules take over if Qwen is unavailable.', blue, 23)


def render(item):
    x,y,w,h = (item[k] for k in ('x','y','w','h'))
    loc = f'left:{x}px;top:{y}px;width:{w}px;height:{h}px;'
    if item['kind']=='image':
        data = base64.b64encode((ROOT/item['path']).read_bytes()).decode()
        return f'<img style="{loc}" alt="{html.escape(item["alt"])}" src="data:image/png;base64,{data}">'
    if item['kind']=='shape':
        g = item['geometry']
        fill = item['fill'] if item['fill']!='none' else 'transparent'
        line = item['line']
        if g=='chevron':
            return f'<div class="tab" style="{loc}background:{line}"><i style="background:{fill}"></i></div>'
        border = 'none' if line=='none' else f'{item["stroke"]}px {"dashed" if item["dashed"] else "solid"} {line}'
        radius = min(22, h/2) if g=='roundRect' else 0
        return f'<div style="{loc}background:{fill};border:{border};border-radius:{radius}px"></div>'
    if item['kind']=='table':
        cols = ''.join(f'<col style="width:{c}px">' for c in item['widths'])
        rows = ''.join('<tr style="height:'+str(h/len(item['values']))+'px">'+''.join(
            f'<td>{html.escape(cell)}</td>' for cell in row)+'</tr>' for row in item['values'])
        return f'<table style="{loc}font-size:{item["size"]}px"><colgroup>{cols}</colgroup>{rows}</table>'
    style = loc + f'font:{700 if item["bold"] else 400} {item["size"]}px/1.16 "{item["font"]}",Arial,sans-serif;color:{item["color"]};text-align:{item["align"]}'
    return f'<div class="word" style="{html.escape(style)}"><span>{html.escape(item["text"])}</span></div>'


css = """
@page{size:1600px 900px;margin:0}
*{box-sizing:border-box} body{margin:0;font-family:Arial,sans-serif;color:#2B3757}
section{width:1600px;height:900px;position:relative;break-after:page;overflow:hidden}
section:last-child{break-after:auto} section>*{position:absolute}img{object-fit:contain}
.word{display:flex;align-items:center}span{width:100%;white-space:pre-line}
.tab,.tab i{clip-path:polygon(0 0,90% 0,100% 50%,90% 100%,0 100%,10% 50%)}
.tab i{display:block;position:absolute;inset:2.5px 4px}
table{border-collapse:collapse;table-layout:fixed}td{padding:0 14px;line-height:1.15;vertical-align:middle}
tr:nth-child(even){background:#E7EEF8}tr:first-child{background:#436397;color:white;font-weight:bold}
td:first-child{font-weight:bold}
"""


def main():
    from playwright.sync_api import sync_playwright, Error
    from pypdf import PdfReader
    if args.layout:
        args.layout.parent.mkdir(parents=True, exist_ok=True)
        args.layout.write_text(json.dumps(slides, ensure_ascii=False), encoding='utf8')
    content = '<!doctype html><meta charset="utf-8"><title>Spend It Right</title><style>'+css+'</style>'
    content += ''.join('<section>'+''.join(map(render, s['items']))+'</section>' for s in slides)
    out = REP / f'presentation_{args.split}.pdf'
    with sync_playwright() as pw:
        try:
            browser = pw.chromium.launch(channel='msedge')
        except Error:
            browser = pw.chromium.launch()
        page = browser.new_page(viewport=dict(width=1600, height=900))
        page.set_content(content, wait_until='load')
        page.evaluate('document.fonts.ready')
        overflow = page.evaluate("""[...document.querySelectorAll('section')].flatMap((s,i)=>
            [...s.querySelectorAll('span,table')].filter(t=>t.tagName==='TABLE'?
            t.offsetHeight>parseFloat(t.style.height)+2:t.offsetHeight>t.parentElement.offsetHeight+2||
            t.scrollWidth>t.parentElement.offsetWidth+2).map(t=>[i+1,t.innerText.slice(0,55),t.offsetHeight]))""")
        if overflow:
            raise ValueError(overflow)
        page.pdf(path=out, prefer_css_page_size=True, print_background=True)
        browser.close()
    assert len(PdfReader(out).pages)==len(slides)
    print(out, len(slides), 'slides')


if __name__ == '__main__':
    main()
