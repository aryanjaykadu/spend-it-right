// From the repo root: node scripts/pitch.mjs <deck.json> [output.pptx] [template.pdf]
// Requires @oai/artifact-tool and the PowerPoint helpers in SKILLS/container_tools.
// The content and 1600 x 900 layout are shared with the PDF renderer.
import fs from 'node:fs/promises';
import path from 'node:path';
import {createHash} from 'node:crypto';
import {createRequire} from 'node:module';
import {pathToFileURL} from 'node:url';

const {SKILLS, RUNTIME_PYTHON} = process.env;
if (process.env.NODE_PATH && !process.env.RUNTIME_NODE_MODULES) {
  process.env.RUNTIME_NODE_MODULES = process.env.NODE_PATH.split(path.delimiter)[0];
}
const [json, output = 'reports/Spend-It-Right.pptx', reference = '../Groww Arrive Final Submission.pdf'] = process.argv.slice(2);
if (!json || !SKILLS) throw Error('Specify a layout JSON file and set SKILLS to the presentations helper directory.');
const require = createRequire(import.meta.url);
const {Presentation, PresentationFile, FileBlob} = await import(pathToFileURL(require.resolve('@oai/artifact-tool')));
const helper = file => path.join(SKILLS, 'container_tools', file);
const {finalizePresentation, makeSpeakerNotesParagraphs} = await import(pathToFileURL(helper('artifact_tool_utils.mjs')));
const {defineLayoutSlot, fillLayoutSlot, addSlideNumber} = await import(pathToFileURL(helper('native_layout_slots.mjs')));
const slides = JSON.parse((await fs.readFile(json, 'utf8')).replace(/^\uFEFF/, ''));
const workspaceDir = path.dirname(path.resolve(json));
const temp = await fs.mkdtemp(path.join(workspaceDir, 'powerpoint-'));
const candidatePath = path.join(temp, 'draft.pptx');
const finalPath = path.join(temp, 'validated', 'Spend-It-Right.pptx');
await fs.mkdir(path.dirname(finalPath));
const fontPolicy = {basis: 'reference', families: ['Arial'], referencePath: path.resolve(reference),
  referenceSha256: createHash('sha256').update(await fs.readFile(reference)).digest('hex')};
const model = Presentation.create({slideSize: {width: 1600, height: 900}});
const bounds = ({x, y, w, h}) => ({left: x, top: y, width: w, height: h});
const none = {style: 'solid', fill: 'none', width: 0};
const style = item => ({
  typeface: 'Arial', fontSize: Math.round(1.5 * item.size) / 2 + 'pt',
  bold: !!item.bold || item.font === 'Arial Black', color: item.color,
  alignment: item.align || 'left', verticalAlignment: 'middle',
  insets: 0, wrap: 'square', autoFit: 'none',
});
const lines = text => [text].flat().filter(Boolean).flatMap(line => line.split(/\r?\n/)).filter(s => s.trim());

function table(slide, item) {
  const {values, widths} = item, rows = values.length, columns = widths.length;
  const t = slide.tables.add({...bounds(item), rows, columns, values, columnWidths: widths});
  t.styleOptions = {headerRow: false, firstColumn: false, bandedRows: false};
  t.borders.assign({style: 'solid', fill: '#FFFFFF', width: 1});
  for (let r = 0; r < rows; r++) {
    t.rows[r].height = item.h / rows;
    for (let c = 0; c < columns; c++) {
      const cell = t.getCell(r, c);
      cell.fill = r === 0 ? '#436397' : r % 2 ? '#FFFFFF' : '#E7EEF8';
      cell.margins = {left: 14, right: 14, top: 0, bottom: 0};
      cell.anchor = 'center';
      cell.text.style = style({size: item.size, bold: !r || !c, color: r ? '#2B3757' : '#FFFFFF'});
    }
  }
}

async function image(owner, item) {
  const bytes = await fs.readFile(item.path);
  const contentType = /\.jpe?g$/i.test(item.path) ? 'image/jpeg' : 'image/png';
  owner.images.add({blob: bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength),
    contentType, alt: item.alt, name: item.alt, fit: 'contain', position: bounds(item)});
}

