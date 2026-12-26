'use strict';
// Entrances to missions, and the exits that bring you back, in a whole Minecraft world. marks.py says what is kept of them.
// Placed where you look, dragged over the ground with the mouse. Loaded after world.js.

const MARK_KINDS = {
  entrance: { tint: [0.4, 1, 0.55], looks: [['lift', 'Lift'], ['gate', 'Gate']] },
  exit: { tint: [1, 0.7, 0.3], looks: [['lift', 'Lift'], ['none', 'Nothing']] },
};
const HOLE = 12;                        // a hole for a lift is no wider than this
const MARK_SIZES = { lift: [3, 3, 3], gate: [5, 6, 3], none: [1, 2, 1] };
let chosenMark = -1, markDrag = null, markGone = null;

const missionOf = level => tile.world.info.missions.find(([number]) => number === level)?.[1] || `Mission ${level}`;
const markName = mark => `${missionOf(mark.level)}: ${mark.kind}`;
const markCell = mark => mark.at.map((v, k) => v - tile.world.info.corner[k]);           // as this view counts
function markBox(mark) {
  const size = MARK_SIZES[mark.look], [x, y, z] = markCell(mark);
  return { low: [x - (size[0] - 1) / 2, y + 1, z - (size[2] - 1) / 2], size };
}

// Called whenever the outlines are drawn. In a smaller part of the world than before, some lie outside: those stay as they are.
function markOutlines() {
  if (!tile.world) return [];
  return tile.marks.flatMap((mark, i) => {
    const [x, , z] = markCell(mark), { low, size } = markBox(mark);
    if (x < 0 || z < 0 || x >= tile.size[0] || z >= tile.size[2]) return [];
    const box = outline(low, size, i === chosenMark ? [1, 1, 1] : MARK_KINDS[mark.kind].tint, 'region', markName(mark));
    if (i !== chosenMark) box.open = () => chooseMark(i);
    return [box];
  });
}

// ---- where one stands ------------------------------------------------------
const solidCell = (x, y, z) => solidBoxes(x, y, z).length > 0;
// Where one stands when the mouse points here. A lift belongs over a hole: pointing into one means its middle, at the height of
// the ground around it. Anywhere else, and for all the others, it is simply on top of that block.
function groundFor(look, { x, y, z, face }) {
  if (look !== 'lift' || !face) return [x, y, z];
  const from = [x + face[0], y + face[1], z + face[2]], seen = new Map(), rim = new Map(), next = [[from[0], from[2]]];
  while (next.length) {                                                         // the open blocks beside it, up to a wall on every side
    const [a, b] = next.pop(), key = `${a},${b}`;
    if (seen.has(key)) continue;
    if (Math.max(Math.abs(a - from[0]), Math.abs(b - from[2])) > HOLE) return [x, y, z];
    if (solidCell(a, from[1], b)) {
      let top = from[1];
      while (top - y < 200 && solidCell(a, top + 1, b)) top++;
      rim.set(key, top);
      continue;
    }
    seen.set(key, [a, b]);
    next.push([a + 1, b], [a - 1, b], [a, b + 1], [a, b - 1]);
  }
  if (!seen.size) return [x, y, z];
  const middle = k => { const all = [...seen.values()].map(cell => cell[k]); return Math.floor((Math.min(...all) + Math.max(...all)) / 2); };
  const counted = new Map();
  for (const top of rim.values()) counted.set(top, (counted.get(top) || 0) + 1);
  const [[height]] = [...counted].sort((a, b) => b[1] - a[1] || a[0] - b[0]);
  return [middle(0), height, middle(1)];
}
function holeUnder(mark) {
  const [x, y, z] = markCell(mark);
  if (!tile.world.has(x, z)) return '';
  let deep = 0;
  while (deep < 200 && y - deep >= 0 && !solidCell(x, y - deep, z)) deep++;
  if (!deep) return 'There is no hole under it yet. 3 × 3 blocks, 10 deep, is a good size.';
  for (let dz = -1; dz <= 1; dz++) for (let dx = -1; dx <= 1; dx++) {
    if (solidCell(x + dx, y, z + dz)) return 'The hole is too narrow. The lift is 3 × 3 blocks.';
  }
  if (![-2, 2].some(d => solidCell(x + d, y, z) || solidCell(x, y, z + d))) return 'The hole is wider than the lift. You could fall in beside it: 3 × 3 blocks is right.';
  return `The hole is ${deep} blocks deep.`;
}

