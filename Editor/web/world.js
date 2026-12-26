'use strict';
// A whole Minecraft world, loaded chunk by chunk. It is opened as a tile like any other, only far larger: its "ids" and
// "data" are looked up in the chunks near the view instead of lying in one long list, so Build mode, the selection, Block
// Groups and undo work on it as they are. Near the view every block is drawn, everything else as one plain surface.
// The world is only read (bigworld.py). What is built is kept by the kit, apart from it.

const C = 16;                          // a chunk is C by C columns
const ROOM = 2, SIDE = C + 2 * ROOM;   // its neighbours' columns that are looked at to draw it, and all of that together
const PER_AREA = 16;                   // chunks along an area, the piece the kit sends
const STONE_KEY = 1 << 4;              // a block is one number here: its own number * 16 + its data
const DETAIL = [4, 20, 12];            // chunks around you drawn block by block: least, most, usual
const SKY = [0.55, 0.72, 0.9];
const FAR_WATER = [84, 142, 180];          // seen from afar, as the water near by looks from there

const farShader = program(
  `layout(location=0) in vec3 pos; layout(location=1) in vec3 tint; uniform mat4 matrix; out vec3 vTint; out vec3 vPos;
   void main() { vTint = tint; vPos = pos; gl_Position = matrix * vec4(pos, 1); }`,
  `in vec3 vTint; in vec3 vPos; uniform sampler2D near; uniform vec2 size; uniform float cut; out vec4 color;
   void main() { if (vPos.y > cut || vPos.y > 0.5 && texture(near, vPos.xz / size).r > 0.5) discard;            // drawn block by block there
                 vec3 n = normalize(cross(dFdx(vPos), dFdy(vPos)));
                 color = vec4(vTint * (0.55 + 0.45 * max(dot(n, normalize(vec3(0.3, 1.0, 0.45))), 0.0)), 1); }`);

async function unpacked(url) {
  const reply = await fetch(url).catch(() => { throw new Error(GONE); });
  if (!reply.ok) throw new Error((await reply.json()).error);
  return new Uint8Array(await new Response(reply.body.pipeThrough(new DecompressionStream('deflate'))).arrayBuffer());
}