const layouts = new Map();
function layoutFor(spec, cover) {
  const title = spec.items.find(i => i.role === 'title');
  const page = spec.items.find(i => i.role === 'page');
  const key = JSON.stringify([cover, ...[title, page].map(i => i && [bounds(i), style(i)])]);
  if (!layouts.has(key)) {
    const label = cover ? 'Team' : 'Campaign ' + layouts.size;
    const master = model.masters.add(label + ' master');
    const layout = model.layouts.add(label);
    layout.setParentLayoutId(master.id);
    const slot = title && defineLayoutSlot(layout, {name: 'Title', type: 'title',
      index: 0, position: bounds(title), style: style(title)});
    if (page) addSlideNumber(master, {position: bounds(page), style: style(page)});
    layouts.set(key, {layout, slot});
  }
  return layouts.get(key);
}

const owners = [];
for (const [index, spec] of slides.entries()) {
  const {layout, slot} = layoutFor(spec, index === 0);
  const slide = model.slides.add({layoutId: layout.id});
  slide.background.fill = '#FFFFFF';
  if (spec.items.some(i => i.kind === 'table')) owners.push(index + 1);
  // Intentional layering matches the reference. The cover photograph sits behind
  // the team panel. Captions overlap pill backgrounds and the dotted frame edges.
  for (const [n, item] of spec.items.entries()) {
    const position = bounds(item);
    if (item.kind === 'table') table(slide, item);
    else if (item.kind === 'image') await image(slide, item);
    else if (item.kind === 'shape') {
      const {geometry, fill, line, dashed, stroke} = item;
      const rounded = geometry === 'roundRect' ? {borderRadius: item.radius ?? (item.h < 72 ? item.h / 2 : 18)} : {};
      slide.shapes.add({name: geometry + ' ' + n, geometry, position, fill, ...rounded,
        line: !line || line === 'none' ? none : {style: dashed ? 'dotted' : 'solid', width: stroke || 1, fill: line}});
    } else if (item.kind === 'text') {
      if (item.role === 'page') continue;
      if (item.role === 'title') {
        fillLayoutSlot(slide, slot, item.text.replace(/\.\s*$/, ''));
      } else {
        const shape = slide.shapes.add({name: 'Text ' + n, geometry: 'textbox', position, fill: 'none', line: none});
        shape.text = item.text;
        shape.text.style = style(item);
      }
    } else throw Error('Unknown item kind ' + item.kind);
  }
  slide.speakerNotes.text = makeSpeakerNotesParagraphs({cues: lines(spec.notes), sources: lines(spec.source)});
}

console.log('Staging', temp);
await (await PresentationFile.exportPptx(model)).save(candidatePath);
// Some managed Windows volumes cannot publish with a hard link. Use an
// exclusive copy only there, retaining the finalizer's post-copy hash check.
const link = fs.link;
fs.link = async (source, target) => {
  try { await link(source, target); }
  catch (error) {
    if (error.code !== 'EPERM' || !target.startsWith(temp + path.sep)) throw error;
    await fs.copyFile(source, target, fs.constants.COPYFILE_EXCL);
  }
};
try {
await finalizePresentation({
  workspaceDir, candidatePath, finalPath, pythonExecutable: RUNTIME_PYTHON || 'python',
  integrityValidatorPath: helper('inspect_presentation_package_integrity.py'),
  layoutValidatorPath: helper('inspect_presentation_layout_geometry.py'),
  layoutArgs: ['--expected-slide-size-emu', '15240000,8572500', '--validate-bullet-geometry',
    ...owners.flatMap(i => ['--require-native-table-slide', String(i)])],
  fontPolicy, explicitTotalSlideCount: slides.length, requiredNativeTableOwnerSlides: owners,
  verifyArtifactToolImport: true, receiptPath: path.join(temp, 'receipt.json'),
});
} finally { fs.link = link; }
const verified = await PresentationFile.importPptx(await FileBlob.load(finalPath));
for (const [index, slide] of verified.slides.items.entries()) {
  const png = await verified.export({slide, format: 'png', scale: 1});
  await fs.writeFile(path.join(temp, 'slide-' + (index + 1) + '.png'), new Uint8Array(await png.arrayBuffer()));
}
await fs.mkdir(path.dirname(path.resolve(output)), {recursive: true});
await fs.copyFile(finalPath, output);
console.log('Exported', slides.length, 'slides to', output);
