// ---- regions made for a map of your own -----------------------------------
// [kind, what it's called, what it does, its outline's colour, the heading it is listed under]
const REGION_KINDS = [
  ['', 'Choose a type…', 'Does nothing until you choose a type.', [1, 1, 1]],
  ['start', 'Player start', 'Players appear here. Every map needs one.', [0.35, 0.7, 1], 'Start and end'],
  ['door', 'Exit door', 'The way out, in the opening of a wall. Every map needs one.', [0, 0.9, 1], 'Start and end'],
  ['finish', 'End point', 'Reaching it finishes the map. Always the last objective.', [0.3, 1, 0.4], 'Start and end'],
  ['exitgate', 'Exit gate', 'Players open it to finish the map. Always the last objective.', [0.5, 1, 0.2], 'Start and end'],
  ['checkpoint', 'Checkpoint', 'Players come back here after falling or dying.', [0.7, 0.5, 1], 'Start and end'],
  ['mobs', 'Mobs standing here', 'Here from the start.', [1, 0.3, 0.3], 'Mobs'],
  ['fight', 'Fight', 'An objective: beat these mobs.', [1, 0.5, 0.1], 'Mobs'],
  ['ambush', 'Ambush', 'These mobs appear the first time a player steps in. Players can\'t see the area.', [1, 0.2, 0.6], 'Mobs'],
  ['gate', 'Gate', 'Shut until something with the same letter opens it.', [0.95, 0.75, 0.4], 'Gates and keys'],
  ['lever', 'Lever or button', 'An objective: use it. Opens the gates with its letter.', [0.6, 0.85, 1], 'Gates and keys'],
  ['beacon', 'Beacon', 'An objective: light it. Opens the gates with its letter.', [0.3, 1, 1], 'Gates and keys'],
  ['key', 'Key', 'The key appears here. It opens the locked gate with its letter.', [1, 0.9, 0.2], 'Gates and keys'],
  ['lock', 'Locked gate', 'An objective: bring it the key with its letter.', [0.95, 0.7, 0.1], 'Gates and keys'],
  ['reward', 'Reward chest', 'Appears here when the ambush with its letter is beaten.', [1, 0.8, 0.3], 'Areas'],
  ['loot', 'Loot', 'The game picks what appears, often pots with emeralds.', [0.2, 0.9, 0.5], 'Areas'],
  ['death', 'Death zone', 'Entering counts as falling out of the map.', [0.8, 0.1, 0.1], 'Areas'],
  ['freeze', 'Freezing water', 'The floor under this area becomes water. Falling in freezes a player and counts as falling out of the map.', [0.6, 0.8, 1], 'Areas'],
  ['wall', 'Invisible wall', 'Blocks players, as high as the area is.', [0.7, 0.7, 0.7], 'Areas'],
];
const MOST_REGIONS = 200, MOST_MOBS = 12;                                  // myregions.py clean() drops any more
const LETTERS = 'ABCDEFGH', OPENERS = ['fight', 'ambush', 'lever', 'beacon'];
const WITH_LINK = [...OPENERS, 'gate', 'key', 'lock', 'reward'], WITH_MOBS = ['mobs', 'fight', 'ambush'];
const ONE_BLOCK = ['lever', 'beacon', 'key', 'reward'];                    // these stand on one block, so there is nothing to resize
const FIRST_SIZE = { gate: [5, 3, 1], lock: [9, 3, 1], exitgate: [3, 3, 1], ambush: [5, 1, 5],
                     freeze: [5, 1, 5], wall: [5, 4, 1] };   // for a region still one block big
let regionLooks = {};                   // {kind: [{ key, name, asset or widths, runs, color }]}, from the server
let mobBursts = [];                     // what an ambush can show as it starts: [{ key, name }], from the server
let undoStack = [], redoStack = [], lastSnap = null, regionClipboard = null;
let myRegions = [], regionsFor = null, chosenRegion = -1, mobNames = [], regionSaves = Promise.resolve(), regionEdit = 0;
let regionsRead = false;                // whether myRegions holds what the map's file does

const ownMap = () => !!tile?.group.startsWith('my_');
// While a map opens, myRegions is still the last map's, and then empty until its own are read. Nothing may be made or
// saved then, or it would take the place of the regions in the map's file.
function regionsReady() {
  if (!ownMap()) return false;
  if (regionsRead && regionsFor === tile) return true;
  status('This map\'s regions aren\'t loaded yet. Try again in a moment, or open the map again.');
  return false;
}
const regionKind = kind => REGION_KINDS.find(entry => entry[0] === kind);
const regionLabel = (region, i) =>
  `${i + 1}. ${region.kind ? regionKind(region.kind)[1] : 'new region'}${region.link && WITH_LINK.includes(region.kind) ? ` ${region.link}` : ''}`;