function wholeWorld(key, info, seenFromAbove, opened) {
  const [sx, sy, sz] = info.size, wide = sx / C;           // chunks across
  const areas = new Map();                                 // number -> {codes, kinds, chunks}, or null while on its way
  const chunks = new Map();                                // number -> {x, z, low, tall, keys}; null where there is no land
  const drawn = new Map();                                 // number -> {at, tall, list}
  const mine = new Map();                                  // number of a chunk -> {"x,y,z": [x, y, z, block]} of its changed blocks
  const behind = new Set();                                // chunks whose changes the far surface doesn't show yet
  const deepest = new Map();                               // number of a chunk -> its lowest changed block
  const heights = new Int16Array(seenFromAbove.buffer, 0, sx * sz), tops = new Uint16Array(seenFromAbove.buffer, 2 * sx * sz);
  let wanted = [], planned = '', textures = null, pictures = new Map(), learning = false, kinds = null, kindCount = -1, far = null, near = null, visible = [], view = null;
  const number = (cx, cz) => cz * wide + cx;
  const within = (cx, cz) => cx >= 0 && cz >= 0 && cx < wide && cz < wide;
  const round = (cx, cz, visit) => {
    for (let z = cz - 1; z <= cz + 1; z++) for (let x = cx - 1; x <= cx + 1; x++) if (within(x, z)) visit(number(x, z), x, z);
  };

  // ---- the blocks ----
  const areaOf = (cx, cz) => Math.floor(cz / PER_AREA) * (wide / PER_AREA) + Math.floor(cx / PER_AREA);
  async function ask(n) {
    areas.set(n, null);
    const across = wide / PER_AREA, at = info.corner.map(v => v / (C * PER_AREA));
    try {
      const raw = await unpacked(`/api/world/area?key=${key}&x=${at[0] + n % across}&z=${at[2] + Math.floor(n / across)}`);
      const end = raw.indexOf(10), head = JSON.parse(new TextDecoder().decode(raw.subarray(0, end)));
      let from = end + 1;
      const listed = new Map(head.chunks.map(([x, z, low, tall]) => {
        from += C * C * tall;
        return [z * PER_AREA + x, { low, tall, from: from - C * C * tall }];
      }));
      areas.set(n, { codes: raw, kinds: Uint16Array.from({ length: 256 }, (_, i) => head.kinds[i] ? head.kinds[i][0] * 16 + head.kinds[i][1] : 0), chunks: listed });
      dirty = true;
    } catch (error) {
      status(`Part of the world could not be read: ${error.message}`, undefined, true);
      setTimeout(() => areas.delete(n), 3000);             // and it is asked for again
    }
  }
  // A chunk's blocks; null where the world has none, undefined while they are on their way.
  function chunkAt(cx, cz) {
    if (!within(cx, cz)) return null;
    const n = number(cx, cz), known = chunks.get(n);
    if (known !== undefined) return known;
    const area = areas.get(areaOf(cx, cz));
    if (!area) return undefined;
    const has = area.chunks.get((cz % PER_AREA) * PER_AREA + cx % PER_AREA);
    if (!has) { chunks.set(n, null); return null; }
    const made = { x: cx, z: cz, low: has.low, tall: has.tall, keys: new Uint16Array(C * C * has.tall) };
    for (let i = 0; i < made.keys.length; i++) made.keys[i] = area.kinds[area.codes[has.from + i]];
    chunks.set(n, made);
    let under = Infinity;
    round(cx, cz, beside => { under = Math.min(under, deepest.get(beside) ?? Infinity); });
    if (under < Infinity) grow(made, under - 1, 0);
    for (const [x, y, z, block] of mine.get(n)?.values() || []) put(made, x, y, z, block);
    return made;
  }
  // Under what is kept of a chunk everything is stone, over it air. "grow" keeps more of either.
  function grow(chunk, from, to) {
    const low = Math.max(0, Math.min(chunk.low, from)), high = Math.min(sy, Math.max(chunk.low + chunk.tall, to));
    if (low === chunk.low && high === chunk.low + chunk.tall) return false;
    const keys = new Uint16Array(C * C * (high - low));
    keys.fill(STONE_KEY, 0, C * C * (chunk.low - low));
    keys.set(chunk.keys, C * C * (chunk.low - low));
    Object.assign(chunk, { keys, low, tall: high - low });
    return true;
  }
  function put(chunk, x, y, z, block) {
    if (y < chunk.low || y >= chunk.low + chunk.tall) grow(chunk, y - 1, y + 4);
    chunk.keys[((y - chunk.low) * C + (z & 15)) * C + (x & 15)] = block;
  }
  function blockAt(x, y, z) {
    if (y < 0 || y >= sy) return 0;
    const chunk = chunkAt(x >> 4, z >> 4);
    if (!chunk || y >= chunk.low + chunk.tall) return 0;
    return y < chunk.low ? STONE_KEY : chunk.keys[((y - chunk.low) * C + (z & 15)) * C + (x & 15)];
  }
  const blockOf = i => blockAt(i % sx, Math.floor(i / (sx * sz)), Math.floor(i / sx) % sz);

  // ---- drawing a chunk ----
  const room = SIDE * SIDE * (sy + 2), work = { ids: new Uint16Array(room), data: new Uint8Array(room >> 1), is: new Uint8Array(room), thick: new Uint8Array(room), skip: new Uint8Array(room) };
  function look() {                                         // 1: hides what is behind it. 2: leaves and ice, which do so only when thick
    if (kindCount === tile.lookup.size) return;
    kindCount = tile.lookup.size;
    kinds = new Uint8Array(65536);
    for (const [at, p] of tile.lookup) {
      if (p.shape === 'cube' || p.shape === 'log') kinds[at] = !SEE_THROUGH.test(p.name || '') ? 1 : /leaves|ice/.test(p.name) ? 2 : 0;
    }
  }
  function build(n) {
    const cx = n % wide, cz = Math.floor(n / wide), chunk = chunkAt(cx, cz);
    release(n);
    if (!chunk || !chunk.tall) return void drawn.set(n, { at: [cx * C, 0, cz * C], tall: 0, list: [], blank: !chunk });
    look();
    const low = Math.max(0, chunk.low - 1), tall = chunk.low + chunk.tall + 1 - low, floor = SIDE * SIDE, count = floor * tall;
    const keys = new Uint16Array(count);
    for (let z = -1; z <= 1; z++) for (let x = -1; x <= 1; x++) {
      const from = chunkAt(cx + x, cz + z);
      const x0 = x < 0 ? C - ROOM : 0, x1 = x > 0 ? ROOM : C, z0 = z < 0 ? C - ROOM : 0, z1 = z > 0 ? ROOM : C;
      const toX = ROOM + x * C, toZ = ROOM + z * C;
      for (let y = 0; y < tall; y++) {
        const layer = from ? low + y - from.low : -1;       // past the world's edge: as if solid, so no cliff is drawn there
        if (from && layer >= from.tall) break;
        for (let row = z0; row < z1; row++) {
          const to = (y * SIDE + toZ + row) * SIDE + toX;
          if (layer < 0) keys.fill(STONE_KEY, to + x0, to + x1);
          else {
            const start = (layer * C + row) * C;
            for (let k = x0; k < x1; k++) keys[to + k] = from.keys[start + k];
          }
        }
      }
    }
    const { ids, data, is, thick, skip } = work;
    for (let i = 0; i < count; i += 2) {
      const a = keys[i], b = keys[i + 1];
      ids[i] = a >> 4; ids[i + 1] = b >> 4;
      data[i >> 1] = (a & 15) << 4 | (b & 15);
      is[i] = kinds[a]; is[i + 1] = kinds[b];
    }
    // What can't be seen from anywhere is not looked at again: solid blocks with solid ones all round, and leaves or ice
    // two blocks deep in a clump. That is most of a mountain or a jungle.
    skip.fill(0, 0, count); thick.fill(0, 0, count);
    for (let y = 1; y < tall - 1; y++) for (let z = 1; z < SIDE - 1; z++) for (let x = 1, i = (y * SIDE + z) * SIDE + 1; x < SIDE - 1; x++, i++) {
      const here = is[i];
      if (!here) continue;
      const a = is[i - 1], b = is[i + 1], c = is[i - SIDE], d = is[i + SIDE], e = is[i - floor], f = is[i + floor];
      if (here === 1 && a === 1 && b === 1 && c === 1 && d === 1 && e === 1 && f === 1) skip[i] = thick[i] = 1;
      else if (a && b && c && d && e && f) thick[i] = 1;
    }
    for (let y = 2; y < tall - 2; y++) for (let z = ROOM; z < ROOM + C; z++) for (let x = 0, i = (y * SIDE + z) * SIDE + ROOM; x < C; x++, i++) {
      if (thick[i] && !skip[i]) skip[i] = thick[i - 1] & thick[i + 1] & thick[i - SIDE] & thick[i + SIDE] & thick[i - floor] & thick[i + floor];
    }
    const solid = new Builder(), liquid = new Builder(), list = [];
    filler([SIDE, tall, SIDE], ids, data, tile.lookup)(solid, liquid, ROOM, ROOM, C, skip);
    for (const [builder, blend] of [[solid, false], [liquid, true]]) if (builder.quads) list.push({ ...builder.upload(), blend, quads: builder.quads });
    drawn.set(n, { at: [cx * C - ROOM, low, cz * C - ROOM], tall, list });
    if (behind.delete(n)) farAgain(Array.from({ length: C * C }, (_, i) => (cz * C + (i >> 4)) * sx + cx * C + (i & 15)));
  }
  function release(n) {
    if (drawn.has(n)) freeMeshes(drawn.get(n).list);
    drawn.delete(n);
  }

  // ---- everything farther away ----
  let step = 2;
  function colours() {                                     // a kind of block's colour from afar: its top picture, averaged
    const out = new Map(), frame = gl.createFramebuffer(), pixel = new Uint8Array(4);
    gl.bindFramebuffer(gl.FRAMEBUFFER, frame);
    for (const [at, p] of tile.lookup) {
      if (!p.layers) continue;
      gl.framebufferTextureLayer(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, textureArray, 4, p.layers[p.shape === 'cross' ? 2 : 0]);
      gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, pixel);
      const part = Math.max(pixel[3], 40) / 255;
      out.set(at, /water/.test(p.name) ? FAR_WATER : [0, 1, 2].map(k => Math.min(255, pixel[k] / part)));
    }
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    gl.deleteFramebuffer(frame);
    return out;
  }
  function farCell(x, z, place, tint, o) {                 // the columns of one cell, averaged
    let count = 0, y = 0, r = 0, g = 0, b = 0;
    for (let j = 0; j < step; j++) for (let i = 0; i < step; i++) {
      const at = (z * step + j) * sx + x * step + i, colour = far.colours.get(tops[at]);
      if (heights[at] < 0 || !colour) continue;
      y += heights[at]; r += colour[0]; g += colour[1]; b += colour[2]; count++;
    }
    place[o] = x * step + step / 2; place[o + 1] = count ? y / count : 0; place[o + 2] = z * step + step / 2;
    tint[o] = count ? r / count : 12; tint[o + 1] = count ? g / count : 14; tint[o + 2] = count ? b / count : 20;
  }
  function buildFar() {
    step = Math.max(2, sx / 1024);
    const across = sx / step, cells = across * across, place = new Int16Array(cells * 4 + 16), tint = new Uint8Array(cells * 4 + 16);
    far = { colours: colours(), across };
    for (let z = 0, o = 0; z < across; z++) for (let x = 0; x < across; x++, o += 4) farCell(x, z, place, tint, o);
    // and a floor under it all: through the last of the near water it is seen instead of the sky
    for (let i = 0; i < 4; i++) { place.set([i & 1 ? sx : 0, 0, i & 2 ? sz : 0, 0], (cells + i) * 4); tint.set([70, 88, 96, 0], (cells + i) * 4); }
    const index = new Uint32Array((across - 1) ** 2 * 6 + 6);
    index.set([cells, cells + 2, cells + 3, cells, cells + 3, cells + 1], index.length - 6);
    for (let z = 0, k = 0; z < across - 1; z++) for (let x = 0; x < across - 1; x++) {
      const a = z * across + x;
      index[k++] = a; index[k++] = a + across; index[k++] = a + across + 1; index[k++] = a; index[k++] = a + across + 1; index[k++] = a + 1;
    }
    far.vao = gl.createVertexArray(); gl.bindVertexArray(far.vao);
    const buffer = (target, data) => { const b = gl.createBuffer(); gl.bindBuffer(target, b); gl.bufferData(target, data, gl.STATIC_DRAW); return b; };
    far.place = buffer(gl.ARRAY_BUFFER, place); gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 3, gl.SHORT, false, 8, 0);
    far.tint = buffer(gl.ARRAY_BUFFER, tint); gl.enableVertexAttribArray(1); gl.vertexAttribPointer(1, 3, gl.UNSIGNED_BYTE, true, 4, 0);
    far.index = buffer(gl.ELEMENT_ARRAY_BUFFER, index);
    gl.bindVertexArray(null);
    far.count = index.length;
    near = { is: new Uint8Array(wide * wide), texture: gl.createTexture() };
    gl.bindTexture(gl.TEXTURE_2D, near.texture);
    gl.texStorage2D(gl.TEXTURE_2D, 1, gl.R8, wide, wide);
    for (const [name, value] of [[gl.TEXTURE_MIN_FILTER, gl.NEAREST], [gl.TEXTURE_MAG_FILTER, gl.NEAREST],
                                 [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, name, value);
  }
  function tellNear() {                                    // where the far surface makes way
    near.is.fill(0);
    for (const [n, one] of drawn) if (!one.blank) near.is[n] = 255;
    gl.bindTexture(gl.TEXTURE_2D, near.texture);
    gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1);
    gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, 0, wide, wide, gl.RED, gl.UNSIGNED_BYTE, near.is);
    gl.pixelStorei(gl.UNPACK_ALIGNMENT, 4);
    dirty = true;
  }
  const flatPlants = /^(tallgrass|deadbush|yellow_flower|red_flower|double_plant|snow_layer|brown_mushroom|red_mushroom|sapling)$/;
  function farAgain(columns) {                             // the far surface after a change there: numbers of columns
    const cells = new Set(), place = new Int16Array(4), tint = new Uint8Array(4);
    for (const at of columns) {
      const x = at % sx, z = Math.floor(at / sx), chunk = chunkAt(x >> 4, z >> 4);
      if (!chunk) continue;
      let y = chunk.low + chunk.tall - 1, block = 0;
      for (; y >= chunk.low; y--) if ((block = blockAt(x, y, z)) && !flatPlants.test(tile.lookup.get(block)?.name || '')) break;
      heights[at] = y + 1; tops[at] = y < chunk.low ? STONE_KEY : block;
      if (!far.colours.has(tops[at]) && tile.lookup.get(tops[at])?.layers) far.colours = colours();
      cells.add(Math.floor(z / step) * far.across + Math.floor(x / step));
    }
    for (const cell of cells) {
      farCell(cell % far.across, Math.floor(cell / far.across), place, tint, 0);
      gl.bindBuffer(gl.ARRAY_BUFFER, far.place); gl.bufferSubData(gl.ARRAY_BUFFER, cell * 8, place);
      gl.bindBuffer(gl.ARRAY_BUFFER, far.tint); gl.bufferSubData(gl.ARRAY_BUFFER, cell * 4, tint);
    }
  }

  // ---- keeping up with the view ----
  const layersNow = () => new Map([...tile.lookup].map(([at, p]) => [at, [p.layers, p.flame, p.pages, p.spray].join('|')]));
  const middle = () => building ? player.pos : camera.target;
  function plan() {
    const [x, , z] = middle(), cx = Math.floor(x / C), cz = Math.floor(z / C), r = self.detail, now = `${cx},${cz},${r}`;
    if (now === planned) return;
    planned = now;
    const away = n => ((n % wide) - cx) ** 2 + (Math.floor(n / wide) - cz) ** 2;
    wanted = [];
    for (let dz = -r; dz <= r; dz++) for (let dx = -r; dx <= r; dx++) {
      if (dx * dx + dz * dz <= r * r && within(cx + dx, cz + dz) && !drawn.has(number(cx + dx, cz + dz))) wanted.push(number(cx + dx, cz + dz));
    }
    wanted.sort((a, b) => away(a) - away(b));
    let gone = false;
    for (const n of drawn.keys()) if (away(n) > (r + 1.5) ** 2) { release(n); gone = true; }
    if (gone) tellNear();
    for (const n of chunks.keys()) if (away(n) > (r + 6) ** 2) chunks.delete(n);
    for (const n of areas.keys()) {
      const dx = (n % (wide / PER_AREA) + 0.5) * PER_AREA - cx, dz = (Math.floor(n / (wide / PER_AREA)) + 0.5) * PER_AREA - cz;
      if (areas.get(n) && Math.max(Math.abs(dx), Math.abs(dz)) > r + 2.5 * PER_AREA) areas.delete(n);
    }
    try { localStorage.setItem(`world:${key}`, JSON.stringify([...middle().map(Math.round), camera.yaw])); } catch { /* not kept */ }
  }
  const ready = n => {                                     // is a chunk there with its neighbours? If not, they are asked for
    let all = true, coming = [...areas.values()].filter(area => area === null).length;
    const cx = n % wide, cz = Math.floor(n / wide);
    for (const [x, z] of [[-1, -1], [1, -1], [-1, 1], [1, 1]]) {
      if (!within(cx + x, cz + z)) continue;
      const area = areaOf(cx + x, cz + z);
      if (areas.get(area)) continue;
      all = false;
      if (!areas.has(area) && coming < 4) { coming++; ask(area); }
    }
    return all;
  };

  const self = {
    key, info, detail: DETAIL[2],
    get waiting() { return wanted.length; },
    get counts() { return { drawn: drawn.size, chunks: chunks.size, areas: areas.size, faces: [...drawn.values()].reduce((sum, one) => sum + one.list.reduce((s, m) => s + m.quads, 0), 0), visible: visible.length }; },
    ids: new Proxy({}, { get: (_, i) => blockOf(+i) >> 4 }),
    data: new Proxy({}, { get: (_, half) => (blockOf(2 * half) & 15) << 4 | (blockOf(2 * half + 1) & 15) }),
    has: (x, z) => !!chunkAt(Math.floor(x / C), Math.floor(z / C)),
    waits: ([x, , z]) => chunkAt(Math.floor(x / C), Math.floor(z / C)) === undefined,
    where: ([x, y, z]) => [x, y, z].map((v, k) => Math.floor(v) + info.corner[k]),          // as Minecraft counts
    // The top of the ground under the middle of the view, for going there when its blocks aren't loaded yet.
    ground() {
      const [x, , z] = camera.target.map(Math.floor);
      return x >= 0 && z >= 0 && x < sx && z < sz && heights[z * sx + x] > 0 ? { x, y: heights[z * sx + x] - 1, z } : null;
    },
    begin(edited) {
      for (const [place, [id, data]] of Object.entries(edited)) {
        const [x, y, z] = place.split(',').map((v, k) => v - info.corner[k]);
        if (x < 0 || y < 0 || z < 0 || x >= sx || y >= sy || z >= sz) continue;             // of a larger part of the world
        note(x, y, z, id * 16 + data);
        tile.edited[`${x},${y},${z}`] = [id, data];
        behind.add(number(x >> 4, z >> 4));
        const at = z * sx + x;
        if (id && y + 1 > heights[at]) { heights[at] = y + 1; tops[at] = id * 16 + data; }
      }
      textures = textureArray;
      pictures = layersNow();
      buildFar();
      tellNear();
    },

    // Called for every frame: a few milliseconds of what is still to be drawn, the nearest first.
    keepUp(most = 8) {
      if (loading) return;
      if (textures !== textureArray) {                     // more pictures were loaded
        const now = layersNow();
        textures = textureArray;
        if ([...pictures].some(([at, before]) => now.get(at) !== before)) {      // in another order: all of it anew
          for (const n of [...drawn.keys()]) release(n);
          planned = '';
        }
        pictures = now;
        far.colours = colours();
      }
      if (unknownBlocks.size && !learning) {               // met while drawing, not known yet
        learning = true;
        learnBlocks().then(more => { if (more) { for (const n of [...drawn.keys()]) release(n); planned = ''; } }).finally(() => { learning = false; });
      }
      plan();
      if (!wanted.length) return;
      const until = performance.now() + most, later = [];
      let made = 0, n = 0;
      for (; n < wanted.length && (performance.now() < until || !made); n++) {
        if (drawn.has(wanted[n])) continue;
        if (!ready(wanted[n])) { later.push(wanted[n]); if (later.length > 60) { n++; break; } continue; }
        build(wanted[n]);
        made++;
      }
      wanted = [...later, ...wanted.slice(n)];
      if (made) tellNear();
    },

    // Make a block change or take it back: the same as applyCells for a tile (blocks.js).
    apply(cells, back) {
      const again = new Set(), columns = new Set(), sent = [];
      for (const c of cells) {
        const [x, y, z] = c.key.split(',').map(Number), [id, value] = back ? c.before : c.after, entry = back ? c.had : c.after;
        const n = number(x >> 4, z >> 4), chunk = chunkAt(x >> 4, z >> 4), block = id * 16 + value;
        if (entry) { tile.edited[c.key] = entry; note(x, y, z, block); } else { delete tile.edited[c.key]; mine.get(n)?.delete(c.key); }
        sent.push([x + info.corner[0], y + info.corner[1], z + info.corner[2], ...(entry || [])]);
        if (chunk) {
          put(chunk, x, y, z, block);
          columns.add(z * sx + x);
          behind.delete(n);
          round(x >> 4, z >> 4, (beside, cx, cz) => {       // what is dug out shows the neighbours' blocks too
            const other = chunkAt(cx, cz);
            if (other && other.low > y - 1 && grow(other, y - 1, 0)) again.add(beside);
          });
        }
        if (!chunk) behind.add(n);
        for (const dz of [-ROOM, 0, ROOM]) for (const dx of [-ROOM, 0, ROOM]) {
          const cx = (x + dx) >> 4, cz = (z + dz) >> 4;
          if (within(cx, cz)) again.add(number(cx, cz));
        }
      }
      for (const n of again) if (drawn.has(n)) build(n);
      farAgain(columns);
      tellNear();
      save(sent);
      showPicked();
      showChanged();
    },
    // Everything back to what the world has: opened anew after that, as most of it isn't loaded.
    async reset() {
      const all = Object.keys(tile.edited).map(key => self.where(key.split(',').map(Number)));
      if (loading || !all.length) return;
      if (!confirm(`Undo all ${all.length.toLocaleString()} block changes in ${info.name}? This can't be taken back.`)) return;
      await saving;
      try { await request('/api/world/blocks', { key, blocks: all }); await openWorld(...opened); } catch (error) {
        status(`Could not undo the blocks: ${error.message}`, undefined, true);
      }
    },
    // The blocks of a change that can be made: those in chunks that are here.
    reachable(list) {
      const some = list.filter(({ cell }) => self.has(cell[0], cell[2]));
      if (some.length < list.length) toast(some.length ? 'Some of it was too far away' : 'That part of the world isn\'t loaded', true);
      return some;
    },

    drawFar(m, cut) {
      view = m;
      visible = [...drawn.values()].filter(one => one.list.length && inView(one));
      gl.useProgram(farShader);
      gl.uniformMatrix4fv(gl.getUniformLocation(farShader, 'matrix'), false, m);
      gl.uniform2f(gl.getUniformLocation(farShader, 'size'), sx, sz);
      gl.uniform1i(gl.getUniformLocation(farShader, 'near'), 0);
      gl.uniform1f(gl.getUniformLocation(farShader, 'cut'), cut);
      gl.activeTexture(gl.TEXTURE0);
      gl.bindTexture(gl.TEXTURE_2D, near.texture);
      gl.bindVertexArray(far.vao);
      gl.drawElements(gl.TRIANGLES, far.count, gl.UNSIGNED_INT, 0);
    },
    draw(blend, slide) {
      for (const one of visible) for (const mesh of one.list) if (mesh.blend === blend) {
        gl.uniform3fv(slide, one.at);
        gl.bindVertexArray(mesh.vao);
        gl.drawElements(gl.TRIANGLES, mesh.count, gl.UNSIGNED_INT, 0);
      }
    },
    drop() {
      for (const n of [...drawn.keys()]) release(n);
      if (far) { gl.deleteVertexArray(far.vao); for (const b of [far.place, far.tint, far.index]) gl.deleteBuffer(b); gl.deleteTexture(near.texture); }
      chunks.clear(); areas.clear(); wanted = [];
      far = near = null;
    },
  };

  function note(x, y, z, block) {
    const n = number(x >> 4, z >> 4);
    if (!mine.has(n)) mine.set(n, new Map());
    mine.get(n).set(`${x},${y},${z}`, [x, y, z, block]);
    deepest.set(n, Math.min(y, deepest.get(n) ?? Infinity));
  }
  function inView({ at, tall }) {                          // false once all its corners are past one side of the picture
    const past = [0, 0, 0, 0, 0];
    for (let i = 0; i < 8; i++) {
      const p = [at[0] + (i & 1 ? SIDE : 0), at[1] + (i & 2 ? tall : 0), at[2] + (i & 4 ? SIDE : 0)];
      const [x, y, , w] = [0, 1, 2, 3].map(k => view[k] * p[0] + view[4 + k] * p[1] + view[8 + k] * p[2] + view[12 + k]);
      past[0] += x < -w; past[1] += x > w; past[2] += y < -w; past[3] += y > w; past[4] += w < 0;
    }
    return !past.includes(8);
  }

  // Changes are sent as they are made, those that pile up meanwhile together. What could not be saved goes along with the next.
  let unsent = [];
  function save(list) {
    const waits = unsent.length;
    unsent = unsent.concat(list);
    if (waits) return;
    saving = saving.then(async () => {
      const going = unsent;
      unsent = [];
      try { await request('/api/world/blocks', { key, blocks: going }); } catch (error) {
        unsent = going.concat(unsent);
        status(`Could not save the blocks: ${error.message}`, undefined, true);
        const again = unsent;
        unsent = [];
        setTimeout(() => save(again), 3000);
      }
    });
  }
  return self;
}

