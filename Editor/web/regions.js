// ---- regions made for a map of your own -----------------------------------
// [kind, what it's called, what it does, its outline's colour]
const REGION_KINDS = [
  ['', 'Choose a type…', 'Does nothing until it has a type.', [1, 1, 1]],
  ['mobs', 'Mobs standing here', 'These are here from the start.', [1, 0.3, 0.3]],
  ['fight', 'Fight (objective)', 'An objective: beat these mobs. Fights come in the order you made them.', [1, 0.5, 0.1]],
  ['finish', 'End point', 'Reach it to complete the objective. Comes after any fights.', [0.3, 1, 0.4]],
  ['start', 'Player start', 'Where you appear. A map needs one to be built.', [0.35, 0.7, 1]],
  ['door', 'Exit door', 'The way out of the map, in the opening of its wall. A map needs one to be built: the game sends players back to camp from a map with no door.', [0, 0.9, 1]],
  ['checkpoint', 'Checkpoint', 'Where you come back after falling or dying.', [0.7, 0.5, 1]],
  ['death', 'Death zone', 'Walking in here counts as falling out of the map.', [0.8, 0.1, 0.1]],
];
let undoStack = [], redoStack = [], lastSnap = null, regionClipboard = null;
let myRegions = [], regionsFor = null, chosenRegion = -1, mobNames = [], regionSaves = Promise.resolve(), regionEdit = 0;

const ownMap = () => !!tile?.group.startsWith('my_');
const regionKind = kind => REGION_KINDS.find(entry => entry[0] === kind);
const regionLabel = (region, i) => `${i + 1}. ${region.kind ? regionKind(region.kind)[1] : 'new region'}`;

// Called whenever the outlines are drawn: the first time for a map, its regions are read.
function madeOutlines() {
  if (regionsFor !== tile) {
    regionsFor = tile;
    myRegions = [];
    chosenRegion = -1;
    undoStack = []; redoStack = []; lastSnap = null;
    $('regionTool').hidden = !ownMap();
    drawRegions();
    if (ownMap()) loadRegions();
  }
  const made = myRegions.map((region, i) => {
    const box = outline(region.pos, region.size, i === chosenRegion ? [1, 1, 1] : regionKind(region.kind)[3],
                        'region', regionLabel(region, i));
    if (i !== chosenRegion) box.open = () => chooseRegion(i);     // the chosen one's name can't be clicked by mistake
    return box;
  });
  if (myRegions[chosenRegion] && !building) {                  // little boxes to drag the chosen one bigger or smaller
    for (const [, centre] of handleSpots(myRegions[chosenRegion])) {
      made.push(solidBox(centre, handleSide(centre), [1, 0.95, 0.25], 'handle'));
    }
  }
  return made;
}

