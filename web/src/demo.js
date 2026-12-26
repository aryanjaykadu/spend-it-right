// Always-on demo: answers the page's requests from recordings of the real system (scripts/make_demo.py). No server and no model runs here.
(() => {
  const real = window.fetch.bind(window), get = f => real(`data/${f}.json`).then(r => r.json()), start = get('start'), files = {}, S = new Map();
  const words = {'sunscreen-students': /college|sunscreen|sun ?cream|spf/, sunscreen: /sunscreen for daily use/, headset: /headset|gaming|game/, snack: /snack|protein|bar\b/, phone: /phone|mobile/, dogs: /dog|pet|puppy/, stroller: /stroller|baby|pram|parent/, earbuds: /earbud|earphone|headphone|speaker/, yoga: /yoga|mat\b|exercise/, maths: /math|tuition|tutor|school|course/};
  const wait = ms => new Promise(r => setTimeout(r, ms)), copy = x => JSON.parse(JSON.stringify(x));
  const json = (x, status = 200) => new Response(JSON.stringify(x), {status, headers: {'content-type': 'application/json'}});
  const slow = (x, steps = [], ms = 500) => new Response(new ReadableStream({async start(c) { const e = new TextEncoder(); for (const s of steps) { c.enqueue(e.encode(JSON.stringify({step: s}) + '\n')); await wait(ms); } if (!steps.length) await wait(ms); c.enqueue(e.encode(JSON.stringify(x.error ? {error: x.error} : {done: x}) + '\n')); c.close(); }}), {headers: {'content-type': 'application/x-ndjson'}});
  const load = k => files[k] ||= get(k), tidy = s => s.toLowerCase().replace(/[^\p{L}\p{N}₹ ]/gu, ' ').replace(/\s+/g, ' ').trim();
  const here = s => s.data[s.path], plan = s => { const p = copy(here(s).plan); p.id = s.id; p.version = s.version; p.can_undo = s.back.length > 0; return p; };
  const save = s => { try { sessionStorage.setItem('demo', JSON.stringify({id: s.id, key: s.key, path: s.path, version: s.version, back: s.back, sealed: s.sealed})); } catch {} };
  const fix = (x, s) => { const y = copy(x); if (y.reply) y.reply = y.reply.replace(/version \d+/i, m => m.replace(/\d+/, s.version)); if (y.plan) y.plan = plan(s); return y; };
  async function open(key, path = '') { const s = {id: 'demo' + Math.random().toString(36).slice(2, 10), key, data: await load(key), path, version: 1, back: [], sealed: false}; S.set(s.id, s); save(s); return s; }
  function money(t) { for (const [w, n] of Object.entries({four: 4, five: 5, six: 6, seven: 7, eight: 8, nine: 9, ten: 10, eleven: 11, twelve: 12})) t = t.replace(new RegExp(`\\b${w}\\b`), n); const m = t.replace(/(\d),(?=\d)/g, '$1').match(/(\d+(?:\.\d+)?)\s*(lakh|lac|l\b|k\b|crore)?/); if (!m) return 0; return +m[1] * ({lakh: 1e5, lac: 1e5, l: 1e5, k: 1e3, crore: 1e7}[m[2]] || 1); }
  const paths = s => Object.keys(s.data).filter(k => k !== 'next' && (s.path ? k.startsWith(s.path + '|') && !k.slice(s.path.length + 1).includes('|') : k && !k.includes('|'))).map(k => [s.path ? k.slice(s.path.length + 1) : k, k]);
  function go(s, k) { s.back.push(s.path); s.path = k; s.version++; s.sealed = false; save(s); return {...copy(here(s).reply || {}), plan: plan(s)}; }
  const say = (text, extra = {}) => ({reply: text, checked: '', ...extra});
  function answer(s, m) {
    const t = tidy(m), H = here(s), P = H.plan, E = paths(s), Q = Object.entries(H.ask || {}), exact = E.find(([a]) => tidy(a) === t) || null;
    if (/\bundo\b|go back|revert/.test(t) && s.back.length) return undo(s);
    if (exact) return go(s, exact[1]);
    const q = Q.find(([a]) => tidy(a) === t); if (q) return fix(q[1], s);
    const all = [...P.lines, ...P.rejected], who = all.find(x => t.includes(tidy(x.name))) || all.find(x => t.split(' ').includes(tidy(x.name).split(' ')[0]) && t.split(' ').length < 9);
    const drop = /\b(remove|drop|leave out|without|exclude|hata|nika)/.test(t), num = money(m.toLowerCase());
    if (who && drop) { const e = E.find(([a]) => a === `Remove ${who.name}`); if (e) return go(s, e[1]); }
    else if (who) { const f = Q.find(([a]) => a === `Why not ${who.name}?`) || Q.find(([a]) => a === `Why ${who.name}?`); if (f) return fix(f[1], s); }
    if (/budget|lakh|spend|₹|\bcut\b/.test(t) && num) { const e = E.find(([a]) => a.startsWith('Cut') && money(a) === num); if (e) return go(s, e[1]); if (num === P.limits.budget) return say('The budget is already that.'); }
    if (/creator|people|influencer/.test(t) && /at ?least|minimum|more|kam se kam|back/.test(t) && !/why/.test(t)) { const e = E.find(([a]) => a.startsWith('Back at least') && (!num || +a.match(/\d+/)[0] === num)); if (e) return go(s, e[1]); }
    for (const [re, a] of [[/why not/, 'Why not this creator?'], [/sure|confiden|certain|trust|accura/, 'How sure is this?'], [/risk|worst|safe/, 'Who is risky?'], [/limit|rule/, 'What are the limits?'], [/what.*change|wrong/, 'What would change the plan?'], [/best|top|strongest/, 'Which creator is best?'], [/cost|price|much/, 'How much does it cost?'], [/topic/, 'Why these topics?'], [/left out|reject/, 'What did you leave out?'], [/why/, 'Why this creator?'], [/help|can you|^hi|hello/, 'What can you do?']]) if (re.test(t)) { const f = Q.find(([x]) => x === a); if (f) return fix(f[1], s); }
    const o = E.filter(([a]) => !a.startsWith('risk')).map(([a]) => `“${a}”`).slice(0, 5);
    return say(`This always-on page replays recorded answers, and I have none for that. ${o.length ? `Try ${o.join(', ')}, or ask` : 'Ask'} “Why ${P.lines[0].name}?”. The live app answers anything.`);
  }
  function undo(s) { if (!s.back.length) return {error: 'There is nothing to undo.'}; s.path = s.back.pop(); s.version++; s.sealed = false; save(s); return say('The last change is undone.', {plan: plan(s)}); }
  async function find(id) { if (S.has(id)) return S.get(id); try { const x = JSON.parse(sessionStorage.getItem('demo')); if (x?.id === id) { x.data = await load(x.key); S.set(id, x); return x; } } catch {} return null; }
  const api = {
    async plan(b) {
      const g = (await start).goals, t = (b.text || '').toLowerCase(); let k = b.sample && g[b.sample] ? b.sample : Object.keys(g).find(k => tidy(g[k]) === tidy(t)), near = false;
      if (!k) { k = ['sunscreen', ...Object.keys(words)].find(k => g[k] && words[k].test(t)); near = true; }
      if (!k) return slow({error: `This always-on page has recorded plans for a few goals. Try ${Object.keys(g).filter(k => k !== 'sunscreen-students').map(k => ({sunscreen: 'a sunscreen', headset: 'a gaming headset', snack: 'a protein snack', phone: 'a budget phone', dogs: 'dog treats', stroller: 'a baby stroller', earbuds: 'earbuds', yoga: 'a yoga mat', maths: 'online maths'})[k]).join(', ')}. The live app plans any goal.`});
      const s = await open(k), p = plan(s), said = b.budget || (/\d/.test(t) && /lakh|lac|₹|budget/.test(t) ? money(t.slice(Math.max(0, t.search(/[\d,.]+\s*(lakh|lac)|₹|budget/)))) : 0);
      const n = []; if (near) n.push(`This always-on page shows the recorded plan for: “${g[k]}”`); if (said && said !== p.limits.budget) n.push(`It is recorded for ₹10,00,000. You can then cut the budget to ₹8,00,000 or ₹6,00,000 in the chat.`);
      p.notes = [...n, ...(p.notes || [])]; return slow(p, ['Reading the brief', 'Asking the three agents', 'Settling disagreements', 'Choosing the best plan'], 450);
    },
    async say(b, s) { return slow(answer(s, b.message), [], 450); },
    async risk(b, s) { const e = paths(s).find(([a]) => a === `risk ${b.level}`); if (e) return slow(go(s, e[1])); if (s.path.startsWith('risk') && s.data[b.level === s.data[''].plan.risk_level ? '' : `risk ${b.level}`]) { const k = b.level === s.data[''].plan.risk_level ? '' : `risk ${b.level}`; s.back.push(s.path); s.path = k; s.version++; s.sealed = false; save(s); return slow({...copy(here(s).reply || say('The balanced plan is back.')), plan: plan(s)}); } return slow({error: 'This always-on page has no recording of that risk level after a change. Undo the change first.'}); },
    async undo(b, s) { return slow(undo(s), [], 250); },
    async dial(b, s) { return slow(copy(here(s).dial), [], 150); },
    async without(b, s) { return slow(copy(here(s).without), [], 200); },
    async debate(b, s) { return slow(copy(here(s).debate[b.cid || ''] || {error: 'This always-on page has no recording of that debate. Pick another creator.'})); },
    async tamper(b, s) { return slow(copy(here(s).tamper[`${b.cid}/${b.kind}`] || {error: 'This always-on page has no recording of that. Pick one of the first creators.'})); },
    async approve(b, s) { await wait(250); s.sealed = true; save(s); return json(fix(here(s).approve, s)); },
    async replay(b, s) { return slow(copy(here(s).replay)); },
    async next(b, s) { if (!s.data.next) return slow({error: 'No later dates are recorded.'}); const n = await open(s.key, 'next'); return slow(plan(n), ['Learning from the results', 'Choosing the best plan']); }
  };
  window.fetch = async (u, o) => {
    if (typeof u !== 'string' || !u.startsWith('/api/')) return real(u, o);
    const [, , name, id] = u.split('/'); if (name === 'info' || name === 'record') return json((await start)[name]);
    if (name === 'session') { const s = await find(decodeURIComponent(id)); return s ? json({plan: plan(s), sealed: s.sealed ? {approved: here(s).approve.approved, seal: here(s).approve.seal, can_replay: true} : null}) : json({detail: 'This plan has expired. Make a new one.'}, 404); }
    const b = JSON.parse(o?.body || '{}'), s = name === 'plan' ? null : await find(b.session); if (name !== 'plan' && !s) return json({detail: 'This plan has expired. Make a new one.'}, 404);
    return api[name](b, s);
  };
})();
