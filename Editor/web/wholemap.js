'use strict';
// The whole-map view. One tile of the mission is open as usual, so every tool works on it, and the other tiles are
// drawn round it, joined at the doors. Clicking another one's name in the view opens that one within the map;
// picking a tile in the list leaves the map and shows that tile alone.
// Each tile keeps its own way up while open, so the map turns to match.

let around = null;

async function listMissions() {
  const { missions } = await getJson('/api/missions');
  const pick = $('wholeMap');
  pick.replaceChildren(pick.options[0], ...missions.map(name => new Option(name.replace('#', ' › '), name)));
  pick.value = around?.mission || '';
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

const askTile = (group, id) => getJson(`/api/tile?group=${encodeURIComponent(group)}&id=${encodeURIComponent(id)}`);
// One tile's reply, unpacked: the same steps open() takes. "asked": the reply, if it was asked for before.
async function fetchTile(group, id, asked) {
  const reply = await (asked || askTile(group, id));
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

const nameOf = part => `${part.group}/${part.id}`;

function surroundings(layout) {
  const tiles = new Map();                                     // a tile's name -> the tile, fetched
  const turns = new Map();                                     // "number,data,quarters" -> data after turning
  let others = null, textures = null, drawn = new Map();       // drawn: square of the map -> its meshes
  const home = () => layout.tiles[self.current];
  // the tile a part of the layout shows: the open one where the map uses it twice
  const tileOf = part => nameOf(part) === nameOf(home()) ? tile : tiles.get(nameOf(part));
  const quartersOf = part => (part.turn - home().turn) & 3;
  const turnedValue = (id, value, q) => q && id ? turns.get(`${id},${value},${q}`) ?? value : value;
  const freeDrawn = pair => freeMeshes(pair);
  // where a place of the open tile is in part "part", counted the part's way, or null
  const within = (part, cell) => {
    const box = seenFrom(home(), part.pos, part.size), rel = cell.map((v, k) => v - box.pos[k]);
    if (rel.some((v, k) => v < 0 || v >= box.size[k])) return null;
    const [x, z] = turnBoxBy(4 - quartersOf(part), [rel[0], rel[2], 1, 1], [box.size[0], box.size[2]]);
    return [x, rel[1], z];
  };
  const gridIndex = cell => {                                  // a place of the open tile in the gathered box
    if (!others) return -1;
    const [sx, sy, sz] = others.size, [a, b, c] = cell.map((v, k) => v - self.at[k]);
    return a >= 0 && b >= 0 && c >= 0 && a < sx && b < sy && c < sz ? (b * sz + c) * sx + a : -1;
  };
  const self = {
    mission: layout.name, layout, current: 0, models: [], at: [0, 0, 0],
    has: next => { const p = layout.tiles[self.current]; return p.id === next.id && p.group === next.group; },
    get blocks() { return [...drawn.values()].flat(); },
    get list() {
      return layout.tiles;
    },
    drop() { drawn.forEach(freeDrawn); drawn.clear(); freeMeshes(self.models); self.models = []; textures = null; others = null; },

    // ---- building in any tile, places given as the open tile counts them ----
    holds: cell => layout.tiles.some((part, n) => n !== self.current && !!within(part, cell)),
    ceiling: () => others ? self.at[1] + others.size[1] - 1 : tile.size[1] - 1,

    // The block there in the other tiles, its data turned the open tile's way; null for none.
    spot(cell) {
      const i = gridIndex(cell);
      if (i < 0 || !others.ids[i]) return null;
      const id = others.ids[i], data = (others.data[i >> 1] >> (i & 1 ? 0 : 4)) & 15;
      const owned = layout.tiles.some((part, n) => {
        const at = n !== self.current && within(part, cell), one = at && tileOf(part);
        return !!one && one.owner.has((at[1] * one.size[2] + at[2]) * one.size[0] + at[0]);
      });
      return { id, data, owned };
    },

    // The boxes to aim at there.
    aim(cell, pastLiquid) {
      const i = gridIndex(cell);
      if (i < 0 || !others.ids[i]) return null;
      const info = tile.lookup.get(others.ids[i] * 16 + ((others.data[i >> 1] >> (i & 1 ? 0 : 4)) & 15));
      if (pastLiquid && info?.shape === 'liquid') return null;
      return inTile(others, () => aimBoxes(...cell.map((v, k) => v - self.at[k])));
    },

    // Ask once how each of these [number, data] turns.
    async learnTurns(pairs) {
      let ask = [...new Map(pairs.filter(([id]) => id).map(p => [p[0] * 16 + p[1], p])).values()]
        .filter(([id, value]) => !turns.has(`${id},${value},3`));
      let now = ask.map(p => p[1]);
      for (let q = 1; q < 4 && ask.length; q++) {
        now = (await request('/api/turnblocks', { pairs: ask.map(([id], k) => [id, now[k]]) })).data;
        ask.forEach(([id, value], k) => turns.set(`${id},${value},${q}`, now[k]));
      }
    },
    // The same pairs every way round, for their pictures to be loaded.
    turned: pairs => pairs.flatMap(([id, value]) => [0, 1, 2, 3].map(q => [id, turnedValue(id, value, q)])),

    // Which tile each block of a change belongs to: [{to (null: the open one), list in that tile's own places}].
    // It is the tile that has a block there; in empty space the open one, else the first whose box holds it.
    async share(list) {
      await self.learnTurns(list.map(b => [b.id, b.data]));
      const shares = new Map();
      let lost = 0;
      for (const block of list) {
        const open = inBox(block.cell);
        let found = open && tile.ids[indexOf(block.cell)] ? { to: null, cell: block.cell, q: 0 } : null, spare = null;
        for (const [n, part] of found ? [] : layout.tiles.entries()) {
          const cell = n !== self.current && within(part, block.cell), one = cell && tileOf(part);
          if (!one) continue;
          const here = { to: one === tile ? null : one, cell, q: quartersOf(part) };
          if (one.ids[(cell[1] * one.size[2] + cell[2]) * one.size[0] + cell[0]]) { found = here; break; }
          spare ||= here;
        }
        found ||= open ? { to: null, cell: block.cell, q: 0 } : spare;
        if (!found) { lost++; continue; }
        if (!shares.has(found.to)) shares.set(found.to, { to: found.to, list: [] });
        shares.get(found.to).list.push({ ...block, cell: found.cell, data: turnedValue(block.id, block.data, (4 - found.q) & 3) });
      }
      if (lost) toast('No tile there to build in');
      return [...shares.values()];
    },

    // Show a changed block of "to" (null: the open tile) wherever else the map uses that tile.
    mirror(to, [x, y, z], id, value, stale) {
      if (!others) return;
      const [sx, , sz] = others.size, across = Math.ceil(sx / CHUNK), along = Math.ceil(sz / CHUNK);
      for (const [n, part] of layout.tiles.entries()) {
        if (n === self.current || tileOf(part) !== (to || tile)) continue;
        const box = seenFrom(home(), part.pos, part.size), q = quartersOf(part), [w, , d] = (to || tile).size;
        const [tx, tz] = turnBoxBy(q, [x, z, 1, 1], [w, d]), cell = [box.pos[0] + tx, box.pos[1] + y, box.pos[2] + tz];
        const i = gridIndex(cell), data = turnedValue(id, value, q);
        if (i < 0) continue;
        others.ids[i] = id;
        others.data[i >> 1] = i & 1 ? (others.data[i >> 1] & 0xF0) | data : (others.data[i >> 1] & 0x0F) | (data << 4);
        const gx = cell[0] - self.at[0], gz = cell[2] - self.at[2];
        for (const [dx, dz] of [[0, 0], [-1, 0], [1, 0], [0, -1], [0, 1], [-1, -1], [1, -1], [-1, 1], [1, 1]]) {
          const cx = Math.floor((gx + dx) / CHUNK), cz = Math.floor((gz + dz) / CHUNK);
          if (cx >= 0 && cz >= 0 && cx < across && cz < along) stale.add(cz * across + cx);
        }
      }
    },

    // Draw those squares again.
    async remesh(squares) {
      if (!others) return;
      const { size, ids, data } = others, across = Math.ceil(size[0] / CHUNK);
      const fill = filler(size, ids, data, tile.lookup);
      for (const n of squares) {
        const solid = new Builder(), liquid = new Builder(), pair = [];
        fill(solid, liquid, (n % across) * CHUNK, Math.floor(n / across) * CHUNK);
        for (const [builder, blend] of [[solid, false], [liquid, true]]) if (builder.quads) pair.push({ ...builder.upload(), blend });
        freeDrawn(drawn.get(n) || []);
        drawn.set(n, pair);
      }
    },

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
      tiles.delete(nameOf(home));
      // the tiles still to read, two asked for ahead: the kit reads the next while this one is unpacked
      const ahead = new Map(), missing = [...new Map(layout.tiles.map(part => [nameOf(part), part])).values()]
        .filter(part => nameOf(part) !== nameOf(home) && !tiles.has(nameOf(part)));
      const askAhead = () => {
        while (missing.length && ahead.size < 3) {
          const part = missing.shift(), asked = askTile(part.group, part.id);
          asked.catch(() => {});                               // reported when it is its turn
          ahead.set(nameOf(part), asked);
        }
      };
      for (const [n, part] of layout.tiles.entries()) {
        if (n === self.current) continue;
        const copy = nameOf(part) === nameOf(home);              // the open tile used a second time
        let one = copy ? null : tiles.get(nameOf(part));
        if (!one) {
          status(`Reading ${part.id}…`, n / layout.tiles.length);
          askAhead();
          one = await fetchTile(part.group, part.id, ahead.get(nameOf(part)));
          ahead.delete(nameOf(part));
          tile = one;                                          // applyPrefabs and placedModels work on "tile"
          applyPrefabs();
          one.shown = [...placedModels()].filter(({ model }) => model.effect !== 'particles' && model.effect !== 'light');
          tile = keep;
          if (!copy) tiles.set(nameOf(part), one);
        }
        placed.push({ part, one, quarters: (part.turn - home.turn) & 3, ...seenFrom(home, part.pos, part.size) });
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
      drawn.forEach(freeDrawn); drawn.clear(); freeMeshes(self.models);
      const across = Math.ceil(others.size[0] / CHUNK), count = across * Math.ceil(others.size[2] / CHUNK);
      for (let n = 0; n < count; n += 8) {
        await self.remesh(Array.from({ length: Math.min(8, count - n) }, (_, k) => n + k));
        status('Drawing the rest of the map…', n / count);
        await nextFrame();
      }
      const groups = new Map(), movers = [];
      for (const { model, move } of others.models) await addModel(groups, movers, model, move);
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
    await saving;                                              // so the tile is read with its last edits
    around?.drop();
    around = surroundings(layout);
    around.current = Math.max(0, layout.tiles.findIndex(p => p.label === 'start'));
    const home = layout.tiles[around.current];
    await open(home.group, home.id);
    const whole = seenFrom(home, [0, 0, 0], layout.size);
    camera.target = whole.pos.map((v, i) => v + whole.size[i] / 2);
    camera.distance = Math.max(whole.size[0], whole.size[2]) * 1.1;
    dirty = true;
    status(`${name}: ${layout.tiles.length} tiles. Build (B) works on every tile; chests, mobs and pieces on ${home.id}, or click another name. Pick from the list to see one alone.` +
           (layout.notes.length ? ` · ${layout.notes.join(' · ')}` : ''));
  } catch (error) {
    status(`Could not lay out ${name}: ${error.message}`, undefined, true);
    console.error(error);
  }
}