// ---- moving and resizing a region with the mouse ---------------------------
// Four corners of the bottom, and the middle of the top and of the bottom, can be dragged.
// The boxes keep the same size on screen: a quarter of a block at a distance of 31 blocks, more the farther away and
// less the closer. What can be grabbed is exactly what is drawn.
const handleSide = centre => {
  const eye = basis().eye;
  return Math.min(8, Math.max(0.05, Math.hypot(...centre.map((v, k) => v - eye[k])) * 0.008));
};
const cubeAt = (centre, side) => {
  const [x0, y0, z0] = centre.map(v => v - side / 2), [x1, y1, z1] = centre.map(v => v + side / 2);
  const c = [[x0,y0,z0],[x1,y0,z0],[x1,y0,z1],[x0,y0,z1],[x0,y1,z0],[x1,y1,z0],[x1,y1,z1],[x0,y1,z1]];
  const faces = [0,2,1,0,3,2, 4,5,6,4,6,7, 0,1,5,0,5,4, 1,2,6,1,6,5, 2,3,7,2,7,6, 3,0,4,3,4,7];
  return new Float32Array(faces.flatMap(i => c[i]));
};
// A filled box (for the resize handles), drawn like an outline but as triangles.
function solidBox(centre, side, tint, kind) {
  const vertices = cubeAt(centre, side);
  const vao = gl.createVertexArray(); gl.bindVertexArray(vao);
  const buffer = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
  gl.bufferData(gl.ARRAY_BUFFER, vertices, gl.DYNAMIC_DRAW);
  gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 0, 0);
  gl.bindVertexArray(null);
  return { vao, buffer, count: vertices.length / 3, mode: gl.TRIANGLES, tint, kind, label: null, anchor: centre, centre, side };
}
// Called as each picture is drawn: resize the little boxes when the view has moved enough to matter.
function updateHandles() {
  for (const b of boxes) {
    if (b.kind !== 'handle') continue;
    const side = handleSide(b.centre);
    if (Math.abs(side / b.side - 1) < 0.02) continue;
    b.side = side;
    gl.bindBuffer(gl.ARRAY_BUFFER, b.buffer);
    gl.bufferSubData(gl.ARRAY_BUFFER, 0, cubeAt(b.centre, side));
  }
}
function handleSpots(region) {
  const [x, y, z] = region.pos, [w, h, d] = region.size;
  return [['x0z0', [x, y, z]], ['x1z0', [x + w, y, z]], ['x0z1', [x, y, z + d]], ['x1z1', [x + w, y, z + d]],
          ['top', [x + w / 2, y + h, z + d / 2]], ['bottom', [x + w / 2, y, z + d / 2]]];
}
const handleBox = centre => { const side = handleSide(centre); return { low: centre.map(v => v - side / 2), size: [side, side, side] }; };

function handleAt(x, y) {
  const region = myRegions[chosenRegion];
  if (!region) return null;
  const line = ray(x, y);
  let best = null;
  for (const [name, centre] of handleSpots(region)) {
    const distance = entered(line, handleBox(centre));
    if (distance !== null && (!best || distance < best.distance)) best = { name, distance };
  }
  return best && best.name;
}

// The regions under the mouse, the smallest first and then the nearest.
function regionsAt(x, y) {
  const line = ray(x, y), hit = [];
  myRegions.forEach((region, i) => {
    const distance = entered(line, { low: region.pos, size: region.size });
    if (distance !== null) hit.push({ i, distance, volume: region.size[0] * region.size[1] * region.size[2] });
  });
  return hit.sort((a, b) => a.volume - b.volume || a.distance - b.distance).map(h => h.i);
}

// Where the line of sight meets a flat plane: horizontal (height fixed) or upright and facing the eye.
function planePoint(line, flat, at) {
  const { eye, dir } = line;
  if (flat) {
    if (Math.abs(dir[1]) < 0.02) return null;
    const t = (at[1] - eye[1]) / dir[1];
    return t > 0 ? eye.map((v, k) => v + dir[k] * t) : null;
  }
  const flatLength = Math.hypot(dir[0], dir[2]);
  if (flatLength < 0.02) return null;
  const n = [dir[0] / flatLength, 0, dir[2] / flatLength];
  const along = dir[0] * n[0] + dir[2] * n[2];
  const t = ((at[0] - eye[0]) * n[0] + (at[2] - eye[2]) * n[2]) / along;
  return t > 0 ? eye.map((v, k) => v + dir[k] * t) : null;
}

let regionDrag = null;
function dragRegion(e) {
  const r = canvas.getBoundingClientRect(), line = ray(e.clientX - r.left, e.clientY - r.top);
  const d = regionDrag, region = myRegions[chosenRegion];
  if (!region) return;
  const now = planePoint(line, d.flat, d.from);
  if (!now) return;
  const step = [0, 1, 2].map(k => Math.round(now[k] - d.start[k]));
  const limit = k => tile.size[k];
  const [x, y, z] = d.pos, [w, h, depth] = d.size;
  if (d.name === 'move') {
    for (const k of d.flat && !e.shiftKey ? [0, 2] : [1]) region.pos[k] = Math.min(limit(k) - d.size[k], Math.max(0, d.pos[k] + step[k]));
  } else if (d.name === 'top') {
    region.size[1] = Math.min(limit(1) - y, Math.max(1, h + step[1]));
  } else if (d.name === 'bottom') {
    region.pos[1] = Math.min(y + h - 1, Math.max(0, y + step[1]));
    region.size[1] = y + h - region.pos[1];
  } else {                                                     // a corner: the opposite one stays where it is
    for (const [k, low] of [[0, d.name[1] === '0'], [2, d.name[3] === '0']]) {
      const from = d.pos[k], size = d.size[k];
      if (low) { region.pos[k] = Math.min(from + size - 1, Math.max(0, from + step[k])); region.size[k] = from + size - region.pos[k]; }
      else { region.size[k] = Math.min(limit(k) - from, Math.max(1, size + step[k])); }
    }
  }
  regionDrag.changed = true;
  drawRegions();
  showRegionBoxes();
}

