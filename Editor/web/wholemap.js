'use strict';
// The whole-map view. One tile of the mission is open as usual, so every tool works on it, and the other tiles are
// drawn round it, joined at the doors. Clicking another one's name in the view opens that one within the map;
// picking a tile in the list leaves the map and shows that tile alone.
// Each tile keeps its own way up while open, so the map turns to match.

let around = null;

async function listMissions() {
  const { missions } = await getJson('/api/missions');
  const pick = $('wholeMap');
  pick.append(...missions.map(name => new Option(name, name)));
  pick.onchange = () => {
    if (pick.value) return openWholeMap(pick.value);
    if (around) openAlone(tile.group, tile.id);
  };
}

// One tile by itself, leaving any whole map.
async function openAlone(group, id) {
  if (loading) return;
  await saving;
  around?.drop();
  around = null;
  await open(group, id);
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

// A box [x, z, width, depth] inside a map of [width, depth], after quarter turns clockwise.
function turnBoxBy(quarters, [x, z, dx, dz], [W, D]) {
  for (let q = 0; q < (quarters & 3); q++) { [x, z, dx, dz] = [D - z - dz, x, dz, dx]; [W, D] = [D, W]; }
  return [x, z, dx, dz];
}

// A tile's own width and depth, before the layout turns it.
const ownSize = part => part.turn % 2 ? [part.size[2], part.size[0]] : [part.size[0], part.size[2]];

// A box of the whole map, {pos, size}, as tile "home" sees it from the inside.
function seenFrom(home, pos, size) {
  const [x, z, dx, dz] = turnBoxBy(4 - home.turn, [pos[0] - home.pos[0], pos[2] - home.pos[2], size[0], size[2]],
                                   [home.size[0], home.size[2]]);
  return { pos: [x, pos[1] - home.pos[1], z], size: [dx, size[1], dz] };
}

// A box of tile "part", [pos, size] from its own corner, where it lies in the whole map.
function inMap(part, pos, size) {
  const [x, z, dx, dz] = turnBoxBy(part.turn, [pos[0], pos[2], size[0], size[2]], ownSize(part));
  return { pos: [x + part.pos[0], pos[1] + part.pos[1], z + part.pos[2]], size: [dx, size[1], dz] };
}

function surroundings(layout) {
  const tiles = new Map();                                     // part number -> its tile, fetched
  let others = null, textures = null;
  const self = {
    mission: layout.name, layout, current: 0, blocks: [], models: [], at: [0, 0, 0],
    has: next => { const p = layout.tiles[self.current]; return p.id === next.id && p.group === next.group; },
    get list() {
      return layout.tiles;
    },
    drop() { freeMeshes(self.blocks); freeMeshes(self.models); self.blocks = []; self.models = []; textures = null; others = null; },

    // What can be bumped into in the other tiles, at a place given as the open tile counts it.
    solidAt(x, y, z) {
      if (!others) return [];
      const [sx, sy, sz] = others.size, [a, b, c] = [x - self.at[0], y - self.at[1], z - self.at[2]];
      if (a < 0 || b < 0 || c < 0 || a >= sx || b >= sy || c >= sz) return [];
      const i = (b * sz + c) * sx + a, id = others.ids[i];
      if (!id) return [];
      const value = (others.data[i >> 1] >> (i & 1 ? 0 : 4)) & 15, p = tile.lookup.get(id * 16 + value);
      if (!p) return [];
      return p.shape === 'stairs' ? shapeBoxes(p.shape, value, null) : boxesOf(p.shape, value);
    },

    // Everything but the open tile, gathered into one box as the open tile sees it.
    async prepare(next) {
      self.drop();
      const home = layout.tiles[self.current], keep = tile, placed = [];
      // the open tile may get edited, so any copy of it kept from before is stale
      for (const n of tiles.keys()) if (layout.tiles[n].id === home.id) tiles.delete(n);
      for (const [n, part] of layout.tiles.entries()) {
        if (n === self.current) continue;
        if (!tiles.has(n)) {
          status(`Reading ${part.id}…`, n / layout.tiles.length);
          const one = await fetchTile(part.group, part.id);
          tile = one;                                          // applyPrefabs and placedModels work on "tile"
          applyPrefabs();
          one.shown = [...placedModels()].filter(({ model }) => model.effect !== 'particles' && model.effect !== 'light');
          tile = keep;
          tiles.set(n, one);
        }
        placed.push({ part, one: tiles.get(n), quarters: (part.turn - home.turn) & 3, ...seenFrom(home, part.pos, part.size) });
      }
      const low = [0, 1, 2].map(i => Math.min(0, ...placed.map(p => p.pos[i])));
      const size = [0, 1, 2].map(i => Math.max(1, ...placed.map(p => p.pos[i] + p.size[i] - low[i])));
      const ids = new Uint16Array(size[0] * size[1] * size[2]), data = new Uint8Array((ids.length + 1) >> 1);
      const models = [], boxes = [];
      for (const { part, one, quarters, pos } of placed) {
        const [w, h, d] = one.size, offset = pos.map((v, i) => v - low[i]);
        // which way stairs, doors and the like face, after the turn
        let facing = new Map();
        if (quarters) {
          const pairs = new Set();
          for (let i = 0; i < one.ids.length; i++) if (one.ids[i]) pairs.add(one.ids[i] * 16 + ((one.data[i >> 1] >> (i & 1 ? 0 : 4)) & 15));
          let now = [...pairs].map(key => key & 15);
          const kinds = [...pairs].map(key => key >> 4);
          for (let q = 0; q < quarters; q++) now = (await request('/api/turnblocks', { pairs: kinds.map((id, k) => [id, now[k]]) })).data;
          facing = new Map([...pairs].map((key, k) => [key, now[k]]));
        }
        for (let y = 0; y < h; y++) for (let z = 0; z < d; z++) for (let x = 0; x < w; x++) {
          const from = (y * d + z) * w + x, block = one.ids[from];
          if (!block) continue;
          let value = (one.data[from >> 1] >> (from & 1 ? 0 : 4)) & 15;
          if (quarters) value = facing.get(block * 16 + value);
          const [tx, tz] = quarters === 1 ? [d - 1 - z, x] : quarters === 2 ? [w - 1 - x, d - 1 - z] : quarters === 3 ? [z, w - 1 - x] : [x, z];
          const to = ((y + offset[1]) * size[2] + tz + offset[2]) * size[0] + tx + offset[0];
          ids[to] = block;
          data[to >> 1] = to & 1 ? (data[to >> 1] & 0xF0) | value : (data[to >> 1] & 0x0F) | (value << 4);
        }
        const point = ([x, y, z]) => {
          const [tx, tz] = turnBoxBy(quarters, [x, z, 0, 0], [w, d]);
          return [tx + pos[0], y + pos[1], tz + pos[2]];
        };
        for (const { model, move } of one.shown) models.push({ model, move: p => point(move(p)) });
        const addKind = p => {
          if (!next.lookup.has(p.id * 16 + p.data)) { next.palette.push(p); next.lookup.set(p.id * 16 + p.data, p); }
        };
        one.palette.forEach(addKind);
        for (const [key, value] of facing) {             // the same blocks, facing their new way
          const info = one.palette.find(p => p.id === key >> 4);
          if (info) addKind({ ...info, data: value });
        }
        Object.assign(next.animations, one.animations);
        for (const [list, kind] of [[one.regions, 'region'], [one.doors, 'door']]) {
          for (const r of list) {
            const box = seenFrom(home, ...Object.values(inMap(part, r.pos, r.size)));
            boxes.push({ ...box, kind, type: r.type, travel: one.travels?.[r.name], label: r.name || r.tags || (r.type === 'loot' ? 'chest spot (chance)' : r.type === 'spawn' ? 'mob spawn' : '') });
          }
        }
      }
      self.at = low;
      others = { size, ids, data, models, boxes };
    },

    async mesh() {
      if (!others || textures === textureArray) return;
      textures = textureArray;
      freeMeshes(self.blocks); freeMeshes(self.models);
      const blocks = [], { size, ids, data } = others;
      const fill = filler(size, ids, data, tile.lookup);
      for (let z = 0, n = 0; z < size[2]; z += CHUNK) for (let x = 0; x < size[0]; x += CHUNK, n++) {
        const solid = new Builder(), liquid = new Builder();
        fill(solid, liquid, x, z);
        for (const [builder, blend] of [[solid, false], [liquid, true]]) if (builder.quads) blocks.push({ ...builder.upload(), blend });
        if (n % 8 === 7) { status('Drawing the rest of the map…', z / size[2]); await nextFrame(); }
      }
      const groups = new Map(), movers = [];
      for (const { model, move } of others.models) await addModel(groups, movers, model, move);
      self.blocks = blocks;
      self.models = uploadModels(groups, movers);
    },

    outlines() {
      const colour = b => b.kind === 'door' ? [0, 0.9, 1] : ({ trigger: [1, 0.6, 0.15], spawn: [1, 0.25, 0.25], loot: [1, 0.9, 0.2] })[b.type] || [1, 0.2, 0.8];
      const home = layout.tiles[self.current];
      return [
        ...(others?.boxes || []).map(b => ({ ...outline(b.pos, b.size, colour(b), b.kind, b.label), travel: b.travel, other: true })),
        ...layout.tiles.map((p, n) => {
          const box = seenFrom(home, p.pos, p.size);
          return { ...outline(box.pos, box.size, n === self.current ? [0.5, 1, 0.6] : [1, 1, 1], 'section', p.id),
                   open: n === self.current ? null : () => activate(n) };
        }),
      ];
    },
  };
  return self;
}

// Open tile n of the mission, keeping the view where it was over the map.
async function activate(n) {
  if (loading || !around) return;
  const from = around.layout.tiles[around.current], to = around.layout.tiles[n];
  const view = { ...camera, target: camera.target.slice() };
  await saving;                                                // so the tile left behind is read with its edits
  around.current = n;
  await open(to.group, to.id);
  const at = seenFrom(to, inMap(from, view.target, [0, 0, 0]).pos, [0, 0, 0]).pos;
  camera.target = at;
  camera.distance = view.distance;
  camera.pitch = view.pitch;
  camera.yaw = view.yaw - ((from.turn - to.turn) & 3) * Math.PI / 2;
  dirty = true;
}

async function openWholeMap(name) {
  if (loading) return;
  try {
    status(`Laying out ${name}…`, 0);
    const layout = await getJson(`/api/layout?name=${encodeURIComponent(name)}`);
    if (!layout.tiles?.length) throw new Error('no tiles to show');
    around?.drop();
    around = surroundings(layout);
    around.current = Math.max(0, layout.tiles.findIndex(p => p.label === 'start'));
    const home = layout.tiles[around.current];
    await open(home.group, home.id);
    const whole = seenFrom(home, [0, 0, 0], layout.size);
    camera.target = whole.pos.map((v, i) => v + whole.size[i] / 2);
    camera.distance = Math.max(whole.size[0], whole.size[2]) * 1.1;
    dirty = true;
    status(`${name}: ${layout.tiles.length} tiles. Editing ${home.id}; click another name in the view to edit it, or pick from the list to see one alone.` +
           (layout.notes.length ? ` · ${layout.notes.join(' · ')}` : ''));
  } catch (error) {
    status(`Could not lay out ${name}: ${error.message}`, undefined, true);
    console.error(error);
  }
}
