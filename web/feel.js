'use strict'; {
// Sound and touch, all made here: no audio files. One warm voice, one key (D major, five notes), so any two sounds that overlap still agree.
// Feel.play(name, size?)  Feel.set({sound, haptics})  Feel.ready(): true once a gesture has let the browser start audio
// Each sound is [loudness, touch pattern in ms, notes]. A note is [semitones above D4, start ms, length ms, level, glide]; the glide is how many semitones it falls in from.
const FX = {
  tap: [.12, 8, [[7, 0, 85, 1, 5]]],
  toggle: [.1, 12, [[7, 0, 75, .8, 3], [12, 50, 110, 1]]],
  open: [.1, 10, [[0, 0, 130, .8], [7, 45, 190, 1]]],
  close: [.09, 8, [[7, 0, 110, 1], [0, 45, 170, .8]]],
  send: [.12, [8, 30, 14], [[7, 0, 90, .7], [14, 55, 170, 1, -2]]],
  reply: [.12, 12, [[16, 0, 200, .7], [12, 85, 330, 1]]],
  plan: [.183, [12, 60, 12, 60, 28], [[0, 0, 700, .5], [7, 70, 560, .6], [12, 140, 540, .7], [16, 210, 490, .75], [19, 290, 410, .6]]],
  change: [.14, [10, 40, 12], [[9, 0, 130, .7], [7, 65, 140, .7], [12, 130, 270, 1]]],
  caught: [.16, [26, 50, 34], [[9, 0, 120, .9], [9, 105, 120, .9], [4, 210, 330, 1]]],
  seal: [.12, [18, 110, 45], [['noise', 0, 45, .5], [-5, 0, 130, 1, 10], ['noise', 135, 35, .3], [-12, 135, 220, .7, 7], [0, 140, 460, .6], [7, 140, 440, .5], [12, 145, 400, .35]]],
  tick: [.1, 0, null],
  win: [.189, [14, 60, 14, 60, 40], [[7, 0, 260, .7], [12, 95, 300, .7], [16, 190, 560, .7], [19, 285, 560, .7], [24, 380, 520, .5], [0, 285, 600, .45]]],
  lose: [.13, 26, [[7, 0, 300, .8], [4, 150, 340, .8], [0, 310, 520, 1]]],
  error: [.13, [22, 45, 22], [[2, 0, 130, 1], [-3, 120, 270, 1]]]
};
const MOST = 8, REST = 5000, AC = window.AudioContext || window.webkitAudioContext, calm = window.matchMedia?.('(prefers-reduced-motion:reduce)');
const on = {sound: true, haptics: true}, last = {}, rigs = new WeakMap();
let ctx = null, touched = false, started = false, asleep = false, restT = 0, turn = 0, nub = null;
const unit = x => x == null || !Number.isFinite(+x) ? .5 : Math.min(1, Math.max(0, +x));

// A bigger post lands lower and firmer; the small alternation keeps a run of them from sounding like a machine
const tick = z => [.045 + .055 * z, Math.round(5 + 11 * z), [[[21, 19, 16, 14, 12, 9, 7][Math.round(5 * z) + turn++ % 2], 0, 90 + 70 * z, 1, 2]]];

// The browser's compressor adds its own make-up gain, which the trim takes back out
const rig = c => {
  if (rigs.has(c)) return rigs.get(c);
  const l = c.createDynamicsCompressor(), trim = c.createGain(), b = c.createBuffer(1, Math.ceil(c.sampleRate * .06), c.sampleRate), d = b.getChannelData(0);
  l.threshold.value = -10; l.knee.value = 6; l.ratio.value = 12; l.attack.value = .002; l.release.value = .12; trim.gain.value = .55;
  for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
  l.connect(trim).connect(c.destination); const r = {into: l, noise: b, live: []}; rigs.set(c, r); return r;
};
// Every note rises from zero and is brought back to exactly zero, so nothing clicks
const swell = (c, t, len, level, rise) => { const g = c.createGain(), p = g.gain; p.setValueAtTime(0, t); p.linearRampToValueAtTime(level, t + rise); p.exponentialRampToValueAtTime(level * .004, t + len - .008); p.linearRampToValueAtTime(0, t + len); return g; };
const note = (c, r, out, t, [semi, , ms, level, glide = 0]) => {
  const len = ms / 1000, run = (src, g, last = src) => { last.connect(g).connect(out); src.start(t); src.stop(t + len + .01); };
  if (semi === 'noise') { const s = c.createBufferSource(), f = c.createBiquadFilter(); s.buffer = r.noise; f.type = 'lowpass'; f.frequency.value = 900; s.connect(f); return run(s, swell(c, t, len, level, .005), f); }
  const hz = 293.66 * 2 ** (semi / 12), rise = Math.min(.012, len / 6);
  for (const [k, part, short] of [[1, 1, 1], [2, .16, .6], [3, .05, .35]]) {
    const o = c.createOscillator(); o.frequency.setValueAtTime(hz * k * 2 ** (glide / 12), t); if (glide) o.frequency.exponentialRampToValueAtTime(hz * k, t + .035);
    run(o, swell(c, t, len * short, level * part, rise));
  }
};
// Builds one sound in any context at a given time; the tests pass an OfflineAudioContext
const render = (c, name, size, at = c.currentTime + .005) => {
  const [loud, , notes] = name === 'tick' ? tick(unit(size)) : FX[name], r = rig(c), out = c.createGain();
  r.live = r.live.filter(v => v.end > at);
  while (r.live.length >= MOST) { const v = r.live.shift(); v.out.gain.setTargetAtTime(0, at, .012); }
  out.gain.value = loud; out.connect(r.into); for (const n of notes) note(c, r, out, at + n[1] / 1000, n);
  const end = at + Math.max(...notes.map(n => n[1] + n[2])) / 1000; r.live.push({out, end}); return end;
};

const wake = () => { if (!AC || !touched || !on.sound) return null; ctx ||= new AC({latencyHint: 'interactive'}); return ctx; };
const rest = ms => { clearTimeout(restT); restT = setTimeout(() => { if (!ctx) return; asleep = true; ctx.suspend().catch(() => {}); }, ms); };
const sound = (name, size) => {
  const c = wake(); if (!c) return;
  const go = () => rest((render(c, name, size) - c.currentTime) * 1000 + REST);
  if (c.state === 'running' && !asleep) return go();
  // Waking takes about 0.2 s, sometimes much longer. A late tap is worse than none; an answer or a plan may still be announced a little late.
  const t = performance.now(), late = /tap|toggle|tick|open|close/.test(name) ? 300 : 1200; clearTimeout(restT); asleep = false;
  c.resume().then(() => { try { if (performance.now() - t < late && on.sound && !document.hidden) go(); else rest(REST); } catch { /* silence is fine */ } }, () => {});
};

// iOS Safari has no vibrate. Toggling a native switch gives a light tick on some versions; this is a side effect, not an API, and Apple may not allow it.
// It is display:none, so assistive technology and the Tab key never meet it, and its events stop at the label so the app never hears them.
const nudge = () => {
  if (!('switch' in HTMLInputElement.prototype) || navigator.userActivation?.isActive === false) return;
  if (!nub) { nub = document.createElement('label'); nub.style.display = 'none'; nub.setAttribute('aria-hidden', 'true'); const i = document.createElement('input'); i.type = 'checkbox'; i.tabIndex = -1; i.setAttribute('switch', ''); nub.append(i); for (const e of ['click', 'input', 'change']) nub.addEventListener(e, x => x.stopPropagation()); document.head.append(nub); }
  nub.click();
};
const touch = (name, size) => {
  if (!touched || calm?.matches) return;
  if (navigator.vibrate) navigator.vibrate(name === 'tick' ? Math.round(5 + 11 * unit(size)) : FX[name][1]); else nudge();
};

// Browsers only allow audio after a gesture, and disagree on which event counts, so each one tries until the audio has started.
// After that a press wakes a sleeping context early, so it is ready by the time the click lands; typing does not keep it awake.
const press = e => {
  touched = true;
  try { const c = wake(); if (!c || started && (e.type !== 'pointerdown' || c.state === 'running' && !asleep)) return; asleep = false; c.resume().then(() => { started = true; rest(REST); }, () => {}); } catch { /* try again at the next gesture */ }
};
for (const e of ['pointerdown', 'pointerup', 'keydown', 'click']) addEventListener(e, press, {capture: true, passive: true});

window.Feel = {
  play(name, size) {
    try {
      if (!Object.hasOwn(FX, name) || document.hidden) return;
      const t = performance.now(); if (t - (last[name] ?? -1e9) < 40) return; last[name] = t;
      if (on.haptics) try { touch(name, size); } catch { /* the sound still plays */ }
      if (on.sound) sound(name, size);
    } catch { /* feedback must never break the app */ }
  },
  set(o) { try { for (const k of ['sound', 'haptics']) if (o?.[k] === 'on' || o?.[k] === 'off') on[k] = o[k] === 'on'; if (!on.sound && ctx) rest(0); if (!on.haptics && touched) navigator.vibrate?.(0); } catch { /* as above */ } },
  ready: () => started && on.sound,
  names: Object.keys(FX), render
};
}