canvas.addEventListener('pointerdown', e => {
  if (e.button !== 0 || !ownMap() || building || flying || carrying || mode !== 'blender' && mode !== 'game') return;
  const r = canvas.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top, region = myRegions[chosenRegion];
  let name = region && handleAt(x, y);
  if (!name && region && regionsAt(x, y)[0] === chosenRegion) {
    const template = editing ? pickThing(x, y) : null;           // the map's own, smaller region is under the mouse
    if (!template || tile.movable[template].size[0] * tile.movable[template].size[2] >= region.size[0] * region.size[2]) name = 'move';
  }
  if (!name) return;                                            // not on the chosen one: the view turns as always
  const line = ray(x, y);
  const flat = name === 'move' ? !e.shiftKey : name.startsWith('x');
  const at = name === 'move' ? [region.pos[0], region.pos[1] + (flat ? 0 : region.size[1] / 2), region.pos[2]]
    : name === 'top' ? handleSpots(region)[4][1] : name === 'bottom' ? handleSpots(region)[5][1] : region.pos.slice();
  const start = planePoint(line, flat, at);
  if (!start) return;
  regionDrag = { name, flat, from: at, start, pos: region.pos.slice(), size: region.size.slice(), changed: false };
  e.stopImmediatePropagation();
  e.preventDefault();
  canvas.setPointerCapture(e.pointerId);
}, true);
canvas.addEventListener('mousedown', e => { if (regionDrag) { e.stopImmediatePropagation(); e.preventDefault(); } }, true);
canvas.addEventListener('pointermove', e => { if (regionDrag) { e.stopImmediatePropagation(); dragRegion(e); } }, true);
canvas.addEventListener('pointerup', e => {
  if (regionDrag) {
    e.stopImmediatePropagation();
    const changed = regionDrag.changed;
    regionDrag = null;
    if (changed) keepRegions();
    else pickAt(e);                                            // nothing moved: it was only a click
  }
}, true);

// A click on the view (called from pickAt). Your own regions and the map's own ones (player start, exits) share the
// view, so only one of them is chosen: the smaller one under the mouse. True when one of your regions took the click.
function chooseAt(x, y) {
  if (!ownMap() || building) return false;
  const hit = regionsAt(x, y), template = editing ? pickThing(x, y) : null;
  const small = template && tile.movable[template].size[0] * tile.movable[template].size[2];
  if (!hit.length || (template && small < myRegions[hit[0]].size[0] * myRegions[hit[0]].size[2])) {
    if (template && chosenRegion >= 0) chooseRegion(-1);        // the map's own region is picked instead
    return false;
  }
  const here = hit.indexOf(chosenRegion), next = hit[here + 1];
  const same = here >= 0 && next !== undefined && myRegions[next].pos.join() === myRegions[chosenRegion].pos.join()
    && myRegions[next].size.join() === myRegions[chosenRegion].size.join();      // stacked: a click steps to the next
  chooseRegion(same ? next : hit[0]);
  if (picked) select(null);
  return true;
}