// ---- gates, keys and what opens them ---------------------------------------
const runsAlong = region => region.size[0] >= region.size[2] ? 'x' : 'z';
const wideOf = region => Math.max(region.size[0], region.size[2]);
// The look a region has. Locked gates and exit gates each fit openings that run one way; one that doesn't fit gives
// its place to the first that does, of the same colour. myregions.py look_of() does the same.
// Gates with one letter open together, and all have the look of the first.
function lookOf(region) {
  const all = regionLooks[region.kind];
  if (!all) return null;
  if (region.kind === 'gate') region = linked(region.link, 'gate')[0] || region;
  const look = all.find(l => l.key === region.look) || all[0];
  const runs = (runsAlong(region) === 'x') !== !!region.turn ? 'x' : 'z';
  return !look.runs || look.runs === runs ? look : all.find(l => l.runs === runs && l.color === look.color) || look;
}
// The width a gate is built in: its opening's, or the next one up its style has (else its widest). myregions.py fitted().
const builtWide = (region, look) => {
  const have = Object.keys(look.widths).map(Number).sort((a, b) => a - b), wide = wideOf(region);
  return have.find(one => one >= wide) || have.at(-1);
};
const linked = (letter, ...kinds) => myRegions.filter(r => letter && r.link === letter && kinds.includes(r.kind));
const trapped = letter => linked(letter, 'gate').some(gate => gate.trap);      // open until the ambush starts
// What opens the gates with a letter: the last objective that has it, else the ambush players walk into.
function openerOf(letter) {
  if (!letter) return [];
  const steps = objectiveSteps().map(step => step.map(i => myRegions[i]));
  return steps.filter(([first]) => first.kind !== 'lock' && first.link === letter).at(-1) || walkedInto(letter).slice(-1);
}
// The ambushes with a letter that start when a player steps in. Only the last one made opens the gate or leaves the chest.
const walkedInto = letter => linked(letter, 'ambush').filter(r => !r.after && r.mobs.length);
// The one ambush in a map that can show an effect. myregions.py _shown() does the same.
function shownAmbush() {
  const fights = myRegions.filter(r => r.kind === 'ambush' && r.mobs.length);
  return fights.find(r => r.after) || fights.find(r => r.burst);
}
const freeLetter = kind => [...LETTERS].find(letter => !linked(letter, kind).length) || 'A';
const either = numbers => numbers.length > 1 ? `${numbers.slice(0, -1).join(', ')} or ${numbers.at(-1)}` : `${numbers[0]}`;