// ---- changing them ---------------------------------------------------------
function keepMarks() {
  const { key } = tile.world, marks = structuredClone(tile.marks);
  saving = saving.then(async () => {
    try {
      const { problem } = await request('/api/world/marks', { key, marks });
      if (problem) throw new Error(say(problem));
    } catch (error) { status(`Could not save the entrances and exits: ${error.message}`, undefined, true); }
  });
}
function showMarks() {
  buildOutlines();
  drawMarks();
  dirty = true;
}
function chooseMark(i) {
  chosenMark = i;
  showMarks();
}
function addMark(kind) {
  const spot = pick(canvas.clientWidth / 2, canvas.clientHeight / 2) || tile.world.ground();
  if (!spot) return toast('Look at some ground first', true);
  const has = k => new Set(tile.marks.filter(mark => mark.kind === k).map(mark => mark.level)), exits = has('exit');
  // an exit most likely belongs to an entrance that has none yet
  const free = [...(kind === 'exit' ? has('entrance') : []), ...tile.world.info.missions.map(([number]) => number)]
    .find(level => kind === 'exit' ? !exits.has(level) : !has('entrance').has(level));
  if (free === undefined && kind === 'exit') return toast('Every mission has its exit already', true);
  const look = MARK_KINDS[kind].looks[0][0];
  const mark = { kind, look, level: free ?? tile.world.info.missions[0][0], at: [] };
  mark.at = tile.world.where(groundFor(look, spot));
  tile.marks.push(mark);
  keepMarks();
  chooseMark(tile.marks.length - 1);
}
function removeMark() {
  [markGone] = tile.marks.splice(chosenMark, 1);
  keepMarks();
  chooseMark(-1);
}

// ---- the panel -------------------------------------------------------------
function drawMarks() {
  const list = tile.marks.map((mark, i) => el('button', markName(mark), {
    className: i === chosenMark ? 'wide on' : 'wide', onclick: () => chooseMark(i === chosenMark ? -1 : i) }));
  if (markGone) {
    const back = markGone;
    list.push(el('button', `Put back ${markName(back)}`, { className: 'wide', onclick: () => {
      if (back.kind === 'exit' && tile.marks.some(mark => mark.kind === 'exit' && mark.level === back.level)) return toast('That mission has another exit now', true);
      markGone = null;
      tile.marks.push(back);
      keepMarks();
      chooseMark(tile.marks.length - 1);
    } }));
  }
  $('markList').replaceChildren(...list);
  const mark = tile.marks[chosenMark];
  if (!mark) return $('markForm').replaceChildren();
  const changed = () => { keepMarks(); showMarks(); };
  const choice = (options, value, set) => {
    const box = el('select', undefined, { onchange: () => { set(box.value); changed(); } });
    box.append(...options.map(([v, text, disabled]) => el('option', text, { value: v, disabled: !!disabled })));
    box.value = value;
    return box;
  };
  const row = (text, ...boxes) => { const label = el('label', text); label.append(...boxes); return label; };
  const taken = level => mark.kind === 'exit' && tile.marks.some(other => other !== mark && other.kind === 'exit' && other.level === level);
  const spot = ['X', 'Height', 'Z'].map((name, k) => {
    const box = el('input', undefined, { type: 'number', step: 1, value: mark.at[k], onchange: () => {
      const { corner } = tile.world.info, at = Math.round(+box.value);
      if (!Number.isFinite(at) || at < corner[k] || at >= corner[k] + tile.size[k]) { box.value = mark.at[k]; return toast('That is outside the world', true); }
      mark.at[k] = at;
      changed();
    } });
    return row(`${name} `, box);
  }), place = el('div', undefined, { className: 'place' });
  place.append(...spot);
  const note = mark.kind === 'exit' ? 'You come out here once the mission is finished.' : 'The mission starts here.';
  $('markForm').replaceChildren(
    row('Mission', choice(tile.world.info.missions.map(([number, name]) => [number, name, taken(number)]), mark.level, v => { mark.level = +v; })),
    row('What stands there', choice(MARK_KINDS[mark.kind].looks, mark.look, v => { mark.look = v; })),
    place,
    el('p', mark.look === 'lift' ? `${note} ${holeUnder(mark)}` : note),
    el('button', 'Go there', { onclick: () => {
      const { low, size } = markBox(mark);
      Object.assign(camera, { target: low.map((v, k) => v + size[k] / 2), distance: Math.min(camera.distance, 45) });
      dirty = true;
    } }), ' ',
    el('button', 'Remove', { title: 'Delete', onclick: removeMark }));
}
$('addEntrance').onclick = () => { addMark('entrance'); $('addEntrance').blur(); };
$('addExit').onclick = () => { addMark('exit'); $('addExit').blur(); };
$('markForm').addEventListener('keydown', e => e.stopPropagation());         // typing in here isn't for flying about