// ---- opening and leaving one ------------------------------------------------
async function openWorld(folder, across, middle, tell) {
  if (loading) return;
  await saving;
  loading = true;
  try {
    const { key, problem } = await request('/api/world/open', { folder, across, middle });
    if (problem) throw new Error(say(problem));
    for (;;) {
      const now = await getJson(`/api/world/progress?key=${key}`);
      if (now.problem) throw new Error(now.problem);
      if (now.ready) break;
      tell(now.of ? `Preparing the world… ${Math.floor(now.done / now.of * 100)}%` : 'Preparing the world…', now.of ? now.done / now.of : 0);
      await new Promise(done => setTimeout(done, 250));
    }
    tell('Opening it…', 1);
    const [info, above] = await Promise.all([getJson(`/api/world/start?key=${key}`), unpacked(`/api/world/top?key=${key}`)]);
    await loadTextures(info.palette, info.stock);
    if (building) leaveBuild();
    around?.drop();
    around = null;
    $('wholeMap').value = '';
    closeWorld();
    const world = wholeWorld(key, info, above, [folder, across, middle, tell]);
    letGo();
    picked = ghost = carrying = null;
    past = []; future = []; givenUp.clear(); unknownBlocks.clear();
    tile = { world, id: info.name, group: '', name: info.name, size: info.size, pack: info.pack, palette: info.palette, stock: info.stock,
             lookup: new Map(info.palette.map(p => [p.id * 16 + p.data, p])), ids: world.ids, data: world.data, baseIds: world.ids, baseData: world.data,
             owner: new Map(), edited: {}, moved: {}, copies: {}, movable: {}, pieces: {}, prefabs: [], regions: [], doors: [], models: [],
             animations: {}, particles: {}, problems: [], mobs: [], chests: [], travels: {}, marks: info.marks };
    chosenMark = -1; markGone = null;
    if (editing) $('editMode').click();
    if (meshed) for (const pair of meshed.chunks.values()) freeMeshes(pair.filter(Boolean));
    meshed = null; meshes = [];
    world.begin(info.edited);
    await buildModels();
    buildOutlines();
    buildPrefabPanel();
    document.body.classList.add('world');
    world.lit = $('lit').checked;
    $('lit').checked = false;
    $('lit').disabled = $('night').disabled = true;
    $('cut').max = info.size[1];                // first, or the value is held to the last map's
    $('cut').value = $('cutValue').textContent = info.size[1];
    catalogueFor = null;
    $('info').style.display = 'none';
    $('worldTool').hidden = false;
    $('worldName').textContent = info.name;
    $('markTool').hidden = !info.missions;           // only the Open World mod reads them
    drawMarks();
    showDetail(+localStorage.getItem('worldDetail') || DETAIL[2]);
    let last = null;
    try { last = JSON.parse(localStorage.getItem(`world:${key}`)); } catch { /* start in the middle */ }
    if (!last || last[0] < 0 || last[2] < 0 || last[0] >= info.size[0] || last[2] >= info.size[2]) last = [info.size[0] / 2, 0, info.size[2] / 2, camera.yaw];
    Object.assign(camera, { target: last.slice(0, 3), yaw: last[3], pitch: 0.6, distance: 160 });
    const ground = world.ground();
    if (ground) camera.target[1] = ground.y + 1;
    showList();
    showPicked();
    showChanged();
    dirty = true;
    const blocks = Object.keys(tile.edited).length;
    status(`${info.name} · ${info.size[0]} × ${info.size[2]} blocks${blocks ? ` · ${blocks.toLocaleString()} blocks changed` : ''}`);
    return info;
  } finally { loading = false; }
}