// What is still missing for a region to work, or what it is tied to: [text, true when something is wrong].
function regionHint(region) {
  const names = list => list.map(r => regionLabel(r, myRegions.indexOf(r))).join(', ');
  const letter = region.link, wide = wideOf(region);
  if (region.kind === 'start') {
    const first = myRegions.find(r => r.kind === 'start');
    if (first !== region) return [`Not used. Players start at ${names([first])}. Delete one of them.`, true];
  }
  if (region.kind === 'gate') {
    const look = lookOf(region);
    if (look && !look.widths[wide]) return [`This opening is ${wide} wide, and this style comes ${either(Object.keys(look.widths))} wide. It gets the ${builtWide(region, look)} wide one.`, true];
    if (look && !look.mixes && linked(letter, 'gate').some(other => wideOf(other) !== wide)) {
      return ['Gates that open together in this style must be equally wide.', true];
    }
    if (!letter) return ['Choose a letter, then give the same one to a lever, beacon, fight or ambush.', true];
    const by = openerOf(letter);
    if (by.length && by[0].kind === 'ambush' && trapped(letter) && look && !look.shuts) return ['This style can\'t shut, so it stays open during the ambush. Choose another style.', true];
    if (by.length && by[0].kind !== 'ambush') return [`Opened by: ${names(by)}`, false];
    if (by.length) return trapped(letter) ? ['Open until the ambush starts, then shut until it is beaten.', false]
      : [`Shut until the ambush is beaten.${by[0].after ? '' : ' Put the ambush where players can reach it.'}`, false];
    return [`Nothing opens it yet. Give a lever, beacon, fight or ambush the letter ${letter}.`, true];
  }
  const endings = region.kind === 'finish' || region.kind === 'exitgate' ? endingSteps().length : 0;
  const both = endings > 1 ? `Players have to do ${endings === 2 ? 'both' : `all ${endings}`} final objectives, in order.` : '';
  if (region.kind === 'finish') return [both, false];
  if (region.kind === 'lock' || region.kind === 'exitgate') {
    const want = region.kind === 'lock' ? 9 : 3;
    if (wide !== want) return [`It is always ${want} blocks wide. This opening is ${wide}.`, true];
    if (region.kind === 'exitgate') return [both, false];
    const keys = linked(letter, 'key');
    return keys.length ? [keys.length > 1 ? `One key, at a random one of these: ${names(keys)}` : `Key: ${names(keys)}`, false]
      : [letter ? `No key yet. Add a Key region with the letter ${letter}.` : 'Choose a letter, then give a Key region the same one.', true];
  }
  if (region.kind === 'key') {
    const locks = linked(letter, 'lock');
    return locks.length ? [`Opens: ${names(locks)}${linked(letter, 'key').length > 1 ? '. The key appears at a random one of its places.' : ''}`, false]
      : [letter ? `Nothing to open yet. Add a Locked gate with the letter ${letter}.` : 'Choose the letter of its locked gate.', true];
  }
  if (region.kind === 'reward') {
    const all = linked(letter, 'ambush'), from = all.filter(ambush => !ambush.after);
    if (!all.length) return [letter ? `No ambush has the letter ${letter} yet.` : 'Choose the letter of its ambush.', true];
    if (!from.length) return ['Its ambush has to start when a player steps in.', true];
    if (linked(letter, 'reward')[0] !== region) return ['An ambush leaves one chest. This one won\'t appear.', true];
    return [`From: ${names(from.slice(-1))}`, false];
  }
  if (region.kind === 'ambush' && region.after && objectiveSteps()[0]?.includes(myRegions.indexOf(region))) {
    return ['No objective comes before it, so it starts with the map. Add a button or a fight before it.', true];
  }
  if (WITH_MOBS.includes(region.kind) && !region.mobs.length) return ['Add a mob. Without one, this region is left out.', true];
  const last = walkedInto(letter).at(-1);
  if (region.kind === 'ambush' && !region.after && last && last !== region && linked(letter, 'gate', 'reward').length) {
    return [`Only one ambush can use the letter ${letter}, and ${names([last])} does. Choose another letter, or none.`, true];
  }
  if (region.kind === 'ambush' && region.burst && region.mobs.length && shownAmbush() !== region) {
    return [`Its effect won't show. A map has one spot for it, and ${names([shownAmbush()])} has that spot.`, true];
  }
  if (OPENERS.includes(region.kind) && letter) {
    const gates = linked(letter, 'gate'), chests = region.kind === 'ambush' ? linked(letter, 'reward') : [];
    const opens = openerOf(letter);
    if (gates.length && opens.length && !opens.includes(region)) return [`Gate ${letter} opens with ${names(opens)} instead.`, false];
    if (gates.length) return [`Opens: ${names(gates)}`, false];
    if (chests.length && region.after) return ['It leaves no chest. For one, it has to start when a player steps in.', true];
    if (chests.length) return [`Leaves: ${names(chests.slice(0, 1))}`, false];
    return [`No gate ${region.kind === 'ambush' ? 'or reward chest ' : ''}has the letter ${letter} yet.`, true];
  }
  return ['', false];
}

// The objectives in the order players get them, each as the numbers of its regions. myregions.py _steps() does the same.
function objectiveSteps() {
  const steps = [], together = {};
  myRegions.forEach((region, i) => {
    const switches = region.kind === 'lever' || region.kind === 'beacon';
    if (switches && region.link) {
      const key = [region.kind, region.link, lookOf(region)?.key].join();
      if (together[key]) return together[key].push(i);
      steps.push(together[key] = [i]);
    } else if (switches || region.kind === 'lock' || (region.kind === 'fight' && region.mobs.length)
               || (region.kind === 'ambush' && region.after && region.mobs.length)) {
      steps.push([i]);
    }
  });
  return steps;
}
// End points and exit gates come after those, also in the order made. Players have to do every one.
const endingSteps = () => myRegions.flatMap((region, i) => ['finish', 'exitgate'].includes(region.kind) ? [[i]] : []);
function moveObjective(by, steps) {
  const at = steps.findIndex(step => step.includes(chosenRegion)), other = steps[at + by];
  if (at < 0 || !other) return;
  const chosen = myRegions[chosenRegion], mine = steps[at].map(i => myRegions[i]), beside = myRegions[other[0]];
  const rest = myRegions.filter(region => !mine.includes(region));
  rest.splice(rest.indexOf(beside) + (by > 0 ? 1 : 0), 0, ...mine);
  myRegions = rest;
  chosenRegion = myRegions.indexOf(chosen);
}

