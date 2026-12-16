'use strict';
// The whole-map view: every tile of a mission's way through, joined at the doors. Looking only, no editing yet.
// Each tile is loaded as usual (with your changes and its houses), then copied into one big map.

const EDIT_BUTTONS = ['editMode', 'buildMode', 'resetPlace'];

async function listMissions() {
  const { missions } = await getJson('/api/missions');
  const pick = $('wholeMap');
  pick.append(...missions.map(name => new Option(name, name)));
  pick.onchange = () => { if (pick.value) openWholeMap(pick.value); };
}

// One tile's reply, unpacked: the same steps open() takes.
async function fetchTile(group, id) {
  const reply = await getJson(`/api/tile?group=${encodeURIComponent(group)}&id=${encodeURIComponent(id)}`);
  const idBytes = await inflate(reply.ids);
  const next = { ...reply, baseIds: new Uint16Array(idBytes.buffer), baseData: await inflate(reply.data) };
  for (const list of [next.models, next.dayModels || [], next.nightModels || []]) await unpackModels(list);
  for (const a of Object.values(next.animations)) a.matrices = new Float32Array((await inflate(a.matrices)).buffer);
  for (const area of Object.values(next.pieces)) await unpackPiece(area);
  for (const area of next.prefabs) {
    area.chosen = 0;
    for (const v of area.variants) {
      for (const list of [v.models, v.dayModels || [], v.nightModels || []]) await unpackModels(list);
      v.ids = new Uint16Array((await inflate(v.ids)).buffer);
      v.data = await inflate(v.data);
    }
  }
  return next;
}

async function openWholeMap(name) {
  if (loading) return;
  loading = true;
  const before = tile;
  try {
    status(`Laying out ${name}…`, 0);
    const layout = await getJson(`/api/layout?name=${encodeURIComponent(name)}`);
    if (!layout.tiles?.length) throw new Error('no tiles to show');
    if (building) leaveBuild();
    if (editing) $('editMode').click();
    letGo();
    picked = ghost = carrying = null;
    const [sx, sy, sz] = layout.size;
    const ids = new Uint16Array(sx * sy * sz), data = new Uint8Array(Math.ceil(ids.length / 2));
    const palette = new Map(), animations = {}, joined = [], regions = [], doors = [];
    let first = null;
    for (const [number, part] of layout.tiles.entries()) {
      status(`Reading ${part.id} (${number + 1} of ${layout.tiles.length})…`, number / layout.tiles.length);
      const one = await fetchTile(part.group, part.id);
      first ||= one;
      tile = one;                                     // applyPrefabs and placedModels work on "tile"
      applyPrefabs();
      const [w, h, d] = one.size, [ox, oy, oz] = part.pos;
      for (let y = 0; y < h; y++) for (let z = 0; z < d; z++) for (let x = 0; x < w; x++) {
        const from = (y * d + z) * w + x, block = one.ids[from];
        if (!block) continue;
        const to = ((y + oy) * sz + z + oz) * sx + x + ox, value = (one.data[from >> 1] >> (from & 1 ? 0 : 4)) & 15;
        ids[to] = block;
        data[to >> 1] = to & 1 ? (data[to >> 1] & 0xF0) | value : (data[to >> 1] & 0x0F) | (value << 4);
      }
      const shift = p => [p[0] + ox, p[1] + oy, p[2] + oz];
      for (const { model, move } of placedModels()) {   // particles and lamps are left out
        if (model.effect === 'particles' || model.effect === 'light') continue;
        joined.push({ model, move: p => shift(move(p)) });
      }
      for (const p of one.palette) palette.set(p.id * 16 + p.data, p);
      Object.assign(animations, one.animations);
      regions.push(...one.regions.map(r => ({ ...r, pos: shift(r.pos) })));
      doors.push(...one.doors.map(r => ({ ...r, pos: shift(r.pos) })));
    }
    const next = {
      ...first, parts: layout.tiles, mission: name, id: name, group: 'whole map', size: layout.size, joined, regions, doors, animations,
      baseIds: ids, baseData: data, palette: [...palette.values()], lookup: palette,
      prefabs: [], pieces: {}, movable: {}, moved: {}, copies: {}, edited: {}, spots: {}, models: [], dayModels: [],
      nightModels: [], particles: {}, mobSpots: [], mobModels: {}, mobs: [], chests: [], chestKinds: {}, stock: [],
    };
    tile = next;
    past = []; future = []; givenUp.clear(); unknownBlocks.clear();
    catalogueFor = null;
    clearTimeout(nudgeTimer);
    note('');
    status('Drawing the whole map…', 0.9);
    await loadTextures(next.palette, []);
    applyPrefabs();
    const faces = await buildMesh();
    await buildModels();
    buildOutlines();
    buildPrefabPanel();
    camera.target = [sx / 2, sy / 2, sz / 2];
    camera.distance = Math.max(sx, sz) * 1.1;
    $('cut').max = sy;
    $('cut').value = sy;
    $('cutValue').textContent = sy;
    $('info').style.display = 'none';
    for (const button of EDIT_BUTTONS) $(button).disabled = true;
    showList();
    showPicked();
    dirty = true;
    status(`${name}: ${layout.tiles.length} tiles, ${sx}×${sy}×${sz}, ${faces.toLocaleString()} faces. Looking only: ` +
           'pick a tile on the left to edit it.' + (layout.notes.length ? ` · ${layout.notes.join(' · ')}` : ''));
  } catch (error) {
    tile = before;
    status(`Could not lay out ${name}: ${error.message}`, undefined, true);
    console.error(error);
  } finally {
    loading = false;
  }
}