// Ctrl+C, X, V copy, cut and paste the chosen region; Ctrl+Z and Ctrl+Y undo and redo changes to regions.
function stepRegions(back) {
  const from = back ? undoStack : redoStack, to = back ? redoStack : undoStack;
  if (!from.length) return false;
  to.push(JSON.stringify(myRegions));
  myRegions = JSON.parse(from.pop());
  if (chosenRegion >= myRegions.length) chosenRegion = -1;
  keepRegions(true);
  drawRegions();
  showRegionBoxes();
  return true;
}
addEventListener('keydown', e => {
  if (!(e.ctrlKey || e.metaKey) || e.altKey || e.repeat || building || flying || !ownMap()
      || e.target.matches('input, select, textarea') || document.querySelector('dialog[open]')) return;
  const region = myRegions[chosenRegion], code = e.code || `Key${e.key.toUpperCase()}`;
  let done = false;
  if (code === 'KeyC' && region) {
    regionClipboard = structuredClone(region);
    status('Region copied. Ctrl+V pastes it where you look.');
    done = true;
  } else if (code === 'KeyX' && region) {
    regionClipboard = structuredClone(region);
    myRegions.splice(chosenRegion, 1);
    chosenRegion = -1;
    keepRegions(); drawRegions(); showRegionBoxes();
    done = true;
  } else if (code === 'KeyV' && regionClipboard) {
    const made = structuredClone(regionClipboard);
    made.pos = lookedSpot().map((v, k) => Math.min(v, tile.size[k] - made.size[k]));
    myRegions.push(made);
    keepRegions();
    chooseRegion(myRegions.length - 1);
    done = true;
  } else if (code === 'KeyZ' && !e.shiftKey) {
    done = stepRegions(true);
  } else if (code === 'KeyY' || (code === 'KeyZ' && e.shiftKey)) {
    done = stepRegions(false);
  }
  if (done) { e.preventDefault(); e.stopImmediatePropagation(); }
}, true);

// Delete or Backspace takes the chosen region away.
addEventListener('keydown', e => {
  if ((e.key !== 'Delete' && e.key !== 'Backspace') || e.repeat || building || flying || !ownMap() || !myRegions[chosenRegion]
      || e.target.matches('input, select, textarea') || document.querySelector('dialog[open]') || (editing && picked)) return;
  e.preventDefault();
  e.stopImmediatePropagation();
  myRegions.splice(chosenRegion, 1);
  chosenRegion = -1;
  keepRegions();
  drawRegions();
  showRegionBoxes();
}, true);

function showRegionBoxes() { buildOutlines(); dirty = true; }

async function loadRegions() {
  const at = tile;
  try {
    const reply = await request('/api/regions', { group: at.group });
    if (tile !== at || reply.problem) return;
    myRegions = reply.regions;
    lastSnap = JSON.stringify(myRegions);
    mobNames = reply.types;
    drawRegions();
    showRegionBoxes();
  } catch (error) {
    status(`Could not read the regions: ${error.message}`, undefined, true);
  }
}

// One save after another, so an older one can never land on top of a newer.
function keepRegions(fromHistory = false) {
  const now = JSON.stringify(myRegions);                       // one undo step for each finished change
  if (!fromHistory && lastSnap !== null && lastSnap !== now) {
    undoStack.push(lastSnap);
    if (undoStack.length > 100) undoStack.shift();
    redoStack = [];
  }
  lastSnap = now;
  const group = tile.group, regions = structuredClone(myRegions), mine = ++regionEdit;
  regionSaves = regionSaves.then(async () => {
    try {
      const reply = await request('/api/regions', { group, regions });
      if (reply.problem) return status(`Not saved: ${reply.problem}`, undefined, true);
      if (mine === regionEdit) status('Saved. Build mod to use it in game.');
    } catch (error) {
      status(`Not saved: ${error.message}`, undefined, true);
    }
  });
}

function chooseRegion(i) {
  chosenRegion = i;
  drawRegions();
  showRegionBoxes();
}

// Where a new region goes: on top of the block in the middle of the screen, else where the camera is.
function lookedSpot() {
  const x = canvas.clientWidth / 2, y = canvas.clientHeight / 2;
  const hit = pick(x, y);
  const at = hit ? [hit.x, hit.y + 1, hit.z] : building || flying ? ray(x, y).eye : camera.target;
  return at.map((v, k) => Math.min(tile.size[k] - 1, Math.max(0, Math.floor(v))));
}