// The gates, levers and the like are drawn where the game will put them.
let madeMeshes = [], madeShown = '[]', madeRound = 0;
const lookModels = new Map();           // blueprint -> its parts, or null when the game has none
function placedLook(region) {
  const look = lookOf(region);
  if (!look) return null;
  const [x, y, z] = region.pos, [w, , d] = region.size;
  if (region.kind !== 'gate') {         // on the middle block of the floor, always turned the same way
    return { asset: look.asset, at: [x + ((w - 1) >> 1) + 0.5, y, z + ((d - 1) >> 1) + 0.5],
             turned: region.kind === 'reward' ? 2 : 1 };        // quarter turns
  }
  const runs = runsAlong(region), built = builtWide(region, look), asset = look.widths[built];
  const middle = (from, wide) => from + ((wide - built) >> 1) + built / 2;         // as myregions.py _widened() puts it
  return asset && { asset, turned: +(runs === 'z'),
           at: runs === 'x' ? [middle(x, w), y, z + ((d - 1) >> 1) + 0.5] : [x + ((w - 1) >> 1) + 0.5, y, middle(z, d)] };
}
async function showLooks() {
  const wanted = ownMap() ? myRegions.map(placedLook).filter(Boolean) : [], now = JSON.stringify(wanted);
  if (now === madeShown) return;
  madeShown = now;
  const round = ++madeRound, missing = [...new Set(wanted.map(w => w.asset))].filter(asset => !lookModels.has(asset));
  try {
    if (missing.length) {
      const { models } = await request('/api/lookmodels', { assets: missing });
      for (const asset of missing) {
        const parts = (models[asset] || []).filter(part => part.effect !== 'light' && part.effect !== 'particles');
        await unpackModels(parts);
        lookModels.set(asset, parts);
      }
    }
    const groups = new Map();
    for (const { asset, at, turned } of wanted) {
      const move = ([px, py, pz]) => turned === 2 ? [at[0] - px, at[1] + py, at[2] - pz]
        : turned ? [at[0] - pz, at[1] + py, at[2] + px] : [at[0] + px, at[1] + py, at[2] + pz];
      for (const part of lookModels.get(asset)) await addModel(groups, [], { ...part, motion: null }, move);
    }
    if (round !== madeRound) return;                  // changed again while the pictures loaded
    const old = madeMeshes;
    madeMeshes = uploadModels(groups, []);
    for (const mesh of old) { gl.deleteVertexArray(mesh.vao); mesh.buffers.forEach(buffer => gl.deleteBuffer(buffer)); }
    dirty = true;
  } catch (error) {
    madeShown = '';
    status(`Could not show the gates: ${error.message}`, undefined, true);
  }
}

// Freezing water is drawn as a sheet just over the ground it will take the place of. One drawn on water changes nothing
// when it is built, so nothing is drawn for it either (myregions.py _iced()).
let pools = [], poolsShown = '', poolRound = 0;         // viewer.js draws them: [{ at, blocks }]
async function showPools() {
  const [sx, sy, sz] = tile.size;
  const wet = ({ pos: [x, y, z], size: [w, h, d] }) => {
    for (let b = y; b < Math.min(sy, y + h); b++) for (let c = z; c < z + d; c++) for (let a = x; a < x + w; a++) {
      if ([8, 9].includes(tile.ids[(b * sz + c) * sx + a])) return true;
    }
    return false;
  };
  const wanted = ownMap() ? myRegions.filter(r => r.kind === 'freeze' && r.pos[1] > 0 && !wet(r))
    .map(({ pos: [x, y, z], size: [w, , d] }) => ({ at: [x, y - 1 + 0.13, z], size: [w, 1, d] })) : [];
  const picture = () => tile.lookup.get(9 * 16)?.layers?.[0];
  const now = () => JSON.stringify([wanted, wanted.length ? picture() : 0]);
  if (now() === poolsShown) return;
  const round = ++poolRound, at = tile;
  try {
    if (wanted.length && picture() === undefined) {     // a map with no water of its own needs its picture first
      if (!blockList) await loadBlocks();
      await settledKinds(new Map([[0, [9, 0]]]), kindsById());
    }
    if (round !== poolRound || tile !== at) return;
    const old = pools;
    pools = wanted.map(({ at, size }) => {
      const count = size[0] * size[2], blocks = [];
      const fill = filler(size, new Uint16Array(count).fill(9), new Uint8Array((count + 1) >> 1), tile.lookup);
      for (let z = 0; z < size[2]; z += CHUNK) for (let x = 0; x < size[0]; x += CHUNK) {
        const solid = new Builder(), liquid = new Builder();
        fill(solid, liquid, x, z);
        if (liquid.quads) blocks.push({ ...liquid.upload(), blend: true });
      }
      return { at, blocks };
    });
    old.forEach(pool => freeMeshes(pool.blocks));
    poolsShown = now();
    dirty = true;
  } catch (error) {
    status(`Could not show the water: ${error.message}`, undefined, true);
  }
}

