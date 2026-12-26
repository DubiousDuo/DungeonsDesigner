// Selection tools for Build mode: two corners mark a box, which can be filled, cleared, copied, cut and pasted.
// Loaded after blocks.js, whose state and block editing this works with.

const SELECT_LIMIT = 131072;
let selection = { tile: null, a: null, b: null };     // the two corners, of the map they were set in
let selectionLine = null;
let clipboard = null;                                 // {size, ids, data}: a box of blocks, kept between maps
let pasting = false;                                  // the clipboard is in hand, waiting to be put down
let pasteGhost = null;                                // drawn by viewer.js: {blocks, at, line}

const freeLine = line => { if (line) { gl.deleteVertexArray(line.vao); gl.deleteBuffer(line.buffer); } };
const volume = size => size[0] * size[1] * size[2];
const sizeName = size => `${size[0]} × ${size[1]} × ${size[2]}`;

// The selected box, or null.
function selected() {
  if (selection.tile !== tile || !selection.a) return null;
  const a = selection.a, b = selection.b || a;
  const low = a.map((v, k) => Math.min(v, b[k]));
  return { low, size: a.map((v, k) => Math.abs(v - b[k]) + 1) };
}

function drawBox() {
  freeLine(selectionLine);
  const box = selected();
  selectionLine = box && outline(box.low.map(v => v - 0.01), box.size.map(v => v + 0.02), [1, 0.85, 0.15], 'cursor', null);
  dirty = true;
}

// The block looked at, or with nothing there, the one the player's feet are in.
const aimedCell = () => {
  const hit = lookedAt();
  if (hit) return [hit.x, hit.y, hit.z];
  const feet = player.pos.map(Math.floor);
  return inside(feet) ? feet : feet.map((v, k) => Math.max(0, Math.min(tile.size[k] - 1, v)));
};

function setCorner(which) {
  if (selection.tile !== tile) selection = { tile, a: null, b: null };
  const cell = aimedCell();
  if (which === 'a' || !selection.a) selection.a = cell;
  else selection.b = cell;
  drawBox();
  const box = selected();
  toast(`Corner ${which === 'a' ? 1 : 2} set · ${sizeName(box.size)}`);
}

// Move the top of the box up or down.
function taller(by) {
  if (!selected()) return toast('Nothing selected');
  if (!selection.b) selection.b = selection.a.slice();
  const top = selection.b[1] >= selection.a[1] ? selection.b : selection.a;
  const other = top === selection.b ? selection.a : selection.b;
  top[1] = Math.max(other[1], Math.min(around ? around.ceiling() : tile.size[1] - 1, top[1] + by));
  drawBox();
  toast(sizeName(selected().size));
}

function deselect() {
  if (pasting) return stopPasting();
  selection = { tile: null, a: null, b: null };
  drawBox();
  toast('Selection cleared');
}

function eachCell({ low, size }, visit) {
  for (let y = 0; y < size[1]; y++) for (let z = 0; z < size[2]; z++) for (let x = 0; x < size[0]; x++) {
    visit([low[0] + x, low[1] + y, low[2] + z], (y * size[2] + z) * size[0] + x);
  }
}

// The selection, if there is one and it is not too big to work on; else say why and give null.
function workable() {
  const box = selected();
  if (!box) { toast(`Select something first: ${keyName(binds.corner1)} and ${keyName(binds.corner2)} set the corners`); return null; }
  if (volume(box.size) > SELECT_LIMIT) { toast(`At most ${SELECT_LIMIT.toLocaleString()} blocks at once`); return null; }
  return box;
}

function copySelection(quiet = false) {
  const box = workable();
  if (!box) return false;
  const ids = new Uint16Array(volume(box.size)), data = new Uint8Array(ids.length);
  eachCell(box, (cell, n) => {
    const here = spot(cell);
    ids[n] = here.id;
    data[n] = here.id ? here.data : 0;
  });
  clipboard = { size: box.size.slice(), ids, data };
  if (!quiet) toast(`Copied ${sizeName(box.size)} · ${keyName(binds.paste)} to paste`);
  return true;
}

function eraseSelection() {
  const box = workable();
  if (!box || loading) return;
  const list = [];
  eachCell(box, cell => { if (spot(cell).id) list.push(...broken(cell)); });
  if (list.length) editCells(list);
  toast(`Cleared ${sizeName(box.size)}`);
}