// Before another map takes the view.
function closeWorld() {
  const world = tile?.world;
  if (!world) return;
  world.drop();
  document.body.classList.remove('world');
  $('worldTool').hidden = true;
  $('lit').disabled = $('night').disabled = !post;
  $('lit').checked = world.lit;
}

function showChanged() {
  const count = Object.keys(tile.edited).length;
  $('worldChanged').textContent = count ? `${count.toLocaleString()} blocks changed` : 'No changes yet';
}
function showDetail(chunks) {
  const now = Math.max(DETAIL[0], Math.min(DETAIL[1], chunks));
  $('worldDetail').value = now;
  $('worldDetailValue').textContent = now * C;
  if (tile?.world) tile.world.detail = now;
}
[$('worldDetail').min, $('worldDetail').max] = DETAIL;
$('worldDetail').oninput = () => { localStorage.setItem('worldDetail', $('worldDetail').value); showDetail(+$('worldDetail').value); };
$('worldGo').onclick = () => {
  const { world, size } = tile, at = [$('worldX'), $('worldZ')].map((box, k) => Math.round(+box.value) - world.info.corner[k * 2]);
  if (at.some((v, k) => !(v >= 0 && v < size[k * 2]))) {
    const last = size.map((v, k) => v + world.info.corner[k] - 1);
    return status(`X can be ${world.info.corner[0]} to ${last[0]}, Z ${world.info.corner[2]} to ${last[2]}.`, undefined, true);
  }
  camera.target = [at[0] + 0.5, camera.target[1], at[1] + 0.5];
  const ground = world.ground();
  if (ground) camera.target[1] = ground.y + 1;
  dirty = true;
};