// Called whenever the outlines are drawn: the first time for a map, its regions are read.
function madeOutlines() {
  if (regionsFor !== tile) {
    regionsFor = tile;
    regionsRead = false;
    myRegions = [];
    chosenRegion = -1;
    undoStack = []; redoStack = []; lastSnap = null;
    $('regionTool').hidden = !ownMap();
    drawRegions();
    if (typeof drawChecks === 'function') { forgetFound(); drawChecks(); }       // finders.js
    if (ownMap()) loadRegions();
  }
  showLooks();
  showPools();
  const made = myRegions.map((region, i) => {
    const box = outline(region.pos, region.size, i === chosenRegion ? [1, 1, 1] : regionKind(region.kind)[3],
                        'region', regionLabel(region, i));
    if (i !== chosenRegion) box.open = () => chooseRegion(i);     // the chosen one's name can't be clicked by mistake
    return box;
  });
  if (myRegions[chosenRegion] && !building && !ONE_BLOCK.includes(myRegions[chosenRegion].kind)) {                  // little boxes to drag the chosen one bigger or smaller
    for (const [, centre] of handleSpots(myRegions[chosenRegion])) {
      made.push(solidBox(centre, handleSide(centre), [1, 0.95, 0.25], 'handle'));
    }
  }
  return made;
}

// ---- moving and resizing a region with the mouse ---------------------------
// Four corners of the bottom, and the middle of the top and of the bottom, can be dragged.
// The boxes keep the same size on screen: a quarter of a block at a distance of 21 blocks, more the farther away and
// less the closer. What can be grabbed is exactly what is drawn.
const handleSide = centre => {
  const eye = basis().eye;
  return Math.min(12, Math.max(0.075, Math.hypot(...centre.map((v, k) => v - eye[k])) * 0.012));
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
  if (!region || ONE_BLOCK.includes(region.kind)) return null;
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
  // the drag arrow only points the ways this drag can go
  trailDrag(d.start.map((v, k) => (d.flat ? k !== 1 : k === 1) ? now[k] : v));
  drawRegions();
  showRegionBoxes();
}