function cutSelection() {
  if (loading || !copySelection(true)) return;
  eraseSelection();
  toast(`Cut ${sizeName(clipboard.size)} · ${keyName(binds.paste)} to paste`);
}

// Everything selected becomes the block in hand, whatever was there.
async function fillSelection() {
  const box = workable(), info = hotbar[slot];
  if (!box || loading) return;
  if (!info) return toast('Nothing in hand to fill with');
  if (['door', 'bed'].includes(info.shape)) return toast(`Put ${niceName(info)}s down one at a time`);
  const at = aimedCell();
  const data = dataFor(info, lookedAt() || { x: at[0], y: at[1], z: at[2], face: [0, 1, 0], point: at });
  await ensureKind(info, data);
  const list = [], join = info.shape === 'rail' && !railChoice(info);
  eachCell(box, cell => { if (!inTheWay(cell, info.shape, data)) list.push({ cell, id: info.id, data, join }); });
  editCells(list);
  toast(`Filled ${sizeName(box.size)} with ${niceName(info)}`);
}

// ---- pasting ---------------------------------------------------------------
async function startPasting() {
  if (!clipboard) return toast('Nothing copied yet');
  if (loading) return;
  pasting = true;
  await buildGhost();
  toast(`Right click: put it down · ${keyName(binds.rotate)}: turn · Left click: put away`);
}

function stopPasting() {
  pasting = false;
  freeGhost();
  dirty = true;
}

function freeGhost() {
  if (!pasteGhost) return;
  freeMeshes(pasteGhost.blocks);
  freeLine(pasteGhost.line);
  pasteGhost = null;
}

// The clipboard as a little map of its own, to draw where it would go.
async function buildGhost() {
  const { size, ids } = clipboard, values = new Map();
  ids.forEach((id, n) => { if (id) values.set(id * 16 + clipboard.data[n], [id, clipboard.data[n]]); });
  await settledKinds(values, kindsById());                  // turned blocks may be kinds this map has not got
  if (!pasting) return;
  const packed = new Uint8Array((ids.length + 1) >> 1);
  clipboard.data.forEach((v, n) => { packed[n >> 1] |= n & 1 ? v : v << 4; });
  const fill = filler(size, ids, packed, tile.lookup), blocks = [];
  for (let z = 0; z < size[2]; z += CHUNK) for (let x = 0; x < size[0]; x += CHUNK) {
    const solid = new Builder(), liquid = new Builder();
    fill(solid, liquid, x, z);
    for (const [builder, blend] of [[solid, false], [liquid, true]]) if (builder.quads) blocks.push({ ...builder.upload(), blend });
  }
  freeGhost();
  pasteGhost = { blocks, at: null, line: null };
  placeGhost(lookedAt());
  dirty = true;
}

// It goes against the block looked at, its floor there and centred on it.
function pasteOrigin(hit) {
  const cell = hit && placeCell(hit);
  return cell && [cell[0] - (clipboard.size[0] >> 1), cell[1], cell[2] - (clipboard.size[2] >> 1)];
}

function placeGhost(hit) {
  if (!pasteGhost) return;
  const at = pasteOrigin(hit);
  if (String(at) === String(pasteGhost.at)) return;
  pasteGhost.at = at;
  freeLine(pasteGhost.line);
  pasteGhost.line = at && outline(at.map(v => v - 0.01), clipboard.size.map(v => v + 0.02), [0.3, 1, 0.4], 'cursor', null);
  dirty = true;
}

// Air in the copy leaves what is there.
function putDownPaste() {
  const at = pasteOrigin(lookedAt());
  if (!at || loading) return;
  const list = [];
  eachCell({ low: at, size: clipboard.size }, (cell, n) => {
    if (clipboard.ids[n] && inside(cell)) list.push({ cell, id: clipboard.ids[n], data: clipboard.data[n] });
  });
  editCells(list);
}

