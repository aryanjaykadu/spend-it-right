// Material 3: Google's official web components, Expressive styles and colour engine, bundled so the app works offline.
import {styles as m3} from '@material/web/labs/gb/styles/m3.cssresult.js';
import '@material/web/labs/gb/components/button/md-gb-button.js';
import '@material/web/labs/gb/components/iconbutton/md-gb-icon-button.js';
import '@material/web/labs/gb/components/fab/md-gb-fab.js';
import '@material/web/labs/gb/components/switch/md-gb-switch.js';
import '@material/web/textfield/outlined-text-field.js';
import '@material/web/select/outlined-select.js';
import '@material/web/select/select-option.js';
import '@material/web/slider/slider.js';
import '@material/web/dialog/dialog.js';
import '@material/web/chips/chip-set.js';
import '@material/web/chips/filter-chip.js';
import '@material/web/chips/assist-chip.js';
import '@material/web/chips/input-chip.js';
import '@material/web/chips/suggestion-chip.js';
import '@material/web/progress/circular-progress.js';
import '@material/web/menu/menu.js';
import '@material/web/menu/menu-item.js';
import '@material/web/divider/divider.js';
import '@material/web/ripple/ripple.js';
import '@material/web/focus/md-focus-ring.js';
import {argbFromHex, hexFromArgb, Hct, SchemeNeutral, SchemeTonalSpot, SchemeVibrant} from '@material/material-color-utilities';
import {ICONS} from './icons.js';

document.adoptedStyleSheets = [m3.styleSheet, ...document.adoptedStyleSheets];

const ROLES = `primary onPrimary primaryContainer onPrimaryContainer inversePrimary secondary onSecondary secondaryContainer onSecondaryContainer tertiary onTertiary tertiaryContainer onTertiaryContainer
 error onError errorContainer onErrorContainer surface surfaceDim surfaceBright surfaceContainerLowest surfaceContainerLow surfaceContainer surfaceContainerHigh surfaceContainerHighest onSurface onSurfaceVariant
 outline outlineVariant inverseSurface inverseOnSurface shadow scrim`.split(/\s+/);

/** Dynamic colour: every role is generated from one seed colour, at the chosen contrast. Clean keeps the background neutral, vivid tints it, soft calms the accents too. */
export function theme(seed, dark = false, contrast = 0, style = 'clean') {
  const h = Hct.fromInt(argbFromHex(seed)), tonal = new SchemeTonalSpot(h, dark, contrast), v = style === 'soft' ? tonal : new SchemeVibrant(h, dark, contrast), s = tonal, g = style === 'clean' ? new SchemeNeutral(h, dark, contrast) : tonal;
  const base = contrast > 0 && contrast < 1 && (style === 'soft' ? new SchemeTonalSpot(h, dark, 0) : new SchemeVibrant(h, dark, 0));      // at medium contrast the library makes the main coloured card fainter, so that pair stays as it is
  const root = document.documentElement.style;
  for (const r of ROLES) root.setProperty('--md-sys-color-' + r.replace(/[A-Z]/g, c => '-' + c.toLowerCase()), hexFromArgb((base && /rimaryContainer/.test(r) ? base : /rimary/.test(r) ? v : /urface|utline/.test(r) ? g : s)[r]));
  root.colorScheme = dark ? 'dark' : 'light';
}
export const icon = (name, fill = false) => `<svg class="i" viewBox="0 -960 960 960" aria-hidden="true">${ICONS[name + (fill ? '-fill' : '')] || ICONS[name] || ''}</svg>`;

// "Movement: off" and the system's reduced-motion setting must also reach inside Google's components, which page styles cannot.
const calm = new CSSStyleSheet(), quiet = matchMedia('(prefers-reduced-motion:reduce)'), attach = Element.prototype.attachShadow, animate = Element.prototype.animate;
const still = () => quiet.matches || document.documentElement.dataset.motion === 'off', settle = () => calm.replaceSync(still() ? '*,*::before,*::after{animation:none!important;transition:none!important}' : '');
Element.prototype.attachShadow = function (o) { const r = attach.call(this, o); queueMicrotask(() => { if (!r.adoptedStyleSheets.includes(calm)) r.adoptedStyleSheets = [...r.adoptedStyleSheets, calm]; }); return r; };
Element.prototype.animate = function (k, o) { return animate.call(this, k, still() ? {...(typeof o === 'object' ? o : {}), duration: 0, delay: 0} : o); };
new MutationObserver(settle).observe(document.documentElement, {attributeFilter: ['data-motion']}); quiet.addEventListener('change', settle); settle();
const old = n => { for (const e of n.querySelectorAll('*')) if (e.shadowRoot) { if (!e.shadowRoot.adoptedStyleSheets.includes(calm)) e.shadowRoot.adoptedStyleSheets = [...e.shadowRoot.adoptedStyleSheets, calm]; old(e.shadowRoot); } };
setTimeout(() => old(document));          // components that were on the page before this script
window.M3 = {theme, icon};