// ---- choosing one -----------------------------------------------------------
function worldNote(text, bad) {
  $('worldNote').textContent = text;
  $('worldNote').style.color = bad ? '#ff8f8f' : '';
}
const chosenWorld = () => mcWorlds[Number($('worldPick').value)];
function listWorlds(chosen) {
  mcOptions('worldPick', [['', 'Choose…'], ['folder', 'World in another folder…'], ...mcWorlds.map((world, i) => [i, mcLabel(world), world.problem])]);
  $('worldPick').value = chosen;
  $('worldPick').onchange();
}
$('worldPick').onchange = () => {
  $('worldFolderRow').hidden = $('worldPick').value !== 'folder';
  const world = chosenWorld();
  let kept = {};
  try { kept = JSON.parse(localStorage.getItem('worlds')) || {}; } catch { /* the usual */ }
  const { across = 2048, middle = [0, 0] } = world && kept[world.folder] || {};
  $('worldAcross').value = across;
  [$('worldMidX').value, $('worldMidZ').value] = middle;
  worldNote('');
};
$('wholeWorld').onclick = async () => {
  held.clear();
  $('worldBox').showModal();
  if (loading) return;
  worldNote('Looking for worlds…');
  try {
    await findWorlds();
    const last = localStorage.getItem('lastWorld'), at = mcWorlds.findIndex(world => world.folder === last && !world.problem);
    listWorlds(at >= 0 ? at : '');
    if (!mcWorlds.length) worldNote('No worlds found. Choose another folder.');
  } catch (error) { worldNote(error.message, true); }
};
$('worldClose').onclick = () => $('worldBox').close();
$('worldFolder').onchange = async () => {
  try {
    const problem = await findWorld($('worldFolder').value);
    if (problem) return worldNote(problem, true);
    listWorlds('0');
  } catch (error) { worldNote(error.message, true); }
};
$('worldOpen').onclick = async () => {
  const world = chosenWorld(), across = +$('worldAcross').value, middle = [+$('worldMidX').value || 0, +$('worldMidZ').value || 0];
  if (!world) return worldNote('Choose a world first.', true);
  if (loading) return worldNote('Wait until the map that is opening is there.', true);
  $('worldOpen').disabled = true;
  try {
    await openWorld(world.folder, across, middle, (text, part) => { worldNote(text); status(text, part); });
    let kept = {};
    try { kept = JSON.parse(localStorage.getItem('worlds')) || {}; } catch { /* the usual */ }
    localStorage.setItem('worlds', JSON.stringify({ ...kept, [world.folder]: { across, middle } }));
    localStorage.setItem('lastWorld', world.folder);
    $('worldBox').close();
  } catch (error) {
    worldNote(error.message, true);
    status(`Could not open the world: ${error.message}`, undefined, true);
  } finally { $('worldOpen').disabled = false; }
};