// A quarter turn clockwise, seen from above. The data is turned by the server, by the rules it turns pieces with.
async function turnedBox({ size: [w, h, d], ids, data }) {
  const pairs = [...new Set([...ids].map((id, n) => id * 16 + data[n]).filter(key => key >> 4))];
  const reply = await request('/api/turnblocks', { pairs: pairs.map(key => [key >> 4, key & 15]) });
  const turnedData = new Map(pairs.map((key, k) => [key, reply.data[k]]));
  const out = { size: [d, h, w], ids: new Uint16Array(ids.length), data: new Uint8Array(ids.length) };
  for (let y = 0; y < h; y++) for (let z = 0; z < d; z++) for (let x = 0; x < w; x++) {
    const from = (y * d + z) * w + x, to = (y * w + x) * d + (d - 1 - z);
    out.ids[to] = ids[from];
    out.data[to] = turnedData.get(ids[from] * 16 + data[from]) || 0;
  }
  return out;
}
async function turnClipboard() {
  const held = clipboard, turned = await turnedBox(held);
  if (clipboard !== held) return;
  clipboard = turned;
  if (pasting) await buildGhost();
}

// ---- Block Groups ----------------------------------------------------------
// A selection saved under a name, to be placed again in any map. Blocks only.
async function savePrefab() {
  const box = workable();
  if (!box) return;
  held.clear();                                             // the keys are let go while the question is up
  const name = prompt(`Save these ${sizeName(box.size)} blocks as a Block Group. Name:`);
  if (!name?.trim()) return;
  const before = clipboard;
  copySelection(true);
  const { size, ids, data } = clipboard;
  clipboard = before;                                       // saving does not take over the clipboard
  const body = { name, size, ids: [...ids], data: [...data] };
  let reply = await request('/api/myprefabs/save', body);
  if (reply.exists) {
    if (!confirm(`Replace the Block Group "${name.trim()}"?`)) return;
    reply = await request('/api/myprefabs/save', { ...body, replace: true });
  }
  toast(`Saved "${reply.saved}" · find it in the inventory (${keyName(binds.inventory)})`);
}

async function showPrefabList() {
  const { prefabs } = await request('/api/myprefabs/list', {});
  $('myPrefabs').replaceChildren(...prefabs.map(({ name, size }) => {
    const row = document.createElement('div');
    const place = Object.assign(document.createElement('button'), { textContent: `${name}  ·  ${sizeName(size)}` });
    place.onclick = () => placePrefab(name);
    const remove = Object.assign(document.createElement('button'), { textContent: '✕', title: `Delete ${name}` });
    remove.onclick = async () => {
      if (!confirm(`Delete the Block Group "${name}"? Blocks already placed stay.`)) return;
      await request('/api/myprefabs/remove', { name });
      await showPrefabList();
    };
    const scatter = Object.assign(document.createElement('button'), { textContent: 'Scatter', title: `Places ${name} all over the selection, at random but never close together` });
    scatter.onclick = () => { lockMouse(); scatterPrefab(name).catch(error => toast(`Could not scatter it: ${error.message}`, true)); };
    row.append(place, scatter, remove);
    return row;
  }));
  $('noPrefabs').hidden = prefabs.length > 0;
}

// Take a saved prefab in hand, as if it had just been copied.
async function placePrefab(name) {
  lockMouse();                                              // at once, while the click still allows it
  try {
    const saved = await request('/api/myprefabs/load', { name });
    clipboard = { size: saved.size, ids: Uint16Array.from(saved.ids), data: Uint8Array.from(saved.data) };
    await startPasting();
  } catch (error) {
    toast(`Could not open "${name}": ${error.message}`, true);
  }
}

// ---- hooks for blocks.js ---------------------------------------------------
// True if the key was one of the selection's.
function selectionKey(e) {
  if (pressed(e, 'savePrefab')) savePrefab().catch(error => toast(`Not saved: ${error.message}`, true));
  else if (pressed(e, 'copy')) copySelection();
  else if (pressed(e, 'cut')) cutSelection();
  else if (pressed(e, 'paste')) startPasting();
  else if (pressed(e, 'corner1')) setCorner('a');
  else if (pressed(e, 'corner2')) setCorner('b');
  else if (pressed(e, 'deselect')) deselect();
  else if (pressed(e, 'clear')) eraseSelection();
  else if (pressed(e, 'taller')) taller(1);
  else if (pressed(e, 'shorter')) taller(-1);
  else if (pasting && pressed(e, 'rotate')) turnClipboard().catch(error => toast(`Could not turn it: ${error.message}`, true));
  else if (selected() && pressed(e, 'fill')) fillSelection();
  else return false;
  return true;
}

// True if the click was for the paste in hand.
function selectionClick(button) {
  if (!pasting) return false;
  if (button === 2) putDownPaste();
  else if (button === 0) stopPasting();
  return true;
}
