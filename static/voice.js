'use strict'; {
// Talking to the plan and hearing it answer. Spoken words reach the app as an ordinary message; an approval only opens the app's own dialog.
// Voice.on({text, approve, consent, ready, interim, state, level, error, names, words})  .set({lang, rate, speak, barge})  .button(el)  .say(text)  .debate(turns, onTurn)  .hush()
// The browser's maker (Google or Microsoft) turns the sound into text, so nothing is recorded before Voice.allow(true).
const SR = window.SpeechRecognition || window.webkitSpeechRecognition, tts = window.speechSynthesis, Say = window.SpeechSynthesisUtterance, canSpeak = !!(tts && Say), phone = /Android|iP(hone|ad|od)/.test(navigator.userAgent);
const opt = {lang: 'en-IN', rate: 1, speak: 'on', barge: 'off'}, on = {}, wait = ms => new Promise(f => setTimeout(f, ms));
let state = SR ? 'idle' : 'unsupported', allowed = false; try { allowed = localStorage.getItem('voice-ok') === 'yes'; } catch { /* asked again next time */ }
const tell = (k, ...a) => { try { return on[k]?.(...a); } catch (e) { console.error(e); } };
const go = (s, why = '') => { if (!SR && s !== 'speaking') s = 'unsupported'; if (s === state && !why) return; state = s; tell('state', s, why); };

// ---- Hindi letters into the Latin spelling the chat rules read. Most words come out right letter by letter; the list holds those that do not.
const fold = s => s.normalize('NFD').replace(/[\u093c\u200b-\u200d]/g, '').replace(/ँ/g, 'ं').normalize('NFC'), pairs = s => { const a = fold(s).split(' '), o = Object.create(null); for (let i = 0; i < a.length; i += 2) o[a[i]] = a[i + 1]; return o; };
const HI = pairs('बजट budget हजार thousand सौ hundred मिलियन million रुपये rupees रुपए rupees रुपया rupees करें karo कीजिए karo कीजिये karo दीजिए do दीजिये do ज्यादा zyada नहीं nahi चाहिए chahiye केवल sirf दोगुना dugna डबल double प्रति per परसेंट percent पर्सेंट percent प्रतिशत percent क्रिएटर creator क्रिएटर्स creators पोस्ट post वीडियो video प्लान plan योजना plan रिस्क risk जोखिम risk सुरक्षित safer सेफ safer फॉलोअर followers फॉलोअर्स followers टॉपिक topic विषय topic अप्रूव approve मंजूर manzoor ठीक theek फाइनल final अनडू undo पहले pehle वाला wala ऐड add एड add रिमूव remove वाय why व्हाई why नॉट not तीन 3 चार 4 पांच 5 छह 6 छः 6 छे 6 सात 7 आठ 8 नौ 9 दस 10 ग्यारह 11 बारह 12 तेरह 13 चौदह 14 पंद्रह 15 सोलह 16 सत्रह 17 अठारह 18 उन्नीस 19 बीस 20 पच्चीस 25 तीस 30 पैंतीस 35 चालीस 40 पैंतालीस 45 पचास 50 साठ 60 सत्तर 70 पचहत्तर 75 अस्सी 80 नब्बे 90');
const CON = pairs('क k ख kh ग g घ gh च ch छ chh ज j झ jh ट t ठ th ड d ढ dh ण n त t थ th द d ध dh न n प p फ f ब b भ bh म m य y र r ल l व v श sh ष sh स s ह h'), VOW = pairs('अ a आ a इ i ई i उ u ऊ u ए e ऐ ai ओ o औ au ऑ o ा a ि i ी i ु u ू u े e ै ai ो o ौ au ॉ o ृ ri ं n ः h');
const latin = w => [...w].map((c, i) => CON[c] ? CON[c] + (/[\u0905-\u0939\u0902]/.test(w[i + 1]) ? 'a' : '') : VOW[c] ?? (/[\u0900-\u097f]/.test(c) ? '' : c)).join('');
const roman = t => { let o = ''; for (const w of fold(t).replace(/[०-९]/g, d => d.charCodeAt(0) - 0x966).replace(/।/g, '.').split(/(\s+|[.,?!%₹]+)/)) o += w === 'दो' ? /(?:^|\s)(?:kar|hata|nikal|jod|rakh|bana|badha|ghata|de|mat|add|remove|approve)\s*$/.test(o) ? 'do' : '2' : HI[w] ?? latin(w); return o; };

// ---- numbers: "eight lakh rupees", "nine lakh ninety-six thousand", "saadhe saat lakh"
const ONES = 'zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen'.split(' '), TENS = '- - twenty thirty forty fifty sixty seventy eighty ninety'.split(' '), W = Object.create(null);
ONES.forEach((w, i) => W[w] = i); TENS.forEach((w, i) => { if (i > 1) W[w] = i * 10; });
const NEAR = {__proto__: null, a: 1, to: 2, too: 2, for: 4, ate: 8, ek: 1, do: 2, teen: 3, char: 4, chaar: 4, paanch: 5, panch: 5, chhe: 6, che: 6, saat: 7, aath: 8, nau: 9, das: 10, bees: 20, pachas: 50, dedh: 1.5, dhai: 2.5, dhaai: 2.5}, MORE = {__proto__: null, saadhe: .5, sadhe: .5, sade: .5, sava: .25, paune: -.25};          // NEAR counts only right before lakh, crore and so on
const unit = (w = '') => /^la(?:kh|ck|c|akh)s?$/.test(w) ? 1e5 : /^(?:crores?|karod|cr)$/.test(w) ? 1e7 : /^(?:thousands?|hazaa?r)$/.test(w) ? 1e3 : w === 'hundred' ? 100 : 0, inr = n => Math.round(n).toLocaleString('en-IN');
const numbers = text => {
  const T = text.replace(/ty-(?=[a-z])/gi, 'ty ').split(/\s+/), low = T.map(w => w.toLowerCase().replace(/[.,?!]+$/, '')), stop = i => (T[i].match(/[.,?!]+$/) || [''])[0], out = [];
  const one = i => { let j = i, w = low[j], v, d = ''; const add = MORE[w] || 0; if (add) w = low[++j];          // [value, next place]
    if (/^₹?\d[\d,]*(?:\.\d+)?$/.test(w)) v = +w.replace(/[₹,]/g, ''); else if (w in W) { v = W[w]; if (v > 19 && !stop(j) && W[low[j + 1]] > 0 && W[low[j + 1]] < 10) v += W[low[++j]]; } else if (w in NEAR && unit(low[j + 1]) && !/^(?:half|of)$/.test(low[j - 1])) v = NEAR[w]; else return null;
    if (low[j + 1] === 'point') { let k = j + 1; while (/^\d+$/.test(low[k + 1]) || W[low[k + 1]] < 10) d += W[low[k + 1]] ?? low[k + 1], k++; if (d) v = +`${v}.${d}`, j = k; }
    if (low.slice(j + 1, j + 4).join(' ') === 'and a half') v += .5, j += 3; return [v + add, j + 1]; };
  for (let i = 0; i < T.length;) {
    let a = one(i), u = a && !stop(a[1] - 1) && unit(low[a[1]]), sum = 0, last = 1e9, n = 0, j, torn; const v = a?.[0], name = u;
    if (!u) { if (!a || a[1] === i + 1) out.push(T[i++]); else { out.push(v + stop(a[1] - 1)); i = a[1]; } continue; }
    while (a && u && u < last) { sum += a[0] * u; last = u; n++; j = a[1] + 1; if (stop(j - 1)) break; const k = j + /^(?:and|aur)$/.test(low[j]); a = one(k); u = a && unit(low[a[1]]);
      if (!a && low[k] && unit(low[k + 1])) torn = k; if (u && /^(?:per|each|har)$/.test(low[a[1] + 1]) && low.slice(Math.max(i - 3, 0), i).includes('budget')) break; }          // "budget 10 lakh 50 thousand per creator" is two sums
    if (torn) { out.push(v, T[torn], '(?)'); i = torn + 2; continue; }          // half a number is worse than none, so the app will ask again
    const s = stop(j - 1); if (!s && /^(?:rupees?|rupaye|rs)$/.test(low[j])) j++;
    out.push((n > 1 || name === 100 ? (sum < 1000 ? '' : '₹') + inr(sum) : `${+v.toFixed(3)} ${{1e5: 'lakh', 1e7: 'crore', 1e3: 'thousand'}[name]}`) + (s || stop(j - 1))); i = j; }
  return out.join(' '); };
const normalise = t => numbers(roman(String(t ?? '')).replace(/[’‘]/g, "'").replace(/\b(?:um+|uh+|hmm+)\b[,.]?/gi, '').replace(/\b([a-z]+)(?: \1\b)+/gi, '$1').replace(/\s+/g, ' ').trim());

// ---- creator names by sound: consonants in broad groups, vowels ignored after the first letter
const flat = s => roman(s).normalize('NFD').toLowerCase().replace(/'s\b/g, '').replace(/[a-z]+/g, w => W[w] < 11 ? W[w] : w).replace(/[^a-z0-9]/g, ''), key = s => s.replace(/^kn/, 'n').replace(/^wr/, 'r').replace(/ph/g, 'f').replace(/x/g, 'ks').replace(/ch/g, 'k').replace(/c(?=[eiy])/g, 's').replace(/[cq]/g, 'k').replace(/w/g, 'v').replace(/z/g, 'j').replace(/n(?=[pb])/g, 'm').replace(/^[aeiou]+/, 'A').replace(/[aeiouyh]/g, '').replace(/(.)\1+/g, '$1');
const lev = (a, b) => { let r = [...Array(b.length + 1).keys()]; for (let i = 1; i <= a.length; i++) { const n = [i]; for (let j = 1; j <= b.length; j++) n[j] = Math.min(r[j] + 1, n[j - 1] + 1, r[j - 1] + (a[i - 1] !== b[j - 1])); r = n; } return r[b.length]; }, gap = (a, b) => lev(a, b) / Math.max(a.length, b.length, 1);
const PLAIN = new Set('a an the and or but of in on to for from with by at is are was it this that them they him her me my we our you your i do does did not no why what who which how when can could should please plan budget lakh crore thousand million rupees money creator creators influencers channels post posts video videos followers topic topics risk safe safer bolder remove drop add include keep replace avoid cut set make give more less than most least only per percent 1 2 3 4 5 6 7 8 9 10 big small cheap cheaper best good value views approve undo change increase reduce back all everyone nobody food game gaming beauty travel cooking fitness kar karo ko ka ki ke se hai aur kam zyada hata hatao mat nahi kyon har'.split(' '));
const repair = (text, names = tell('names') || [], words = tell('words') || []) => {
  const T = text.split(/\s+/), low = T.map(flat), topic = new Set(words.flatMap(w => [w, ...w.split(' ')]).map(flat)), dull = w => PLAIN.has(w) || topic.has(w), N = [...new Set(names)].map(n => [n, flat(n)]).filter(x => x[1].length > 2), used = new Set(), found = [], near = [], fixes = [];
  const free = (i, k) => T.every((_, q) => q < i || q >= i + k || !used.has(q)), take = x => { if (free(x[1], x[2])) { for (let q = 0; q < x[2]; q++) used.add(x[1] + q); found.push(x); } };
  for (let i = 0; i < T.length; i++) for (let k = 1; k < 8 && i + k <= T.length; k++) {
    const part = low.slice(i, i + k), s = part.join(''), S = N.map(([n, f]) => [f === s ? 0 : .01 + .5 * gap(key(s), key(f)) + .5 * gap(s, f), n, f]).sort((a, b) => a[0] - b[0]), [b, c] = S; if (!b || !part[0] || !part[k - 1]) continue;
    const L = b[2].length, before = low[i - 1], topical = /^(?:as|topics?|content|videos?|channels?|creators?)$/.test(low[i + k]) || /^(?:topics?|avoid|on)$/.test(before);          // "add soap as a topic" is not about the creator Soup
    if (!b[0]) { if (k > 1 || /[A-Z]/.test(T[i]) || !dull(s) && !topical) near.push([0, i, k, b[1]]); continue; }
    if (s.length < 3 || part.every(dull) || topic.has(s) || k > 1 && (PLAIN.has(part[0]) || PLAIN.has(part[k - 1])) || topical) continue;
    const close = L < 6 ? key(s) === key(b[2]) && lev(s, b[2]) < 2 && /^(?:remove|drop|add|include|keep|replace|not|about|with|is)$/.test(before) : b[0] < (L < 8 ? .2 : .26);
    if (close && !(c && c[0] - b[0] < .1)) near.push([b[0], i, k, b[1]]); }
  near.sort((a, b) => a[0] - b[0] || b[2] - a[2]).forEach(take);
  for (const [d, i, k, n] of found.sort((a, b) => b[1] - a[1])) { const heard = T.slice(i, i + k).join(' '), end = heard.match(/(?:'s)?[,?!.]*$/)[0]; T.splice(i, k, n.replace(/\.+$/, '') + (end || n.match(/\.*$/)[0])); if (d) fixes.unshift({heard: heard.slice(0, heard.length - end.length), name: n}); }
  return {text: T.join(' '), fixes}; };
// Wider than the server's own test on purpose: whatever could count as an approval goes to the dialog and never to the chat
const approves = t => { const s = t.toLowerCase().split(/\bi mean\w*|\bmake that/).pop(); return /\b(?:approv\w+|go ahead|looks? (?:good|great|fine)|lock it|ship it|accept|confirm\w*|green ?light|good to go|proceed|sign\w* off|seal|manzoor|th[ei]+k hai|final kar ?do)\b/.test(s) && !/[?\d]|\b(?:no|not|never|(?:do|ca|wo|is|does|should|must)n'?t|cannot|but|except|lekin|before|after|later|when|if|until|why|how|what|too|remove|drop|add|replace|more|less|fewer|creators?|posts?|dates?|cost|risk|need|get|ask|send)\b/.test(s); };

// ---- listening
let ear = null, meter = 0;
const WHY = {'not-allowed': 'The microphone is blocked. Allow it in the address bar, or type instead.', 'audio-capture': 'No microphone was found.', network: 'The browser’s speech service cannot be reached. Please type instead.', 'language-not-supported': 'This browser cannot listen in that language.'};
const start = held => {
  if (!SR || ear || tell('ready') === false) return false; if (!allowed) { tell('consent'); return false; }
  hush(); let r, fin = '', mid = '', why = '', timer = 0, over = false; try { r = new SR(); } catch { go('blocked', WHY['not-allowed']); return false; }
  const rest = ms => { clearTimeout(timer); timer = setTimeout(() => me.stop(), ms); };
  const finish = () => { if (over) return; over = true; clearTimeout(timer); ear = null; meter++; tell('level', 0); const heard = `${fin} ${mid}`.trim();
    if (me.off) return go('idle'); if (heard) return deliver(heard); if (why === 'service-not-allowed') why = 'not-allowed';
    if (why && why !== 'network' && WHY[why]) go('blocked', WHY[why]); else go('idle'); tell('error', WHY[why] || 'I did not hear anything. Try again, a little closer to the microphone.', why || 'no-speech'); };
  const me = ear = {held, stop(off) { if (off) me.off = true; clearTimeout(timer); try { off ? r.abort() : r.stop(); } catch { /* it never started */ } off ? finish() : timer = setTimeout(finish, 2500); }, tap() { me.held = false; rest(fin || mid ? 1600 : 8000); }};
  r.lang = opt.lang; r.interimResults = true; r.continuous = !phone;          // Android repeats itself in continuous mode
  r.onresult = e => { if (over) return; fin = mid = ''; for (const x of e.results) x.isFinal ? fin += ' ' + x[0].transcript : mid += ' ' + x[0].transcript; tell('interim', `${fin} ${mid}`.replace(/\s+/g, ' ').trim()); if (!me.held) rest(1600); };
  r.onerror = e => why = e.error; r.onend = finish; go('listening'); level(); rest(held ? 30000 : 8000);
  try { r.start(); } catch { why = 'not-allowed'; finish(); } return true; };
const stop = off => ear?.stop(off);
const deliver = heard => { const {text, fixes} = repair(normalise(heard)); go('thinking'); const done = () => { if (state === 'thinking') go('idle'); };
  if (approves(text)) { if (on.approve) tell('approve', text); else tell('error', 'Please approve with the button on screen.', 'approve'); return done(); }
  Promise.resolve(tell('text', text, {heard, fixes})).then(done, done); };
// The real microphone level only if the microphone is already allowed; otherwise a calm pulse. It never asks.
const level = async loud => { const id = ++meter; let s, c, a, d, n = 0; const live = () => id === meter;
  const frame = t => { if (!live()) return; let v = .3 + .15 * Math.sin(t / 260); if (a) { a.getFloatTimeDomainData(d); v = Math.min(1, Math.sqrt(d.reduce((x, y) => x + y * y, 0) / d.length) * 7); } if (!loud) tell('level', v); else if (a && (n = v > .45 ? n + 1 : 0) > 12) { hush(); start(); return; } requestAnimationFrame(frame); }; requestAnimationFrame(frame);
  try { if (phone || !allowed || (await navigator.permissions.query({name: 'microphone'})).state !== 'granted' || !live()) return; s = await navigator.mediaDevices.getUserMedia({audio: {echoCancellation: true, noiseSuppression: true}}); if (live()) { c = new AudioContext(); const q = c.createAnalyser(); q.fftSize = 512; d = new Float32Array(512); c.createMediaStreamSource(s).connect(q); a = q; while (live()) await wait(100); } } catch { /* the pulse goes on */ } s?.getTracks().forEach(t => t.stop()); c?.close(); };

// ---- speaking
const spell = n => { for (const [v, w] of [[1e7, 'crore'], [1e5, 'lakh'], [1e3, 'thousand'], [100, 'hundred']]) if (n >= v) return `${spell(Math.floor(n / v))} ${w}${n % v ? ' ' + spell(n % v) : ''}`; return n < 20 ? ONES[n] : TENS[Math.floor(n / 10)] + (n % 10 ? '-' + ONES[n % 10] : ''); };
const speakable = t => String(t ?? '').replace(/https?:\S+/g, 'a link').replace(/["“”*_#`]|\p{Extended_Pictographic}|\ufe0f/gu, '').replace(/(\d{4})-(\d\d)-(\d\d)/g, (m, y, o, d) => new Date(y, o - 1, d).toLocaleDateString('en-GB', {day: 'numeric', month: 'long', year: 'numeric'})).replace(/(\d%?)\s*[–—-]\s*(?=₹?\d)/g, '$1 to ').replace(/&/g, ' and ').replace(/;/g, ',')
  .replace(/(₹\s*)?\b(\d+(?:,\d+)*)(\.\d+)?(\s*(?:lakh|crore|thousand)\b)?(%)?/g, (m, r, a, d, u, p) => { const n = +a.replace(/,/g, ''); return (r || d || a !== String(n) || u || n > 9999 ? spell(n) + (d ? ' point ' + [...d.slice(1)].map(x => ONES[x]).join(' ') : '') : a) + (u || '') + (r ? n === 1 && !u && !d ? ' rupee' : ' rupees' : '') + (p ? ' percent' : ''); }).replace(/\s+/g, ' ').trim();
// The first sentence or two, and never a long list
const brief = (t, more) => { const S = String(t ?? '').replace(/\s+/g, ' ').trim().match(/.+?(?:[.!?]+(?=\s+[A-Z₹“])|$)/g) || []; let o = '', n = 0; for (; n < S.length && n < 2; n++) { let s = S[n].trim(); const l = s.split(', '); if (l.length > 5) { s = l.slice(0, 3).join(', ') + '.'; more = true; } if (o && o.length + s.length > 260) break; o += (o && ' ') + s; } return o + (more || n < S.length ? ' The rest is on screen.' : ''); };
let talk = 0, cut = null, live = null;
const hush = () => { talk++; meter += !ear; if (canSpeak) try { tts.cancel(); } catch { /* nothing was playing */ } cut?.(); if (state === 'speaking') go('idle'); };
const rank = v => (/en[-_]IN/i.test(v.lang) ? 50 : /en[-_](GB|US|AU)/i.test(v.lang) ? 20 : 0) + (/natural|neural|online/i.test(v.name) ? 40 : /google|premium|enhanced/i.test(v.name) ? 15 : 0);
// Voices that work over the internet send the text to the browser's maker, so they too wait for consent
const voices = () => { try { return tts.getVoices().filter(v => /^en/i.test(v.lang) && (v.localService || allowed)).sort((a, b) => rank(b) - rank(a)); } catch { return []; } };
const ready = async () => { for (let i = 0; canSpeak && !tts.getVoices().length && i < 12; i++) await wait(100); await wait(60); };          // Chrome loads voices late, and drops what is said right after a cancel
// One short piece. Long ones are cut off by Chrome, and its queue can stick, so every piece has a time limit.
const piece = (text, {voice, pitch = 1, rate = 1}) => new Promise(f => { let t = 0; const r = opt.rate * rate, ms = text.length * 130 / r + 3000; let over = false; const end = ok => { if (over) return; over = true; clearTimeout(t); cut = null; f(ok); }; cut = () => end(false); if (!canSpeak) { t = setTimeout(end, text.length * 55, true); return; }
  const u = live = new Say(text), late = () => { tts.cancel(); end(true); }; if (voice) u.voice = voice; u.lang = voice?.lang || 'en-IN'; u.pitch = pitch; u.rate = r; u.onstart = () => { clearTimeout(t); t = setTimeout(late, ms); }; u.onend = () => end(true); u.onerror = e => end(e.error !== 'not-allowed'); t = setTimeout(late, 5000); try { tts.resume(); tts.speak(u); } catch { end(false); } });
const read = async (text, how, id) => { const s = speakable(text); for (const p of s.length < 171 ? [s] : s.match(/.{60,170}[.!?,](?=\s|$)|.{1,170}(?:\s|$)|\S{170}/g)) if (id !== talk || !await piece(p.trim(), how) || id !== talk) return false; return true; };
const perform = async f => { hush(); const id = talk; go('speaking'); await ready(); if (id !== talk) return false; if (opt.barge === 'on') level(true); let ok = false; try { ok = await f(id); } catch { /* silence is fine */ } if (id === talk) { meter++; go('idle'); } return ok; };
const say = async (t, o = {}) => opt.speak === 'on' && canSpeak && !ear && !document.hidden && t ? perform(id => read(o.full ? t : brief(t, o.more), {voice: voices()[0]}, id)) : false;
const CAST = {trend: [1.25, 1.06], intel: [1.02, 1.02], auditor: [.72, .92], planner: [.9, 1]};
const debate = async (turns, show = () => {}) => { if (!turns?.length || ear) return false; const tellTurn = (i, x) => { try { show(i, x); } catch (e) { console.error(e); } };
  const ok = await perform(async id => { const V = voices(), own = V.length > 3, who = Object.keys(CAST), mine = turns.map(x => x.key || {Trend: 'trend', Influencer: 'intel', Campaign: 'auditor'}[x.agent.split(' ')[0]] || 'planner');
    for (let i = 0; i < turns.length; i++) { if (id !== talk) return false; tellTurn(i, turns[i]); const [p, r] = CAST[mine[i]], q = who.indexOf(mine[i]); if (!await read(turns[i].text, {voice: V[(q + 1) % 4 % V.length], pitch: own ? 1 + (p - 1) / 3 : p, rate: r * 1.32}, id)) return false; if (!await new Promise(f => { cut = () => f(false); setTimeout(f, 220, true); })) return false; } return true; }); tellTurn(-1); return ok; };

// ---- hands: the microphone button, the space bar, and anything that should stop the talking
const button = el => { let t0 = 0, was = false, hand = false; el.dataset.voice = ''; el.addEventListener('contextmenu', e => e.preventDefault());
  el.addEventListener('pointerdown', e => { if (el.disabled || e.button) return; hand = true; was = !!ear; t0 = performance.now(); if (was) stop(); else if (allowed) { try { el.setPointerCapture(e.pointerId); } catch { /* a click still works */ } start(true); } });
  const up = () => { if (hand && !was && ear) { if (performance.now() - t0 > 350) stop(); else ear.tap(); } }; el.addEventListener('pointerup', up); el.addEventListener('pointercancel', up);
  el.addEventListener('click', () => { if (el.disabled) return; if (hand && (was || allowed)) { hand = false; return; } hand = false; if (ear) stop(); else if (state === 'speaking') hush(); else start(); }); };
let space = 0; const busyKey = e => e.ctrlKey || e.metaKey || e.altKey || e.composedPath().some(x => x.matches?.('input,textarea,select,button,a,summary,[contenteditable],[role=button],[role=switch],[role=slider],[role=option]') || /^MD-/.test(x.tagName));
const letGo = () => { clearTimeout(space); if (space && ear?.held) stop(); space = 0; };
addEventListener('pointerdown', e => { if (state === 'speaking' && !e.target.closest?.('[data-voice]')) hush(); }, true);
addEventListener('keydown', e => { if (state === 'speaking' && !/^(Shift|Control|Alt|Meta)/.test(e.key) && !(/^( |Enter)$/.test(e.key) && e.target.closest?.('[data-voice]'))) hush(); if (e.key === 'Escape' && ear) stop(true); }, true);
addEventListener('keydown', e => { if (e.code !== 'Space' || e.defaultPrevented || !SR || !on.text || busyKey(e) || tell('ready') === false) return; e.preventDefault(); if (!e.repeat && !space) space = setTimeout(start, 180, true); });
addEventListener('keyup', e => { if (e.code === 'Space') letGo(); }); addEventListener('blur', letGo);
document.addEventListener('visibilitychange', () => { if (document.hidden) { stop(true); hush(); } }); addEventListener('pagehide', hush);

window.Voice = {
  on(o) { Object.assign(on, o); }, set(o = {}) { for (const [k, l] of [['lang', ['en-IN', 'hi-IN']], ['speak', ['on', 'off']], ['barge', ['on', 'off']]]) if (l.includes(o[k])) opt[k] = o[k]; if (+o.rate) opt.rate = Math.min(1.5, Math.max(.6, +o.rate)); if (opt.speak === 'off' && state === 'speaking') hush(); },
  allow(yes) { allowed = !!yes; try { yes ? localStorage.setItem('voice-ok', 'yes') : localStorage.removeItem('voice-ok'); } catch { /* it holds until the page closes */ } if (!yes) stop(true); },
  start: () => start(false), stop: () => stop(), cancel: () => stop(true), button, say, debate, hush, normalise, repair, approves, speakable, brief,
  get state() { return state; }, get consent() { return allowed; }, get voice() { const v = canSpeak && voices()[0]; return v ? {name: v.name, online: !v.localService} : null; }, canListen: !!SR, canSpeak
};
}
