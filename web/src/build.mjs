// npm install && npm run build -> ../material.js and ../fonts. Only needed when changing components or icons.
import {build} from 'esbuild';
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
const here = process.env.UI_SRC || path.dirname(fileURLToPath(import.meta.url)), mods = process.env.UI_MODULES || path.join(here, 'node_modules');
const names = `add edit_note payments groups balance history trophy forum send close verified warning help lock trending_up trending_down trending_flat block check_circle cancel play_arrow pause replay download dark_mode light_mode
 contrast palette undo keyboard_arrow_down campaign wand_stars science theater_comedy gavel lightbulb schedule savings shield open_in_new arrow_forward person_remove event_busy check info sunny sports_esports
 lunch_dining query_stats star visibility_off rocket_launch tag swap_horiz error print bolt calendar_month tune restart_alt arrow_upward arrow_downward fact_check menu_book task_alt`.split(/\s+/);
// The Expressive components import their styles as CSS modules; turn each into a constructed style sheet.
const css = {name: 'css', setup(b) {b.onLoad({filter: /\.css$/}, a => ({loader: 'js', contents: `const s = new CSSStyleSheet(); s.replaceSync(${JSON.stringify(fs.readFileSync(a.path, 'utf8').replace(/\/\*# source.*?\*\//s, ''))}); export default s;`}));}};
const out = {};
for (const n of names) for (const f of ['', '-fill']) {
  const p = path.join(mods, '@material-symbols/svg-400/rounded', n + f + '.svg');
  if (fs.existsSync(p)) out[n + f] = fs.readFileSync(p, 'utf8').match(/<path.*\/>/s)[0]; else console.warn('no icon', n + f);
}
fs.writeFileSync(path.join(here, 'icons.js'), 'export const ICONS = ' + JSON.stringify(out) + ';\n');
await build({entryPoints: [path.join(here, 'material.js')], bundle: true, minify: true, format: 'iife', outfile: path.join(here, '../material.js'), nodePaths: [mods], plugins: [css], legalComments: 'none',
  banner: {js: '/* Material Web, Material Color Utilities, Material Symbols (Google, Apache-2.0), Lit (BSD-3-Clause) */'}});
for (const s of ['latin', 'latin-ext']) fs.copyFileSync(path.join(mods, `@fontsource-variable/roboto-flex/files/roboto-flex-${s}-full-normal.woff2`), path.join(here, `../fonts/roboto-flex-${s}.woff2`));