// ---- with the mouse --------------------------------------------------------
function markAt(x, y) {
  const line = ray(x, y);
  let best = -1, nearest = Infinity;
  tile.marks.forEach((mark, i) => {
    const distance = entered(line, markBox(mark));
    if (distance !== null && distance < nearest) [best, nearest] = [i, distance];
  });
  const hit = best < 0 ? null : pick(x, y, nearest);                          // not through a mountain
  return hit ? -1 : best;
}
// A click on the view (from pickAt). True when it was on one of them.
function markClicked(x, y) {
  if (!tile.world || building) return false;
  const i = markAt(x, y);
  if (i !== chosenMark) chooseMark(i);
  return i >= 0;
}
const pointAt = e => { const r = canvas.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };
canvas.addEventListener('pointerdown', e => {
  if (e.button !== 0 || e.shiftKey || !tile?.world || building || flying || loading || chosenMark < 0 || markAt(...pointAt(e)) !== chosenMark) return;
  markDrag = { from: pointAt(e), changed: false };
  e.stopImmediatePropagation();
  e.preventDefault();
  canvas.setPointerCapture(e.pointerId);
}, true);
canvas.addEventListener('mousedown', e => { if (markDrag) { e.stopImmediatePropagation(); e.preventDefault(); } }, true);
canvas.addEventListener('pointermove', e => {
  if (!markDrag) return;
  e.stopImmediatePropagation();
  const [x, y] = pointAt(e), mark = tile.marks[chosenMark];
  if (!markDrag.changed && Math.hypot(x - markDrag.from[0], y - markDrag.from[1]) < 5) return;
  const spot = pick(x, y);
  if (!spot) return;
  const at = tile.world.where(groundFor(mark.look, spot));
  if (at.join() === mark.at.join()) return;
  mark.at = at;
  markDrag.changed = true;
  showMarks();
}, true);
for (const ending of ['pointerup', 'pointercancel']) canvas.addEventListener(ending, e => {
  if (!markDrag) return;
  e.stopImmediatePropagation();
  if (markDrag.changed) keepMarks();
  markDrag = null;
}, true);
addEventListener('keydown', e => {
  if (!tile?.world || chosenMark < 0 || building || flying || markDrag || e.repeat || !['Delete', 'Backspace', 'Escape'].includes(e.key)
      || e.target.matches('input, select, textarea') || document.querySelector('dialog[open]')) return;
  e.preventDefault();
  if (e.key === 'Escape') chooseMark(-1); else removeMark();
});
