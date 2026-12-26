'use strict';
// Even scatter: random spots that are never close together, for Block Groups in a selection and for the mobs of a region.
// Loaded after select.js and regions.js.

// As many of these [x, z] as fit with at least `apart` between them. Every one left out is closer than that to one taken, so
// there are no clumps and no large holes either.
function spread(spots, apart, random = Math.random) {
  const taken = [], squares = new Map(), square = v => Math.floor(v / apart);
  const mixed = spots.slice();
  for (let i = mixed.length - 1; i > 0; i--) { const k = Math.floor(random() * (i + 1)); [mixed[i], mixed[k]] = [mixed[k], mixed[i]]; }
  for (const spot of mixed) {
    const [a, b] = [square(spot[0]), square(spot[1])];
    let free = true;
    for (let i = a - 1; free && i <= a + 1; i++) for (let k = b - 1; free && k <= b + 1; k++) {
      free = !(squares.get(`${i},${k}`) || []).some(([x, z]) => Math.hypot(x - spot[0], z - spot[1]) < apart);
    }
    if (!free) continue;
    taken.push(spot);
    const key = `${a},${b}`;
    squares.has(key) ? squares.get(key).push(spot) : squares.set(key, [spot]);
  }
  return taken;
}

// So many of them, as far apart as they get at random.
function spreadCount(spots, count, random = Math.random) {
  let low = 1, high = 1;
  if (spots.length <= count) return spots.slice();
  while (high < 512 && spread(spots, high * 2, random).length >= count) high *= 2;
  low = high; high *= 2;
  let best = spread(spots, low, random);
  for (let n = 0; n < 8; n++) {
    const middle = (low + high) / 2, tried = spread(spots, middle, random);
    if (tried.length >= count) { best = tried; low = middle; } else high = middle;
  }
  return best.slice(0, count);
}

const standsOn = cell => { const info = infoAt(cell); return !!info && !['cross', 'liquid', 'rail', 'torch', 'carpet'].includes(info.shape); };
// The free cell on the ground of a column, looking down from `top` to `bottom`; null without one.
function groundAt(x, z, top, bottom) {
  for (let y = top; y >= bottom; y--) if (y > 0 && standsOn([x, y - 1, z])) return isFree([x, y, z]) && !standsOn([x, y, z]) ? y : null;
  return null;
}

async function scatterPrefab(name) {
  const box = workable();
  if (!box || loading) return;
  const saved = await request('/api/myprefabs/load', { name });
  const ways = [{ size: saved.size, ids: Uint16Array.from(saved.ids), data: Uint8Array.from(saved.data) }];
  while (ways.length < 4) ways.push(await turnedBox(ways.at(-1)));
  const apart = Math.max(1, +$('scatterApart').value || 8);
  const [x0, y0, z0] = box.low, [w, h, d] = box.size;
  const spots = [], ground = new Map();
  for (let z = z0; z < z0 + d; z++) for (let x = x0; x < x0 + w; x++) {
    const y = groundAt(x, z, Math.min(tile.size[1] - 1, y0 + h), y0);
    if (y !== null) { ground.set(`${x},${z}`, y); spots.push([x, z]); }
  }
  // what a spot would get, or null if it doesn't fit there: its lowest blocks need ground under them, all others free air
  const fits = ([x, z], way) => {
    const { size, ids, data } = way, y = ground.get(`${x},${z}`), list = [];
    const at = [x - (size[0] >> 1), y, z - (size[2] >> 1)];
    for (let n = 0; n < ids.length; n++) {
      if (!ids[n]) continue;
      const cell = [at[0] + n % size[0], at[1] + Math.floor(n / (size[0] * size[2])), at[2] + Math.floor(n / size[0]) % size[2]];
      if (!inside(cell) || !isFree(cell) || (cell[1] === y && !standsOn([cell[0], y - 1, cell[2]]))) return null;
      list.push({ cell, id: ids[n], data: data[n] });
    }
    return list;
  };
  const good = spots.filter(spot => fits(spot, ways[0]) || fits(spot, ways[1]));
  const list = [], used = new Set();
  let count = 0;
  for (const spot of spread(good, apart)) {
    const turns = [0, 1, 2, 3].sort(() => Math.random() - 0.5);
    const placed = turns.map(k => fits(spot, ways[k])).find(blocks => blocks && !blocks.some(({ cell }) => used.has(cell.join())));
    if (!placed) continue;
    for (const block of placed) used.add(block.cell.join());
    list.push(...placed);
    count++;
  }
  if (!list.length) return toast(`"${name}" fits nowhere in the selection`);
  await editCells(list);
  toast(`Placed ${count} of "${name}", at least ${apart} apart`);
  return count;
}

// "Mobs standing here": a small region of its own for every mob, evenly spread over the area.
function spreadMobs(region) {
  const mobs = region.mobs.flatMap(({ type, count }) => Array(count).fill(type));
  const [x0, y0, z0] = region.pos, [w, h, d] = region.size, spots = [], ground = new Map();
  for (let z = z0; z < z0 + d; z++) for (let x = x0; x < x0 + w; x++) {
    const y = groundAt(x, z, Math.min(tile.size[1] - 1, y0 + h), Math.max(0, y0 - 1));
    if (y !== null) { spots.push([x, z]); ground.set(`${x},${z}`, y); }
  }
  if (myRegions.length - 1 + mobs.length > MOST_REGIONS) return status(`Too many: a map can have ${MOST_REGIONS} regions at most.`, undefined, true);
  const places = spreadCount(spots, mobs.length);
  if (places.length < mobs.length) return status('There is no room for that many. Make the area larger first.', undefined, true);
  for (let i = mobs.length - 1; i > 0; i--) { const k = Math.floor(Math.random() * (i + 1)); [mobs[i], mobs[k]] = [mobs[k], mobs[i]]; }
  myRegions.splice(myRegions.indexOf(region), 1, ...places.map(([x, z], n) =>
    ({ kind: 'mobs', pos: [x, ground.get(`${x},${z}`), z], size: [1, 1, 1], mobs: [{ type: mobs[n], count: 1 }] })));
  chosenRegion = -1;
  keepRegions();
  drawRegions();
  showRegionBoxes();
}