canvas.addEventListener('pointerdown', e => {
  if (e.button !== 0 || !ownMap() || regionsFor !== tile || building || flying || carrying || mode !== 'blender' && mode !== 'game') return;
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
    trailDrag(null);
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
  if ((back ? past : future).at(-1)?.when > (from.at(-1)?.when || 0)) {                        // that one is viewer.js's to undo
    if (!editing) (back ? undo : redo)();                       // which listens in Prefab mode only
    return !editing;
  }
  if (!from.length) return false;
  const before = myRegions.map(region => JSON.stringify(region));
  to.push(stepped({ list: JSON.stringify(myRegions) }));
  myRegions = JSON.parse(from.pop().list);
  const after = myRegions.map(region => JSON.stringify(region)), was = before[chosenRegion];
  if (after[chosenRegion] !== was) {                            // the same region stays chosen, wherever it is now
    const moved = after.indexOf(was), only = after.every((one, i) => i === chosenRegion || one === before[i]);
    const here = after.length === before.length && (only || myRegions[chosenRegion].pos.join() === JSON.parse(was).pos.join());
    chosenRegion = moved >= 0 ? moved : here ? chosenRegion : -1;
  }
  keepRegions(true);
  drawRegions();
  showRegionBoxes();
  return true;
}
addEventListener('keydown', e => {
  if (!(e.ctrlKey || e.metaKey) || e.altKey || e.repeat || building || flying || !ownMap()
      || e.target.matches('input, select, textarea') || document.querySelector('dialog[open]')) return;
  const region = myRegions[chosenRegion], code = /^[a-z]$/i.test(e.key) ? `Key${e.key.toUpperCase()}` : e.code;
  if (!['KeyC', 'KeyX', 'KeyV', 'KeyZ', 'KeyY'].includes(code) || !regionsReady()) return;
  let done = false;
  if (code === 'KeyC' && region) {
    regionClipboard = structuredClone(region);
    status('Region copied. Ctrl+V pastes it where you are looking.');
    done = true;
  } else if (code === 'KeyX' && region) {
    regionClipboard = structuredClone(region);
    myRegions.splice(chosenRegion, 1);
    chosenRegion = -1;
    keepRegions(); drawRegions(); showRegionBoxes();
    done = true;
  } else if (code === 'KeyV' && regionClipboard && regionFits()) {
    const made = structuredClone(regionClipboard);
    made.size = made.size.map((v, k) => Math.min(v, tile.size[k]));                 // it may come from a larger map
    made.pos = lookedSpot().map((v, k) => Math.min(v, tile.size[k] - made.size[k]));
    if (made.kind === 'ambush' && !made.after && walkedInto(made.link).length) delete made.link;     // the first keeps its gate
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
      || e.target.matches('input, select, textarea') || document.querySelector('dialog[open]') || (editing && picked) || !regionsReady()) return;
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
    await regionSaves;                                         // what was just changed in this map comes back too
    const reply = await request('/api/regions', { group: at.group });
    if (tile !== at) return;
    if (reply.problem) throw new Error(say(reply.problem));
    myRegions = reply.regions;
    regionsRead = true;
    lastSnap = JSON.stringify(myRegions);
    mobNames = reply.types;
    regionLooks = reply.looks;
    mobBursts = reply.bursts;
    drawRegions();
    showRegionBoxes();
  } catch (error) {
    status(`Could not read the regions: ${error.message}`, undefined, true);
  }
}

// One save after another, so an older one can never land on top of a newer.
function keepRegions(fromHistory = false) {
  if (!regionsRead) return;
  const now = JSON.stringify(myRegions);                       // one undo step for each finished change
  if (!fromHistory && lastSnap !== null && lastSnap !== now) {
    undoStack.push(stepped({ list: lastSnap }));
    if (undoStack.length > 100) undoStack.shift();
    redoStack = [];
  }
  lastSnap = now;
  const group = regionsFor.group, regions = structuredClone(myRegions), mine = ++regionEdit;
  regionSaves = regionSaves.then(async () => {
    try {
      const reply = await request('/api/regions', { group, regions });
      if (reply.problem) return status(`Not saved. ${say(reply.problem)}`, undefined, true);
      if (mine === regionEdit) status('Saved. Build to see it in the game.');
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

// Room for one more?
function regionFits() {
  if (myRegions.length < MOST_REGIONS) return true;
  status(`A map can have ${MOST_REGIONS} regions at most.`, undefined, true);
  return false;
}
function makeRegion() {
  if (!regionsReady() || !regionFits()) return;
  myRegions.push({ kind: '', pos: lookedSpot(), size: [1, 1, 1], mobs: [] });
  if (building) leaveBuild();                       // the boxes to fill in need the mouse
  keepRegions();
  chooseRegion(myRegions.length - 1);
}

function drawRegions() {
  $('regionList').replaceChildren(...myRegions.map((region, i) => el('button', regionLabel(region, i),
    { className: i === chosenRegion ? 'wide on' : 'wide', onclick: () => chooseRegion(i === chosenRegion ? -1 : i) })));
  const list = $('regionList'), on = list.children[chosenRegion];     // the chosen one stays in sight in a long list
  if (on) list.scrollTop = on.offsetTop - list.offsetTop - (list.clientHeight - on.offsetHeight) / 2;
  const region = myRegions[chosenRegion], form = $('regionForm');
  if (!region) return form.replaceChildren();
  const redraw = () => { keepRegions(); drawRegions(); showRegionBoxes(); };

  const type = el('select', undefined, { onchange: () => {
    const was = region.kind, kind = region.kind = type.value;
    delete region.look;
    delete region.turn;
    if (WITH_MOBS.includes(kind) && !region.mobs.length) {
      region.mobs = [{ type: mobNames.includes('zombie') ? 'zombie' : mobNames[0], count: 3 }];
    }
    if (kind === 'gate' || kind === 'lock') region.link = freeLetter(kind);
    else if (kind === 'key') region.link = myRegions.find(r => r.kind === 'lock' && r.link && !linked(r.link, 'key').length)?.link || freeLetter(kind);
    else if ((kind === 'lever' || kind === 'beacon') && !(OPENERS.includes(was) && region.link)) region.link = myRegions.find(r => r.kind === 'gate' && r.link && !linked(r.link, ...OPENERS).length)?.link;
    else if (kind === 'reward') region.link = myRegions.find(r => r.kind === 'ambush' && !r.after && r.link && !linked(r.link, 'reward').length)?.link;
    else if (!OPENERS.includes(kind) || !OPENERS.includes(was)) delete region.link;
    if (kind === 'ambush') region.pause ??= 5;
    if (kind === 'ambush' && walkedInto(region.link).some(other => other !== region)) delete region.link;
    if (ONE_BLOCK.includes(kind)) region.size = [1, 1, 1];
    if (FIRST_SIZE[kind] && region.size.join() === '1,1,1') {
      region.size = FIRST_SIZE[kind].map((v, k) => Math.min(v, tile.size[k]));
      region.pos = region.pos.map((v, k) => Math.min(v, tile.size[k] - region.size[k]));
    }
    redraw();
  } });
  for (const heading of new Set(REGION_KINDS.map(entry => entry[4]))) {
    const options = REGION_KINDS.filter(entry => entry[4] === heading).map(([value, name]) => el('option', name, { value }));
    if (heading) { const group = el('optgroup', undefined, { label: heading }); group.append(...options); type.append(group); }
    else type.append(...options);
  }
  type.value = region.kind;

  // A number box changes its value in place, so arrows and typing carry on where they were.
  let refresh = () => {};                                      // brings the hint and the styles up to date
  const number = (label, value, min, max, set) => {
    const input = el('input', undefined, { type: 'number', step: 1, min, max });
    input.value = value;
    input.onchange = () => {
      input.value = set(Math.min(+input.max, Math.max(min, Math.round(+input.value) || min)));    // the size boxes move the limit
      refresh();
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

  const parts = [type, el('p', region.kind === 'ambush' && region.after ? 'An objective: survive these mobs. Players can\'t see the area.'
    : regionKind(region.kind)[2])];
  const about = region.kind === 'ambush' || region.kind === 'reward' ? 'ambushes'
    : region.kind === 'exitgate' || (WITH_LINK.includes(region.kind) && !WITH_MOBS.includes(region.kind)) ? 'gates-and-keys' : '';
  if (about) parts.at(-1).append(' ', el('a', 'Learn more', { href: '#', onclick: e => { e.preventDefault(); openGuide(about); } }));
  const hint = el('p');
  parts.push(hint);
  if (region.kind === 'ambush') {
    const starts = el('select', undefined, { onchange: () => {
      if (starts.value) region.after = true; else delete region.after;
      redraw();
    } });
    starts.append(el('option', 'When a player steps in', { value: '' }), el('option', 'After the objective before it', { value: 'after' }));
    starts.value = region.after ? 'after' : '';
    const box = el('label', 'Starts');
    box.append(starts);
    const kind = el('select', undefined, { title: 'A boss fight plays the boss music', onchange: () => {
      if (kind.value) region.boss = true; else delete region.boss;
      redraw();
    } });
    kind.append(el('option', 'Ambush', { value: '' }), el('option', 'Boss fight', { value: 'boss' }));
    kind.value = region.boss ? 'boss' : '';
    const fight = el('label', 'Kind');
    fight.append(kind);
    parts.push(box, fight);
  }
  if (WITH_LINK.includes(region.kind)) {
    const letter = el('select', undefined, { onchange: () => { region.link = letter.value || undefined; redraw(); } });
    letter.append(...['', ...LETTERS].map(value => el('option', value || (region.kind === 'ambush' ? 'none' : OPENERS.includes(region.kind) ? 'opens nothing' : 'choose…'), { value })));
    letter.value = region.link || '';
    const box = el('label', region.kind === 'key' || region.kind === 'lock' ? 'Key letter'
      : region.kind === 'ambush' ? 'Letter' : region.kind === 'reward' ? 'Ambush letter' : 'Gate letter');
    box.append(letter);
    parts.push(box);
  }
  const style = el('select', undefined, { onchange: () => {
    region.look = style.value;                                 // gates with the same letter open together and look the same
    if (region.kind === 'gate') for (const other of linked(region.link, 'gate')) other.look = style.value;
    redraw();
  } });
  if (regionLooks[region.kind]) {
    const box = el('label', 'Style');
    box.append(style);
    if (regionLooks[region.kind].length > 1) parts.push(box);
    if (region.kind === 'lever' && lookOf(region).key === 'lever') parts.push(el('p', 'It always hangs this way round. Put a wall behind it.'));
  }
  if (region.kind === 'gate' && openerOf(region.link)[0]?.kind === 'ambush') {
    const first = el('select', undefined, { onchange: () => {
      for (const gate of linked(region.link, 'gate')) if (first.value) gate.trap = true; else delete gate.trap;
      redraw();
    } });
    const shuts = lookOf(region)?.shuts !== false;            // one that can't shut again is no use open
    first.append(el('option', 'Shut', { value: '' }), el('option', shuts ? 'Open' : 'Open (not in this style)', { value: 'trap', disabled: !shuts }));
    first.value = trapped(region.link) ? 'trap' : '';
    const box = el('label', 'Before the ambush');
    box.append(first);
    parts.push(box);
  }
  if (region.kind === 'lock' || region.kind === 'exitgate') {
    const turn = el('input', undefined, { type: 'checkbox', checked: !!region.turn, onchange: () => {
      if (turn.checked) region.turn = true; else delete region.turn;
      redraw();
    } });
    const box = el('label', undefined, { title: 'Tick this if it stands across the opening in the game' });
    box.append(turn, ' Turn it');
    parts.push(box);
  }
  refresh = () => {
    const [text, wrong] = regionHint(region), look = lookOf(region);
    hint.textContent = text;
    hint.hidden = !text;
    hint.className = wrong ? 'warn' : '';
    if (!look) return;
    style.replaceChildren(...regionLooks[region.kind].filter(l => l.runs === look.runs).map(l =>
      el('option', l.widths ? `${l.name} (${either(Object.keys(l.widths))} wide)` : l.name, { value: l.key })));
    style.value = look.key;
  };
  refresh();
  for (const [title, steps] of [['Objective', objectiveSteps()], ['Final objective', endingSteps()]]) {
    const step = steps.findIndex(one => one.includes(chosenRegion));
    if (steps.length < 2 || step < 0) continue;
    const move = (text, by) => el('button', text, { disabled: !steps[step + by], onclick: () => { moveObjective(by, steps); redraw(); } });
    parts.push(el('b', `${title} ${step + 1} of ${steps.length}`), row(move('Earlier', -1), move('Later', 1)));
  }
  if (!ONE_BLOCK.includes(region.kind)) parts.push(el('b', 'Size'), row(...size));
  parts.push(el('b', 'Position'), row(...place));
  if (WITH_MOBS.includes(region.kind)) {
    if (region.kind === 'ambush') {
      const pause = number('Seconds between waves', region.pause || 1, 1, 60, value => region.pause = value);
      pause.title = 'The next wave comes sooner if this one is beaten';
      pause.hidden = !(region.waves > 1);
      parts.push(number('Waves', region.waves || 1, 1, 8, value => { pause.hidden = value < 2; return region.waves = value; }), pause);
      const burst = el('select', undefined, { onchange: () => {
        if (burst.value) region.burst = burst.value; else delete region.burst;
        redraw();
      } });
      burst.append(...[{ key: '', name: 'None' }, ...mobBursts].map(way => el('option', way.name, { value: way.key })));
      burst.value = region.burst || '';
      const box = el('label', 'Effect at the start');
      box.append(burst);
      parts.push(box);
    }
    parts.push(el('b', region.kind === 'ambush' ? 'Mobs in each wave' : 'Mobs'));
    region.mobs.forEach((mob, i) => {
      // the list lets go of the keyboard, or the next key would pick another mob
      const which = el('select', undefined, { onchange: () => { mob.type = which.value; keepRegions(); which.blur(); } });
      which.append(...mobNames.map(name => el('option', name, { value: name })));
      which.value = mob.type;
      parts.push(row(which, number('how many', mob.count, 1, 30, value => mob.count = value),
                     el('button', '✕', { title: 'Take this mob out', onclick: () => { region.mobs.splice(i, 1); redraw(); } })));
    });
    const full = region.mobs.length >= MOST_MOBS;
    parts.push(el('button', full ? `${MOST_MOBS} rows is the most` : 'Add a mob', { className: 'wide', disabled: full, onclick: () => {
      region.mobs.push({ type: mobNames.includes('skeleton') ? 'skeleton' : mobNames[0], count: 2 });
      redraw();
    } }));
  }
  if (region.kind === 'mobs' && region.mobs.reduce((sum, mob) => sum + mob.count, 0) > 1) {
    parts.push(el('button', 'Spread them out', { className: 'wide', title: 'A small region of its own for each mob, evenly over the area', onclick: () => spreadMobs(region) }));
  }
  parts.push(el('button', 'Move to my view', { className: 'wide', onclick: () => {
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