function makeRegion() {
  if (!ownMap()) return;
  myRegions.push({ kind: '', pos: lookedSpot(), size: [1, 1, 1], mobs: [] });
  if (building) leaveBuild();                       // the boxes to fill in need the mouse
  keepRegions();
  chooseRegion(myRegions.length - 1);
}

function drawRegions() {
  $('regionList').replaceChildren(...myRegions.map((region, i) => el('button', regionLabel(region, i),
    { className: i === chosenRegion ? 'wide on' : 'wide', onclick: () => chooseRegion(i === chosenRegion ? -1 : i) })));
  const region = myRegions[chosenRegion], form = $('regionForm');
  if (!region) return form.replaceChildren();
  const redraw = () => { keepRegions(); drawRegions(); showRegionBoxes(); };

  const type = el('select', undefined, { onchange: () => {
    region.kind = type.value;
    if ((region.kind === 'mobs' || region.kind === 'fight') && !region.mobs.length) {
      region.mobs = [{ type: mobNames.includes('zombie') ? 'zombie' : mobNames[0], count: 3 }];
    }
    redraw();
  } });
  type.append(...REGION_KINDS.map(([value, name]) => el('option', name, { value })));
  type.value = region.kind;

  // A number box changes its value in place, so arrows and typing carry on where they were.
  const number = (label, value, min, max, set) => {
    const input = el('input', undefined, { type: 'number', step: 1, min, max });
    input.value = value;
    input.onchange = () => {
      input.value = set(Math.min(max, Math.max(min, Math.round(+input.value) || min)));
      keepRegions();
      showRegionBoxes();
    };
    const box = el('label', label);
    box.append(input);
    return box;
  };
  const row = (...parts) => { const line = el('div', undefined, { className: 'chips' }); line.append(...parts); return line; };
  const place = ['x', 'height', 'z'].map((name, k) => number(name, region.pos[k], 0, tile.size[k] - region.size[k],
    value => region.pos[k] = value));
  const size = ['x', 'height', 'z'].map((name, k) => number(name, region.size[k], 1, tile.size[k], value => {
    region.size[k] = value;
    region.pos[k] = Math.min(region.pos[k], tile.size[k] - value);       // stays inside the map
    place[k].firstElementChild.value = region.pos[k];
    place[k].firstElementChild.max = tile.size[k] - value;
    return value;
  }));

  const parts = [type, el('p', regionKind(region.kind)[2]), el('b', 'Size'), row(...size), el('b', 'Position'), row(...place)];
  if (region.kind === 'mobs' || region.kind === 'fight') {
    parts.push(el('b', 'Mobs'));
    region.mobs.forEach((mob, i) => {
      const which = el('select', undefined, { onchange: () => { mob.type = which.value; keepRegions(); } });
      which.append(...mobNames.map(name => el('option', name, { value: name })));
      which.value = mob.type;
      parts.push(row(which, number('how many', mob.count, 1, 30, value => mob.count = value),
                     el('button', '✕', { title: 'Take this mob out', onclick: () => { region.mobs.splice(i, 1); redraw(); } })));
    });
    parts.push(el('button', 'Add a mob', { className: 'wide', onclick: () => {
      region.mobs.push({ type: mobNames.includes('skeleton') ? 'skeleton' : mobNames[0], count: 2 });
      redraw();
    } }));
  }
  parts.push(el('button', 'Move to where I look', { className: 'wide', onclick: () => {
    region.pos = lookedSpot().map((v, k) => Math.min(v, tile.size[k] - region.size[k]));
    redraw();
  } }));
  parts.push(el('button', 'Delete region', { className: 'wide', onclick: () => {
    myRegions.splice(chosenRegion, 1);
    chosenRegion = -1;
    redraw();
  } }));
  form.replaceChildren(...parts);
}

$('makeRegion').onclick = () => { makeRegion(); $('makeRegion').blur(); };
// Typing and arrow keys in here are for these boxes, not for flying about.
$('regionForm').addEventListener('keydown', e => e.stopPropagation());
addEventListener('keydown', e => {
  if (e.repeat || flying || !ownMap() || e.target.matches('input, select, textarea') || document.querySelector('dialog[open]')
      || !pressed(e, 'region')) return;
  e.preventDefault();
  makeRegion();
});
