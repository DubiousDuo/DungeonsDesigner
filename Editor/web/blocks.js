// Build mode: the map in first person, Minecraft style. Loaded after viewer.js, whose state this works on.
// A block change is drawn at once and saved behind it. Blocks that belong to a shop or an added piece are
// left alone: the game writes those back when it loads the map.

const SPEEDS = [0.25, 0.5, 1, 2, 4, 8];
const WIDTH = 0.3, TALL = 1.8, EYES = 1.62, SNEAK_EYES = 1.32;      // the player, in blocks
const FILL_LIMIT = 32768, REPEAT_MS = 220, TAP_MS = 300;
const TICK = 0.05;                  // Minecraft's own: twenty steps a second
let owed = 0;                       // time not yet stepped through
let menuAt = 0;                     // when a menu was last opened

let player = null;              // {pos (feet), was, vel (blocks a step), flying, grounded, sprinting, safe, ...}
let viewBefore = null;          // the view to go back to when leaving
let hotbar = new Array(9).fill(null), slot = 0, spin = 0, hovered = null;
let blockList = null, blockListFor = null;
let cursor = null, cursorAt = '';
let heldButton = null, lastUse = 0, lastCell = null, lastUsed = 'place';
let tapped = { code: '', at: 0 }, toastTimer = 0;
const prefs = { speed: 2, reach: 8, fov: 70, sens: 4, flyDrift: true, walkDrift: true, bob: true, kick: true, full: true };
try { Object.assign(prefs, JSON.parse(localStorage.getItem('build')) || {}); } catch { /* start fresh */ }

const nibbleAt = (data, i) => (data[Math.floor(i / 2)] >> (i & 1 ? 0 : 4)) & 15;
const indexOf = ([x, y, z]) => (y * tile.size[2] + z) * tile.size[0] + x;
const inBox = cell => cell.every((v, k) => v >= 0 && v < tile.size[k]);
const inside = cell => inBox(cell) || !!around?.holds(cell);             // a whole map is more than its open tile

// The block at a place, in the open tile or in any other of a whole map: {id, data, owned by a prefab}.
function spot(cell) {
  if (inBox(cell)) {
    const i = indexOf(cell);
    if (tile.ids[i] || !around) return { id: tile.ids[i], data: nibbleAt(tile.data, i), owned: tile.owner.has(i) };
  }
  return around?.spot(cell) || { id: 0, data: 0, owned: false };
}
const infoAt = cell => { const { id, data } = spot(cell); return id ? tile.lookup.get(id * 16 + data) : null; };
const niceName = info => info.label || (info.name || `block ${info.id}`).replace(/_/g, ' ');       // by its looks
const fullName = info => `${niceName(info)}  (${info.name || info.id})`;                            // and the game's
const infoOf = i => tile.ids[i] ? tile.lookup.get(tile.ids[i] * 16 + nibbleAt(tile.data, i)) : null;
const locked = () => document.pointerLockElement === canvas;
const inMenu = () => !$('pause').hidden || !$('inventory').hidden;

const PREFAB_WARNING = 'Selected block is part of a Prefab and cannot be broken.';
function toast(text, warning = false) {
  $('toast').textContent = text;
  $('toast').classList.toggle('warning', warning);
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { $('toast').textContent = ''; }, 3000);
}

// ---- going in and out ----------------------------------------------------
// The second way of building: from the game's own camera, walking with a free mouse (ingame.js).
let gameView = false, mouseAt = [0, 0];
// Measured from a screenshot of the camp, by matching block corners in it with the same corners here.
const GAME_CAMERA = { yaw: Math.PI * 5 / 4, pitch: Math.PI / 4, distance: 29, fov: 33 };

function enterBuild(asGame = false) {
  if (building || !tile || loading) return;
  if (editing) $('editMode').click();
  stopLooking();
  endFly(false);
  const { yaw, pitch, distance, target } = camera;
  viewBefore = { camera: { yaw, pitch, distance, target: target.slice() }, cut: $('cut').value };
  $('cut').value = $('cut').max;
  $('cut').oninput();
  // stand where the middle of the view was looking; with nothing there, hang in the air where the eye is
  const hit = pick(canvas.clientWidth / 2, canvas.clientHeight / 2) || tile.world?.ground(), { eye } = basis();
  building = true;
  gameView = asGame;
  owed = 0;
  const start = [eye[0], eye[1] - EYES, eye[2]];
  player = { pos: start, was: start.slice(), vel: [0, 0, 0], flying: true, grounded: false, sprinting: false, safe: null,
             jumpWait: 0, bumped: false, eye: EYES, widen: 1, bob: [0, 0], walked: [0, 0] };
  if (hit) {
    const pos = [hit.x + 0.5, hit.y + 1, hit.z + 0.5];
    while (pos[1] < tile.size[1] && blocked(pos)) pos[1]++;
    Object.assign(player, { pos, was: pos.slice(), flying: false, safe: pos.slice() });
    camera.pitch = 0.2;
  }
  FOV = prefs.fov * Math.PI / 180;
  NEAR = 0.1;
  camera.distance = 1;
  if (gameView) {
    viewBefore.lit = $('lit').checked;
    if (!$('lit').disabled) $('lit').checked = true;
    if (!hit) {                                          // nothing in the middle of the view: the player's start
      const at = tile.regions.find(r => r.name === 'playerstart');
      const pos = at ? at.pos.map((v, i) => v + (i === 1 ? 0 : at.size[i] / 2)) : [tile.size[0] / 2, tile.size[1], tile.size[2] / 2];
      while (pos[1] < tile.size[1] && blocked(pos)) pos[1]++;
      Object.assign(player, { pos, was: pos.slice(), flying: false });
    }
    Object.assign(camera, { yaw: GAME_CAMERA.yaw, pitch: GAME_CAMERA.pitch, distance: +localStorage.getItem('gameDistance') || GAME_CAMERA.distance });
    FOV = GAME_CAMERA.fov * Math.PI / 180;
    NEAR = 0.5;
    showGameHud();
  }
  document.body.classList.toggle('gameview', gameView);
  $('gameHud').hidden = $('hero').hidden = !gameView;
  held.clear();
  document.body.classList.add('building');
  $('hud').hidden = false;
  $('pause').hidden = $('inventory').hidden = true;
  placeCamera();
  loadBlocks();
  showHotbar();
  showHelp();
  lockMouse();
}

function leaveBuild() {
  if (!building) return;
  building = gameView = false;
  document.body.classList.remove('gameview');
  stopPasting();
  heldButton = null;
  held.clear();
  setCursor(null);
  if (locked()) document.exitPointerLock();
  leaveScreen();
  document.body.classList.remove('building');
  $('hud').hidden = $('pause').hidden = $('inventory').hidden = true;
  NEAR = 0.5;
  applyFov();
  Object.assign(camera, viewBefore.camera);
  if ('lit' in viewBefore) $('lit').checked = viewBefore.lit;
  $('cut').value = viewBefore.cut;
  $('cut').oninput();
  showHelp();
  dirty = true;
}

// Take the mouse back. A browser window takes it away on Esc and won't give it back until a click or another
// key. In full screen it can be told to hand Esc to the page instead, and then Esc works as it does in the game.
function lockMouse() {
  $('pause').hidden = $('inventory').hidden = true;
  if (gameView) return void ($('resumeHint').hidden = true);     // the cursor stays free
  $('resumeHint').hidden = locked();
  canvas.requestPointerLock()?.catch?.(() => {});
  fillScreen();
}
const KEPT_KEYS = ['Escape', 'Space', 'ShiftLeft', 'ShiftRight', 'ControlLeft', 'ControlRight', 'BracketLeft', 'BracketRight',
  ...'ABCDEFGHIJKLMNOPQRSTUVWXYZ'].map(k => k.length === 1 ? `Key${k}` : k)
  .concat([...'0123456789'].map(n => `Digit${n}`));
// Outside full screen Ctrl+W can't be stopped, only asked about.
addEventListener('beforeunload', e => {
  if (building && (held.has('ControlLeft') || held.has('ControlRight'))) { e.preventDefault(); e.returnValue = ''; }
});
function fillScreen() {
  if (!prefs.full || window.pywebview || !navigator.keyboard?.lock) return;
  const keepEsc = () => navigator.keyboard.lock(KEPT_KEYS).catch(() => {});       // so Ctrl+W doesn't close the tab
  if (document.fullscreenElement) keepEsc();
  else document.documentElement.requestFullscreen?.().then(keepEsc).catch(() => {});
}
function leaveScreen() {
  navigator.keyboard?.unlock?.();
  if (document.fullscreenElement) document.exitFullscreen().catch(() => {});
}
function syncBoxes() {                        // one box can change another: Night turns the game lighting on
  for (const box of $('pause').querySelectorAll('[data-for]')) box.checked = $(box.dataset.for).checked;
}
function showPause() {
  if (!building) return;
  heldButton = null;
  held.clear();
  menuAt = performance.now();
  $('inventory').hidden = $('resumeHint').hidden = true;
  $('pause').hidden = false;
  syncBoxes();
  for (const box of $('pause').querySelectorAll('[data-pref]')) box.checked = prefs[box.dataset.pref];
  showPrefs();
  if (locked()) document.exitPointerLock();     // in full screen Esc reaches here with the mouse still held
}
function showPrefs() {
  $('bSpeed').value = prefs.speed;
  $('bReach').value = prefs.reach;
  $('bFov').value = prefs.fov;
  $('bSens').value = prefs.sens;
  $('bSpeedValue').textContent = `${SPEEDS[prefs.speed]}×`;
  $('bReachValue').textContent = `${prefs.reach} blocks`;
  $('bFovValue').textContent = `${prefs.fov}°`;
}
function savePrefs() {
  localStorage.setItem('build', JSON.stringify(prefs));
  showPrefs();
}
function changeSpeed(by) {
  prefs.speed = Math.max(0, Math.min(SPEEDS.length - 1, prefs.speed + by));
  savePrefs();
  toast(`Speed ${SPEEDS[prefs.speed]}×`);
}

// ---- walking and flying ---------------------------------------------------
const FULL_CELL = [[0, 0, 0, 1, 1, 1]], TALL_CELL = [[0, 0, 0, 1, 1.5, 1]];
const PASSED = new Set(['none', 'cross', 'torch', 'liquid', 'vine', 'flat', 'ladder', 'lever', 'button', 'plate', 'repeater', 'comparator', 'rail', 'wire', 'fire']);

// What of the block at (x, y, z) can be bumped into, as boxes inside its own space.
function solidBoxes(x, y, z) {
  const [sx, sy, sz] = tile.size;
  // past the open tile, or where it has nothing, the rest of a whole map may
  const open = x >= 0 && y >= 0 && z >= 0 && x < sx && y < sy && z < sz;
  const i = (y * sz + z) * sx + x;
  if (!open || !tile.ids[i]) return around?.solidAt(x, y, z) || [];
  const p = infoOf(i);
  if (!p || PASSED.has(p.shape)) return [];
  const value = nibbleAt(tile.data, i);
  if (p.shape === 'stairs') return shapeBoxes(p.shape, value, stairCornerAt(x, y, z, value));
  return boxesOf(p.shape, p.shape === 'door' && value & 8 && y > 0 ? nibbleAt(tile.data, i - sx * sz) : value);
}
function boxesOf(shape, value) {
  if (PASSED.has(shape)) return [];
  if (shape === 'fence' || shape === 'wall') return TALL_CELL;
  if (shape === 'gate') return value & 4 ? [] : TALL_CELL;
  if (shape === 'pane') return FULL_CELL;
  return shapeBoxes(shape, value, [false, false, false, false]);
}

// The solid boxes, in map coordinates, that the player standing at "pos" would be inside.
function touching([x, y, z]) {
  const found = [], low = [x - WIDTH, y, z - WIDTH], high = [x + WIDTH, y + TALL, z + WIDTH];
  for (let cy = Math.floor(low[1]) - 1; cy <= Math.floor(high[1]); cy++) {
    for (let cz = Math.floor(low[2]); cz <= Math.floor(high[2]); cz++) {
      for (let cx = Math.floor(low[0]); cx <= Math.floor(high[0]); cx++) {
        for (const b of solidBoxes(cx, cy, cz)) {
          const box = [cx + b[0], cy + b[1], cz + b[2], cx + b[3], cy + b[4], cz + b[5]];
          if ([0, 1, 2].every(k => low[k] < box[k + 3] - 1e-6 && high[k] > box[k] + 1e-6)) found.push(box);
        }
      }
    }
  }
  return found;
}
const blocked = pos => touching(pos).length > 0;

// Move along one direction, stopping at whatever is in the way. True if something was.
function slideAlong(axis, far) {
  if (!far) return false;
  player.pos[axis] += far;
  const hits = touching(player.pos);
  if (!hits.length) return false;
  const size = axis === 1 ? [0, TALL] : [WIDTH, WIDTH];          // how far the player reaches, down and up
  player.pos[axis] = far > 0 ? Math.min(...hits.map(b => b[axis])) - size[1] - 1e-4
                             : Math.max(...hits.map(b => b[axis + 3])) + size[0] + 1e-4;
  return true;
}
const supported = () => blocked([player.pos[0], player.pos[1] - 0.6, player.pos[2]]);

// The same across the ground, walking up slabs and stairs, and not off an edge while sneaking.
function moveAcross(axis, far, sneaking) {
  if (!far) return false;
  const before = player.pos.slice();
  let stopped = slideAlong(axis, far);
  if (stopped && player.grounded && !player.flying) {
    const rise = gameView ? 1.05 : 0.6;                        // the game takes a whole block in its stride
    const short = player.pos.slice();
    player.pos = [before[0], before[1] + rise, before[2]];
    if (!blocked(player.pos) && !slideAlong(axis, far)) { slideAlong(1, -rise); stopped = false; }
    else player.pos = short;
  }
  if (sneaking && player.grounded && !player.flying && !supported()) { player.pos = before; return true; }
  return stopped;
}

const nameAt = cell => infoAt(cell)?.name || '';

// One step of a twentieth of a second, with Minecraft's own numbers for speed, drag, jumping and falling.
function tick() {
  if (tile.world?.waits(player.pos)) return void player.vel.fill(0);       // until the ground there is loaded
  const k = name => held.has(binds[name]);
  const jump = k('jump'), sneak = k('sneak');
  if (!k('forward')) player.sprinting = false;
  const fast = player.sprinting || k('sprint'), boost = SPEEDS[prefs.speed];
  const ahead = (k('forward') ? 1 : 0) - (k('back') ? 1 : 0), side = (k('right') ? 1 : 0) - (k('left') ? 1 : 0);
  const s = Math.sin(camera.yaw), c = Math.cos(camera.yaw), length = Math.hypot(ahead, side) || 1;
  const way = [(-s * ahead + c * side) / length, (-c * ahead - s * side) / length];
  const v = player.vel, feet = player.pos.map(Math.floor), here = nameAt(feet);
  const water = /water|lava/.test(here), climbing = !player.flying && /ladder|vine/.test(here);
  if (!jump) player.jumpWait = 0; else if (player.jumpWait) player.jumpWait--;

  // across: the push of one step, and how much of the speed is still there after it
  let push, drag = 0.91, drifts = prefs.flyDrift;
  const slowed = (fast ? 1.3 : 1) * (sneak ? 0.3 : 1);
  if (player.flying) push = 0.049 * (fast ? 2 : 1);
  else {
    const under = nameAt([feet[0], Math.floor(player.pos[1] - 0.5), feet[2]]);
    if (player.grounded) drag *= /^(ice|packed_ice|blue_ice|frosted_ice)$/.test(under) ? 0.98 : under === 'slime' ? 0.8 : 0.6;
    push = (player.grounded ? 0.098 * (0.546 / drag) ** 3 : 0.02) * slowed;
    if (water) { push = 0.02 * slowed; drag = 0.8; }
    drifts = prefs.walkDrift;
  }
  push *= boost;
  if (drifts) { v[0] += way[0] * push; v[2] += way[1] * push; }
  else {                                                        // full speed at once, and a dead stop
    const top = player.flying ? push / 0.09 : (water ? 0.1 : 0.216) * slowed * boost;
    v[0] = way[0] * top;
    v[2] = way[1] * top;
  }

  // up and down
  if (player.flying) {
    const lift = (jump ? 1 : 0) - (sneak ? 1 : 0);
    if (prefs.flyDrift) v[1] += lift * 0.15 * boost; else v[1] = lift * 0.375 * boost;
  } else if (water) {
    if (jump) v[1] += 0.04;
  } else if (climbing) {
    v[1] = jump || player.bumped ? 0.2 : sneak ? Math.max(v[1], 0) : Math.max(v[1], -0.15);
  } else if (jump && player.grounded && !player.jumpWait) {
    v[1] = 0.42;                                                // a block and a quarter high
    player.jumpWait = 10;
    if (prefs.walkDrift && !sneak && (ahead || side)) {          // a jump carries you on, further when sprinting
      const leap = (fast && ahead > 0 ? 0.2 : 0.15) * boost;
      v[0] += way[0] * leap;
      v[2] += way[1] * leap;
    }
  }

  const before = player.pos.slice();
  player.bumped = false;
  if (blocked(player.pos)) player.pos = player.pos.map((p, i) => p + v[i]);             // inside a block: get out
  else {
    const steps = Math.max(1, Math.ceil(Math.max(...v.map(Math.abs)) / 0.3));         // nothing is passed through
    let landed = false;
    for (let n = 0; n < steps; n++) {
      if (moveAcross(0, v[0] / steps, sneak)) { v[0] = 0; player.bumped = true; }
      if (moveAcross(2, v[2] / steps, sneak)) { v[2] = 0; player.bumped = true; }
      const falling = v[1] < 0;
      if (slideAlong(1, v[1] / steps)) { landed ||= falling; v[1] = 0; }
    }
    player.grounded = landed;
    if (landed) player.flying = false;                           // landing ends flight
  }
  if (player.bumped) player.sprinting = false;

  // what is left of the speed for the next step
  if (drifts) { v[0] *= drag; v[2] *= drag; }
  if (player.flying) v[1] = prefs.flyDrift ? v[1] * 0.6 : 0;
  else if (water) v[1] = v[1] * 0.8 - 0.02;
  else v[1] = (v[1] - 0.08) * 0.98;
  for (let i = 0; i < 3; i++) if (Math.abs(v[i]) < 0.003) v[i] = 0;

  const moved = Math.hypot(player.pos[0] - before[0], player.pos[2] - before[2]);
  player.was = before;
  player.bob = [player.bob[1], player.bob[1] + ((player.grounded ? Math.min(moved, 0.1) : 0) - player.bob[1]) * 0.4];
  player.walked = [player.walked[1], player.walked[1] + moved * 0.6];
  if (player.grounded) player.safe = player.pos.slice();
  if (player.pos[1] < -20) {                                     // fell off the map
    player.pos = player.safe ? player.safe.slice() : [tile.size[0] / 2, tile.size[1], tile.size[2] / 2];
    Object.assign(player, { was: player.pos.slice(), vel: [0, 0, 0], flying: true });
  }
}

// The view follows smoothly between one step and the next.
function placeCamera() {
  const t = Math.min(1, owed / TICK), mix = (a, b) => a + (b - a) * t;
  const eye = player.was.map((v, i) => mix(v, player.pos[i]));
  eye[1] += gameView ? 0.4 : player.eye;       // the game's middle of the screen is just above the feet
  const { back, right } = basis();
  if (gameView) {                                            // the camera is held off, looking at the player
    camera.target = eye;
    dirty = true;
    return;
  }
  if (prefs.bob) {
    const stride = mix(...player.walked) * Math.PI, size = mix(...player.bob), sway = Math.sin(stride) * size * 0.5;
    eye[0] += right[0] * sway;
    eye[2] += right[2] * sway;
    eye[1] -= Math.abs(Math.cos(stride) * size);
  }
  camera.target = eye.map((v, i) => v - back[i] * camera.distance);
  dirty = true;
}

// Called for every frame while building.
function buildStep(seconds) {
  {
    owed += seconds;
    while (owed >= TICK) { owed -= TICK; tick(); }
    const low = held.has(binds.sneak) && !player.flying;
    player.eye += ((low ? SNEAK_EYES : EYES) - player.eye) * Math.min(1, seconds * 18);
    const running = (player.sprinting || held.has(binds.sprint)) && Math.hypot(player.vel[0], player.vel[2]) > 0.02;
    const wide = prefs.kick ? 1 + (running ? 0.12 : 0) + (player.flying ? 0.05 : 0) : 1;
    player.widen += (wide - player.widen) * Math.min(1, seconds * 9);
    FOV = gameView ? GAME_CAMERA.fov * Math.PI / 180 : prefs.fov * player.widen * Math.PI / 180;
  }
  placeCamera();
  aim3d();
  if (heldButton !== null && !inMenu() && performance.now() - lastUse >= REPEAT_MS) use(heldButton);
  const info = hotbar[slot];
  $('hudInfo').textContent = gameView
    ? `In-game view · walk as usual · left click breaks, right click places · wheel: zoom · E: blocks · B: leave · ${info ? niceName(info) : 'empty hand'}`
    : `${tile.world ? `${tile.world.where(player.pos).join(', ')} · ` : ''}${player.flying ? 'Flying' : 'Walking'} · speed ${SPEEDS[prefs.speed]}× · ${info ? niceName(info) : 'empty hand'}`;
}

// ---- the blocks there are, and the ones in hand ----------------------------
const pictureUrl = path => '/tex/' + path.split('/').map(encodeURIComponent).join('/');
const FLAT_ICONS = new Set(['cross', 'torch', 'ladder', 'vine', 'door', 'flat', 'rail', 'lever', 'fire']);
const pictures = new Map();                   // path -> the picture, once read
function readPicture(path) {
  if (!pictures.has(path)) {
    const image = new Image();
    image.src = pictureUrl(path);
    pictures.set(path, image.decode().then(() => image));
  }
  return pictures.get(path);
}
// which way round a block is shown, so that its front can be seen
const iconData = info => info.facing === 'four' ? 3 : info.facing === 'six' ? (info.turnsSides ? 1 : 3)
  : info.facing === 'pumpkin' ? 0 : info.shape === 'cocoa' ? info.data : info.shape === 'stairs' ? 1 : info.shape === 'bed' ? 11 : info.shape === 'button' ? 1 : 0;

function icon(info) {
  if (info.shape === 'wire') {                                 // drawn white, coloured here as it is on the map
    const canvas = document.createElement('canvas');
    canvas.width = canvas.height = 16;
    canvas.style.imageRendering = 'pixelated';
    readPicture(info.faces[0]).then(image => canvas.getContext('2d').drawImage(tinted(image, wireColour(15)), 0, 0)).catch(() => {});
    return canvas;
  }
  if (FLAT_ICONS.has(info.shape)) {
    const flat = document.createElement('img');
    flat.src = pictureUrl(info.faces[2]);
    flat.alt = niceName(info);
    flat.loading = 'lazy';
    return flat;
  }
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = 64;
  drawIcon(canvas, info).catch(() => {});
  return canvas;
}

// The block seen from above its front-right corner: its top and two sides.
async function drawIcon(canvas, info) {
  const images = await Promise.all([0, 1, 2, 3].map(n => readPicture((n === 3 ? info.front : info.faces[n]) || info.faces[2])));
  const g = canvas.getContext('2d'), value = iconData(info);
  g.imageSmoothingEnabled = false;
  const depth = box => box[0] + box[1] + box[2] + box[3] + box[4] + box[5];
  const boxes = shapeBoxes(info.shape, value, [false, false, true, true]).sort((a, b) => depth(a) - depth(b));
  for (const box of boxes) {
    for (const [face, light] of [[FACES[0], 1], [FACES[2], 0.8], [FACES[4], 0.6]]) {
      const drawn = faceOf(info, value, box, face);
      if (!drawn) continue;
      const image = images[drawn.pic], size = image.width;
      const spot = drawn.points.map(([x, y, z, u, v]) => [32 + (x - z) * 28, 34 + (x + z) * 14 - y * 32, u * size, v * size]);
      const [a, b, c] = spot, du = [b[2] - a[2], c[2] - a[2]], dv = [b[3] - a[3], c[3] - a[3]];
      const det = du[0] * dv[1] - du[1] * dv[0];
      if (!det) continue;
      const along = k => {                                    // picture -> screen, along one screen axis
        const m = ((b[k] - a[k]) * dv[1] - (c[k] - a[k]) * dv[0]) / det, n = ((c[k] - a[k]) * du[0] - (b[k] - a[k]) * du[1]) / det;
        return [m, n, a[k] - m * a[2] - n * a[3]];
      };
      const [across, down] = [along(0), along(1)];
      g.save();
      g.beginPath();
      spot.forEach(([x, y], n) => n ? g.lineTo(x, y) : g.moveTo(x, y));
      g.clip();
      g.setTransform(across[0], down[0], across[1], down[1], across[2], down[2]);
      g.filter = `brightness(${light})`;
      g.drawImage(image, 0, 0, size, size, 0, 0, size, size);
      g.restore();
    }
  }
}

async function loadBlocks() {
  const pack = tile.pack;
  if (blockListFor === pack) return;
  blockListFor = pack;
  blockList = null;
  hotbar.fill(null);
  $('blockList').textContent = 'Loading blocks…';
  try {
    const reply = tile.stock?.length ? { blocks: [...tile.stock] }
      : await getJson(`/api/blocks?group=${encodeURIComponent(tile.group)}&id=${encodeURIComponent(tile.id)}`);
    if (reply.problem) throw new Error(reply.problem);
    if (blockListFor !== pack) return;
    const later = info => niceName(info).startsWith('placeholder') ? 1 : 0;
    blockList = reply.blocks.sort((a, b) => later(a) - later(b) || niceName(a).localeCompare(niceName(b), undefined, { numeric: true }));
    let kept = null;
    try { kept = JSON.parse(localStorage.getItem(`hotbar:${pack}`)); } catch { /* use the usual ones */ }
    kept ||= ['stonebrick', 'cobblestone', 'planks', 'log', 'glass', 'stone_brick_stairs', 'stone_slab', 'torch', 'dirt']
      .map(name => ({ name }));
    hotbar = hotbar.map((_, n) => kept[n] && blockList.find(b => b.name === kept[n].name
      && (kept[n].data === undefined || b.data === kept[n].data)) || null);
    showBlocks();
    showHotbar();
  } catch (error) {
    blockListFor = null;
    $('blockList').textContent = error.message;
    toast(`Could not read the blocks: ${error.message}`);
  }
}

function showHotbar() {
  for (const bar of [$('hotbar'), $('invBar')]) {
    bar.replaceChildren(...hotbar.map((info, n) => {
      const button = document.createElement('button');
      button.className = n === slot ? 'on' : '';
      button.title = info ? niceName(info) : 'empty';
      button.append(Object.assign(document.createElement('small'), { textContent: n + 1 }));
      if (info) button.append(icon(info));
      button.onclick = () => { button.blur(); takeSlot(n); };
      return button;
    }));
  }
}
function takeSlot(n) {
  slot = (n + 9) % 9;
  spin = 0;
  showHotbar();
  if (hotbar[slot]) toast(niceName(hotbar[slot]));
}
function putInSlot(info, n = slot) {
  hotbar[n] = info;
  localStorage.setItem(`hotbar:${blockListFor}`, JSON.stringify(hotbar.map(b => b && { name: b.name, data: b.data })));
  takeSlot(n);
}
function showBlocks() {
  if (!blockList) return;
  const words = $('blockSearch').value.toLowerCase().split(/\s+/).filter(Boolean);
  $('blockList').replaceChildren(...blockList.filter(b => words.every(w => fullName(b).includes(w))).map(info => {
    const button = document.createElement('button');
    button.title = fullName(info);
    button.append(icon(info));
    button.onclick = () => { button.blur(); putInSlot(info); };
    button.onmouseenter = () => { hovered = info; $('blockName').textContent = fullName(info); };
    button.onmouseleave = () => { hovered = null; };
    return button;
  }));
}
function openInventory() {
  heldButton = null;
  held.clear();
  $('pause').hidden = true;
  $('inventory').hidden = false;
  showHotbar();
  showPrefabList().catch(error => toast(`Could not load your Block Groups: ${error.message}`, true));
  if (locked()) document.exitPointerLock();
}

// Middle click: the block being looked at goes into the hand.
function pickBlock(hit) {
  const info = infoAt([hit.x, hit.y, hit.z]);
  if (!info || !blockList) return;
  const liquid = info.shape === 'liquid' && info.name.replace('flowing_', '');
  const same = b => liquid ? b.name === liquid : b.id === info.id;
  const found = blockList.find(b => same(b) && b.faces.join() === info.faces?.join()) || blockList.find(same);
  if (!found) return toast(`${niceName(info)} has no texture in this map, so it can't be used here`);
  const at = hotbar.indexOf(found);
  if (at >= 0) return takeSlot(at);
  const free = hotbar[slot] ? hotbar.indexOf(null) : slot;
  putInSlot(found, free >= 0 ? free : slot);
}

// ---- which way a placed block faces ----------------------------------------
const SIDES_ROUND = [5, 3, 4, 2];       // chests, pistons, ladders: the data for facing east, south, west, north
const HEADING = [3, 0, 1, 2];           // beds and pumpkins count the same directions their own way
const turnable = info => !!info.facing || ['stairs', 'log', 'door', 'trapdoor', 'gate', 'bed', 'rail', 'button', 'torch', 'lever', 'anvil', 'repeater', 'comparator', 'cocoa'].includes(info.shape)
  || /ladder|wall_sign|wall_banner|anvil/.test(info.name || '') || info.turns.some(t => t !== info.turns[0]);

// Rails: R goes from "join up by themselves" through each shape in turn.
const railShapes = info => info.name === 'rail' ? [0, 1, 6, 7, 8, 9] : [0, 1];
const railChoice = info => spin % (railShapes(info).length + 1);
const RAIL_NAMES = { 0: 'north to south', 1: 'east to west', 6: 'corner south-east', 7: 'corner south-west',
                     8: 'corner north-west', 9: 'corner north-east' };

// The data to place with. Directions are counted east, south, west, north; "spin" is what R has added.
// A block with a front faces out of the side clicked, or back at the player when put on a top or underside.
function dataFor(info, hit) {
  const name = info.name || '', [fx, fy, fz] = hit.face;
  const x = -Math.sin(camera.yaw), z = -Math.cos(camera.yaw);
  const look = Math.abs(x) > Math.abs(z) ? (x > 0 ? 0 : 2) : (z > 0 ? 1 : 3);
  const clicked = fy ? -1 : fx ? (fx > 0 ? 0 : 2) : (fz > 0 ? 1 : 3);       // the way the clicked side faces
  const out = ((clicked < 0 ? look + 2 : clicked) + spin) % 4, away = (look + spin) % 4;
  const upper = fy === -1 || (fy === 0 && hit.point[1] - Math.floor(hit.point[1]) > 0.5);
  if (info.facing === 'six') {                                            // pistons point up and down too
    const all = [1, 0, 5, 3, 4, 2], first = fy ? (fy > 0 ? 1 : 0) : SIDES_ROUND[clicked];
    return all[(all.indexOf(first) + spin) % 6];
  }
  if (info.facing === 'four') return SIDES_ROUND[out];
  if (info.facing === 'pumpkin') return HEADING[out];
  if (info.shape === 'bed') return HEADING[away];                         // the head goes away from the player
  if (info.shape === 'repeater' || info.shape === 'comparator') return (away + 1) % 4;     // pointing away
  if (info.shape === 'anvil') return (info.data & 12) | (away % 2);       // sideways on to the player
  if (info.shape === 'slab') return (info.data & 7) | (upper ? 8 : 0);
  if (info.shape === 'stairs') return [0, 2, 1, 3][away] | (upper ? 4 : 0);
  if (info.shape === 'log') return (info.data & 3) | [0, 4, 8][((fy ? 0 : fx ? 1 : 2) + spin) % 3];
  if (info.shape === 'door') return away;
  if (info.shape === 'trapdoor') return away | (upper ? 4 : 0);
  if (info.shape === 'gate') return (away + 3) % 4;
  if (info.shape === 'rail') return railChoice(info) ? railShapes(info)[railChoice(info) - 1] : look % 2 ? 0 : 1;
  if (info.shape === 'cocoa') return (info.data & 12) | HEADING[((clicked < 0 ? look : (clicked + 2) % 4) + spin) % 4];
  if (info.shape === 'lever') {                                           // floor and ceiling: along the look; R turns
    if (clicked >= 0) return [1, 3, 2, 4][(clicked + spin) % 4];
    const along = (look + spin) % 2;
    return fy > 0 ? (along ? 5 : 6) : (along ? 7 : 0);
  }
  if (info.shape === 'button') return clicked < 0 ? (fy > 0 ? 1 : 0) : SIDES_ROUND[(clicked + spin) % 4];
  if (/torch/.test(name)) return clicked < 0 ? 5 : [1, 3, 2, 4][(clicked + spin) % 4];
  if (/^(ladder|wall_sign|wall_banner)$/.test(name)) return SIDES_ROUND[out];
  return info.turns[spin % info.turns.length];
}

// A door or a bed is two blocks: what goes where.
function partsOf(info, cell, data) {
  const first = { cell, data, info, join: info.shape === 'rail' && !railChoice(info) };
  if (info.shape === 'door') return [first, { cell: [cell[0], cell[1] + 1, cell[2]], data: 8, info }];
  if (info.shape !== 'bed') return [first];
  const way = HORIZONTAL[data & 3];
  return [first, { cell: cell.map((v, k) => v + way[k]), data: data | 8, info: info.other || info }];
}

// ---- using the mouse -------------------------------------------------------
function lookedAt() {
  const info = hotbar[slot], bucket = !info || info.shape === 'liquid';
  const skip = bucket ? null : i => infoOf(i)?.shape === 'liquid';
  if (gameView) return pick(...mouseAt, Infinity, skip, true);    // whatever is under the cursor
  return pick(canvas.clientWidth / 2, canvas.clientHeight / 2, prefs.reach, skip, true);
}

function setCursor(hit) {
  const at = hit ? JSON.stringify([hit.x, hit.y, hit.z, hit.boxes]) : '';
  if (at === cursorAt) return;
  for (const line of cursor || []) { gl.deleteVertexArray(line.vao); gl.deleteBuffer(line.buffer); }
  cursor = hit ? hit.boxes.filter(box => !box.opts?.uv || box.opts.outline).map(box =>       // not the little fittings
    outline([hit.x, hit.y, hit.z].map((v, k) => v + box[k] - 0.003), [0, 1, 2].map(k => box[k + 3] - box[k] + 0.006),
            [0.02, 0.02, 0.02], 'cursor', null)) : null;
  cursorAt = at;
  dirty = true;
}
function aim3d() {
  const hit = lookedAt();
  setCursor(hit);
  setArrow(hit);
  placeGhost(hit);
}

// Which way the block in hand would face if it went down now, shown as arrows in the space it would fill.
let facingArrow = null;
const COMPASS = [[0,0,-1], [1,0,0], [0,0,1], [-1,0,0]];                  // north, east, south, west
const ROUND = [[1,0,0], [0,0,1], [-1,0,0], [0,0,-1]];                    // east, south, west, north
function facingWays(info, data) {
  const name = info.name || '', both = way => way ? [way, way.map(v => -v)] : [];
  if (info.facing === 'six' || info.facing === 'four' || /^(ladder|wall_sign|wall_banner)$/.test(name)) return [WALLS[data & 7]];
  if (info.facing === 'pumpkin' || ['bed', 'gate', 'cocoa'].includes(info.shape)) return [HORIZONTAL[data & 3]];
  if (info.shape === 'hopper') return [WALLS[data & 7]];
  if (name === 'tripwire_hook') return [HORIZONTAL[data & 3]];
  if (info.shape === 'vine') return HORIZONTAL.filter((_, side) => data & (1 << side));
  if (info.shape === 'stairs') return [[[1,0,0], [-1,0,0], [0,0,1], [0,0,-1]][data & 3]];     // the way they climb
  if (info.shape === 'door' || info.shape === 'trapdoor') return [ROUND[data & 3]];
  if (info.shape === 'repeater' || info.shape === 'comparator') return [COMPASS[data & 3]];
  if (info.shape === 'log') return both([[0,1,0], [1,0,0], [0,0,1]][(data & 12) >> 2]);
  if (info.shape === 'anvil') return both(data & 1 ? [1,0,0] : [0,0,1]);
  if (info.shape === 'rail') return railChoice(info) ? RAIL_ENDS[data].map(end => COMPASS[end]) : [];
  if (info.shape === 'lever') {                        // on a wall: out of it; else where the handle leans when off
    const [out, long] = LEVER_SIDES[data & 7];
    return [(data & 7) >= 1 && (data & 7) <= 4 ? out : long.map(v => -v)];
  }
  if (info.shape === 'button') return [WALLS[data & 7]];
  if (/torch/.test(name)) return [[null, [1,0,0], [-1,0,0], [0,0,1], [0,0,-1], [0,1,0]][data & 7]];
  return [];
}
function setArrow(hit) {
  const info = hotbar[slot], cell = hit && info && turnable(info) ? placeCell(hit) : null;
  let next = null;
  if (cell && isFree(cell)) {
    const ways = facingWays(info, dataFor(info, hit)).filter(Boolean);
    const low = ['rail', 'repeater', 'comparator'].includes(info.shape) ? 0.2 : 0.5;
    if (ways.length) next = { at: [cell[0] + 0.5, cell[1] + low, cell[2] + 0.5], ways };
  }
  if (JSON.stringify(next) === JSON.stringify(facingArrow)) return;
  facingArrow = next;
  dirty = true;
}

function placeCell(hit) {
  const cell = [hit.x, hit.y, hit.z];
  const there = infoAt(cell)?.shape;                              // plants and running water are placed over
  if (there === 'cross' || (there === 'liquid' && spot(cell).data)) return cell;
  const next = cell.map((v, k) => v + hit.face[k]);
  return inside(next) ? next : null;
}
const isFree = cell => !spot(cell).id || ['cross', 'liquid'].includes(infoAt(cell)?.shape);

// What to write to break the block in "cell": the other half of a door or bed goes with it.
function broken(cell) {
  const here = spot(cell), shape = infoAt(cell)?.shape, out = [{ cell, id: 0, data: 0 }];
  if (shape === 'door') {
    const other = [cell[0], cell[1] + (here.data & 8 ? -1 : 1), cell[2]];
    if (spot(other).id === here.id) out.push({ cell: other, id: 0, data: 0 });
  }
  if (shape === 'bed') {
    const way = HORIZONTAL[here.data & 3], other = cell.map((v, k) => v + way[k] * (here.data & 8 ? -1 : 1));
    if (spot(other).id === here.id) out.push({ cell: other, id: 0, data: 0 });
  }
  return out;
}

async function ensureKind(info, data) {                          // a kind of block this map didn't have
  if (!addKind(info, data)) return;
  loading = true;
  try { await loadTextures(tile.palette); } finally { loading = false; }
}
function addKind(info, data) {                                   // true if its pictures are still to be loaded
  if (tile.lookup.has(info.id * 16 + data)) return false;
  const kind = { ...info, data };
  delete kind.turns;
  delete kind.other;
  const stocked = stockLayers.get(pictureKey(kind));         // loaded with the tile: nothing more to read
  if (stocked) for (const key of ['layers', 'textured', 'flame', 'pages', 'spray']) kind[key] = stocked[key];
  tile.palette.push(kind);
  tile.lookup.set(info.id * 16 + data, kind);
  return !stocked;
}

// Would a block like this stand where the player is?
function inTheWay(cell, shape, data) {
  const [x, y, z] = player.pos, low = [x - WIDTH, y, z - WIDTH], high = [x + WIDTH, y + TALL, z + WIDTH];
  return boxesOf(shape, data).some(b => [0, 1, 2].every(k => low[k] < cell[k] + b[k + 3] && high[k] > cell[k] + b[k]));
}

// Left click breaks (0), middle click takes (1), right click places (2).
async function use(button) {
  lastUse = performance.now();
  if (loading || lifted || !tile) return;
  const hit = lookedAt();
  if (!hit) return;
  if (button === 1) return pickBlock(hit);
  if (button === 0) {
    lastCell = [hit.x, hit.y, hit.z];
    lastUsed = 'break';
    return editCells(broken(lastCell));
  }
  if (!held.has(binds.sneak) && work(hit)) return;               // sneak to build against it instead
  const info = hotbar[slot], cell = info && placeCell(hit);
  if (!cell || !isFree(cell)) return;
  const parts = partsOf(info, cell, dataFor(info, hit));
  if (parts.some(p => !inside(p.cell) || !isFree(p.cell) || inTheWay(p.cell, p.info.shape, p.data))) return;
  for (const p of parts) await ensureKind(p.info, p.data);
  lastCell = cell;
  lastUsed = 'place';
  editCells(parts.map(p => ({ cell: p.cell, id: info.id, data: p.data, join: p.join })));
}

// Right-clicking a lever or button flips it, and a repeater steps through its delays.
function work(hit) {
  const cell = [hit.x, hit.y, hit.z], info = infoAt(cell);
  if (!info || !/^lever$|_button$|_repeater$/.test(info.name)) return false;
  const { data, owned } = spot(cell), repeater = /_repeater$/.test(info.name);
  if (owned) { toast(PREFAB_WARNING.replace('broken', 'changed'), true); return true; }
  editCells([{ cell, id: info.id, data: repeater ? (data + 4) & 15 : data ^ 8 }]);
  toast(repeater ? `Delay ${((data >> 2) + 1) % 4 + 1}` : `${niceName(info)}: ${data & 8 ? 'off' : 'on'}`);
  return true;
}

// Fill the box between the last block placed or broken and the one being looked at, the same way.
async function fillBox() {
  const hit = lookedAt(), info = hotbar[slot], place = lastUsed === 'place';
  if (loading || !hit || !lastCell || (place && !info)) return;
  if (place && ['door', 'bed'].includes(info.shape)) return toast(`Put ${niceName(info)}s down one at a time`);
  const target = place ? placeCell(hit) : [hit.x, hit.y, hit.z];
  if (!target) return;
  const low = target.map((v, k) => Math.min(v, lastCell[k])), high = target.map((v, k) => Math.max(v, lastCell[k]));
  if (low.reduce((n, v, k) => n * (high[k] - v + 1), 1) > FILL_LIMIT) return toast(`At most ${FILL_LIMIT.toLocaleString()} blocks at once`);
  const data = place ? dataFor(info, hit) : 0;
  if (place) await ensureKind(info, data);
  const list = [];
  for (let y = low[1]; y <= high[1]; y++) for (let z = low[2]; z <= high[2]; z++) for (let x = low[0]; x <= high[0]; x++) {
    const cell = [x, y, z];
    if (!place) { if (spot(cell).id) list.push(...broken(cell)); }
    else if (inside(cell) && isFree(cell) && !inTheWay(cell, info.shape, data)) {
      list.push({ cell, id: info.id, data, join: info.shape === 'rail' && !railChoice(info) });
    }
  }
  lastCell = target;
  editCells(list);
}

// ---- making the change -----------------------------------------------------
// Run "work" with another tile of a whole map in the open one's place, so the block rules act on it. Null is the
// open tile itself. "work" must not wait for anything.
function inTile(other, work) {
  if (!other) return work();
  const open = tile;
  tile = { ...other, lookup: open.lookup, palette: open.palette };
  try { return work(); } finally { tile = open; }
}

// The blocks that "list", given in the open tile's own places, changes there: rails, water and redstone included.
function changesFor(list) {
  const changes = new Map();                    // block index -> [number, data]
  const rails = [];                             // rails laid, to be joined to their neighbours
  let owned = false;
  for (const { cell, id, data, join } of list) {
    if (!inBox(cell)) continue;
    const i = indexOf(cell);
    if (tile.owner.has(i)) owned = true;
    else if (!changes.has(i)) {
      changes.set(i, [id, data]);
      if (join) rails.push(i);
    }
  }
  if (owned) toast(PREFAB_WARNING, true);
  flow(changes);
  const kinds = kindsById();
  joinRails(changes, rails, kinds);
  power(changes, kinds);
  return changes;
}

async function editCells(list) {
  if (tile.world) list = tile.world.reachable(list);
  // in a whole map each block goes to the tile it lands in, counted that tile's way round
  const shares = around ? await around.share(list) : [{ to: null, list }];
  const made = shares.map(({ to, list }) => ({ to, changes: inTile(to, () => changesFor(list)) }));
  const pairs = made.flatMap(({ to, changes }) => inTile(to, () =>
    [...changes].flatMap(([i, after]) => [[tile.ids[i], nibbleAt(tile.data, i)], after])));
  if (around) await around.learnTurns(pairs);
  await settledKinds(new Map((around ? around.turned(pairs) : pairs).map((pair, n) => [n, pair])), kindsById());
  const cells = made.flatMap(({ to, changes }) => inTile(to, () => {
    const out = [], [sx, , sz] = tile.size;
    for (const [i, [id, data]] of changes) {
      if (tile.world && !tile.world.has(i % sx, Math.floor(i / sx) % sz)) continue;      // water that ran out of what is loaded
      const before = [tile.baseIds[i], nibbleAt(tile.baseData, i)];
      if (before[0] === id && before[1] === data) continue;
      const key = `${i % sx},${Math.floor(i / (sx * sz))},${Math.floor(i / sx) % sz}`;
      out.push({ to, i, key, before, after: [id, data], had: tile.edited[key] });
    }
    return out;
  }));
  if (!cells.length) return;
  const change = stepped({ cells });
  past.push(change);
  future = [];
  applyCells(change, false);
}

// ---- water and lava --------------------------------------------------------
// As in Minecraft: a source (data 0) falls, then spreads out over what holds it, thinner each block (water seven
// blocks, lava three). Data 1 to 7 is how thin, 8 is falling. It settles at once, as part of the same change.
const WATER = { name: 'water', flowing: 8, still: 9, step: 1 }, LAVA = { name: 'lava', flowing: 10, still: 11, step: 2 };
const liquidOf = id => id === 8 || id === 9 ? WATER : id === 10 || id === 11 ? LAVA : null;

// Kinds of block the change brings that the map didn't have yet, loaded all at once.
async function settledKinds(changes, kinds) {
  let added = false;
  for (const [id, data] of changes.values()) {
    if (!id || tile.lookup.has(id * 16 + data)) continue;
    const liquid = liquidOf(id);
    let known = kinds.get(id);
    if (liquid) {
      const any = tile.palette.find(p => liquidOf(p.id) === liquid) || blockList?.find(b => b.name === liquid.name);
      known = any && { ...any, id, name: id === liquid.flowing ? `flowing_${liquid.name}` : liquid.name };
    } else if (known?.shape === 'rail' && data & 8 && known.other) known = known.other;
    if (known) added = addKind(known, data) || added;
  }
  if (!added) return;
  loading = true;
  try { await loadTextures(tile.palette); } finally { loading = false; }
}

// Every kind of block known, by its number.
function kindsById() {
  const kinds = new Map();
  for (const info of [...(blockList || []), ...tile.palette]) if (!kinds.has(info.id)) kinds.set(info.id, info);
  return kinds;
}

// What the blocks will be once "changes" are made: how to look around in that.
function after(changes, kinds) {
  const [sx, sy, sz] = tile.size, layer = sx * sz;
  const at = i => changes.get(i) || [tile.ids[i], nibbleAt(tile.data, i)];
  const step = (i, x, y, z) => {                              // the block that far from i, or -1 off the map
    const a = i % sx + x, b = Math.floor(i / layer) + y, c = Math.floor(i / sx) % sz + z;
    return a >= 0 && b >= 0 && c >= 0 && a < sx && b < sy && c < sz ? (b * sz + c) * sx + a : -1;
  };
  const name = i => i < 0 ? '' : kinds.get(at(i)[0])?.name || '';
  const solid = i => i >= 0 && !!at(i)[0] && isSolid(kinds.get(at(i)[0]));
  const around = i => [[0, 0, -1], [1, 0, 0], [0, 0, 1], [-1, 0, 0], [0, 1, 0], [0, -1, 0]].map(d => step(i, ...d)).filter(j => j >= 0);
  return { at, step, name, solid, around };
}

// ---- rails -----------------------------------------------------------------
// A rail has two ends (0 north, 1 east, 2 south, 3 west), and its data says which. As in Minecraft, a rail that
// is laid turns to meet the rails beside it, and they turn to meet it if they have an end to spare.
const RAIL_ENDS = [[0, 2], [3, 1], [3, 1], [3, 1], [0, 2], [0, 2], [2, 1], [2, 3], [0, 3], [0, 1]];
function joinRails(changes, laid, kinds) {
  if (!laid.length) return;
  const { at, step, name } = after(changes, kinds);
  const rail = i => i >= 0 && /rail$/.test(name(i));
  const ends = i => RAIL_ENDS[name(i) === 'rail' ? at(i)[1] : at(i)[1] & 7] || [0, 2];
  const beside = (i, way) => {                                 // the rail that way: level, a step up or a step down
    const [dx, dz] = SIDEWAYS[way];
    return [0, 1, -1].map(dy => step(i, dx, dy, dz)).find(rail) ?? -1;
  };
  const joined = i => ends(i).filter(way => { const j = beside(i, way); return j >= 0 && ends(j).includes((way + 2) % 4); });
  const lay = (i, ways) => {
    if (!ways.length || tile.owner.has(i)) return;
    const [a, b = (a + 2) % 4] = ways, curved = name(i) === 'rail';
    let shape = a % 2;                                         // 0 north-south, 1 east-west
    if (curved && (a + b) % 2) {
      shape = ways.includes(2) ? (ways.includes(1) ? 6 : 7) : (ways.includes(1) ? 9 : 8);
    } else {
      const high = ways.find(way => way % 2 === a % 2 && step(beside(i, way), 0, -1, 0) >= 0
                             && Math.floor(beside(i, way) / (tile.size[0] * tile.size[2])) > Math.floor(i / (tile.size[0] * tile.size[2])));
      if (high !== undefined) shape = [4, 2, 5, 3][high];       // climbing that way
    }
    const [id, data] = at(i), value = curved ? shape : (data & 8) | shape;
    if (value !== data) changes.set(i, [id, value]);
  };
  for (const i of laid) {
    if (!rail(i)) continue;
    const near = [0, 1, 2, 3].flatMap(way => {
      const j = beside(i, way);
      if (j < 0) return [];
      const facing = ends(j).includes((way + 2) % 4);
      return facing || joined(j).length < 2 ? [{ way, j, facing }] : [];
    }).sort((a, b) => b.facing - a.facing).slice(0, 2);
    if (!near.length) continue;
    lay(i, near.map(n => n.way));
    for (const { way, j } of near) {
      const back = (way + 2) % 4, kept = joined(j).filter(e => e !== back);
      if (kept.length < 2) lay(j, [...kept, back]);
    }
  }
}

// ---- redstone --------------------------------------------------------------
// The signal starts at 15 beside a torch, a block of redstone or a switch that is on, and loses one for each
// block of wire. The wire keeps its strength in its data, so the map is saved showing it. Lamps and repeaters
// that are wired up switch with it. (Torches don't switch off, and nothing is delayed: this is not a whole
// redstone simulator.)
const REDSTONE = /redstone|lever|_button|pressure_plate|repeater|comparator|detector_rail|golden_rail|activator_rail/;
const POINTS = [[0, 0, -1], [1, 0, 0], [0, 0, 1], [-1, 0, 0]];      // a repeater's way out, by its data
// what a lamp or repeater counts as being wired to it
const WIRING = /^(redstone_wire|redstone_torch|redstone_block|lever|unpowered_repeater|powered_repeater)$|_button$|pressure_plate$/;
function power(changes, kinds) {
  const { at, step, name, solid, around } = after(changes, kinds);
  const was = i => kinds.get(tile.ids[i])?.name || '';
  const near = [...changes.keys()].flatMap(i => [i, ...around(i)]);
  if (!near.some(i => REDSTONE.test(name(i)) || REDSTONE.test(was(i)))) return;
  const idOf = wanted => [...kinds.values()].find(k => k.name === wanted)?.id;
  const wire = i => i >= 0 && name(i) === 'redstone_wire';
  const front = i => step(i, ...POINTS[at(i)[1] & 3]), back = i => step(i, ...POINTS[(at(i)[1] + 2) & 3]);
  const driver = i => /^powered_(repeater|comparator)$/.test(name(i));
  const gives = (j, to) => {                                   // does the block at j power what is at "to"?
    const what = name(j), data = at(j)[1];
    if (what === 'redstone_torch' || what === 'redstone_block') return true;
    if (/^lever$|_button$/.test(what)) return !!(data & 8);
    if (/pressure_plate$/.test(what)) return data > 0;
    if (what === 'detector_rail') return !!(data & 8);
    return driver(j) && front(j) === to;
  };
  // a solid block is charged by a torch under it, a repeater into it, or a switch that is on beside it
  const charged = j => solid(j) && (name(step(j, 0, -1, 0)) === 'redstone_torch'
    || around(j).some(k => driver(k) ? front(k) === j : /^lever$|_button$|pressure_plate$/.test(name(k)) && gives(k, j)));
  const links = i => SIDEWAYS.flatMap(([dx, dz]) => {          // the wire this wire leads to
    const beside = step(i, dx, 0, dz);
    if (beside < 0) return [];
    if (wire(beside)) return [beside];
    const other = solid(beside) ? (!solid(step(i, 0, 1, 0)) && step(beside, 0, 1, 0)) : step(beside, 0, -1, 0);
    return wire(other) ? [other] : [];
  });

  for (let round = 0, moved = true; moved && round < 8; round++) {
    moved = false;
    const reach = [...changes.keys()].flatMap(i => [i, ...around(i)]);
    const network = new Set([...reach, ...reach.flatMap(around)].filter(wire));
    for (const i of network) for (const j of links(i)) network.add(j);            // the set grows as it is walked
    const level = new Map(), queues = Array.from({ length: 16 }, () => []);
    for (const i of network) if (around(i).some(j => gives(j, i) || charged(j))) { level.set(i, 15); queues[15].push(i); }
    for (let strength = 15; strength > 1; strength--) for (const i of queues[strength]) {
      for (const j of links(i)) if ((level.get(j) || 0) < strength - 1) { level.set(j, strength - 1); queues[strength - 1].push(j); }
    }
    for (const i of network) {
      const value = level.get(i) || 0;
      if (value !== at(i)[1] && !tile.owner.has(i)) changes.set(i, [at(i)[0], value]);
    }
    // what the signal drives
    const signal = j => wire(j) && at(j)[1] > 0;
    const around2 = [...new Set([...changes.keys(), ...network].flatMap(i => [i, ...around(i)]))];
    for (const i of around2) {
      if (tile.owner.has(i)) continue;
      const what = name(i), [id, data] = at(i);
      let fed, wired, next = null;
      if (/redstone_lamp$|^(golden|activator)_rail$/.test(what)) {
        fed = around(i).some(j => signal(j) || gives(j, i) || charged(j));
        wired = around(i).some(j => WIRING.test(name(j)) || WIRING.test(was(j)));
        const on = what === 'lit_redstone_lamp' || (/rail/.test(what) && !!(data & 8));
        if (fed === on || (!fed && !wired)) continue;
        next = /rail/.test(what) ? [id, fed ? data | 8 : data & 7] : [idOf(fed ? 'lit_redstone_lamp' : 'redstone_lamp'), 0];
      } else if (/_repeater$/.test(what)) {
        const from = back(i);
        if (from < 0) continue;
        fed = signal(from) || gives(from, i) || charged(from);
        wired = WIRING.test(name(from)) || WIRING.test(was(from));
        if (fed === (what === 'powered_repeater') || (!fed && !wired)) continue;
        next = [idOf(fed ? 'powered_repeater' : 'unpowered_repeater'), data];
      } else continue;
      if (next[0] === undefined) continue;
      changes.set(i, next);
      moved = true;
    }
  }
}

function flow(changes) {
  const [sx, sy, sz] = tile.size, layer = sx * sz;
  const at = i => changes.get(i) || [tile.ids[i], nibbleAt(tile.data, i)];
  const sides = i => {
    const x = i % sx, z = Math.floor(i / sx) % sz;
    return [x > 0 && i - 1, x < sx - 1 && i + 1, z > 0 && i - sx, z < sz - 1 && i + sx].filter(j => j !== false);
  };
  const above = i => i + layer < layer * sy ? i + layer : -1, below = i => i - layer;
  const washable = i => ['cross', 'torch', 'fire', 'wire'].includes(tile.lookup.get(at(i)[0] * 16 + at(i)[1])?.shape);
  // Only taking liquid away lets it drain. Otherwise it just runs further: the map's own water stays as it is.
  const drain = [...changes].some(([i, [id]]) => liquidOf(tile.ids[i]) && liquidOf(tile.ids[i]) !== liquidOf(id));
  const queue = [], made = new Set();
  const wake = i => queue.push(i, ...sides(i), ...[above(i), below(i)].filter(j => j >= 0));
  for (const i of changes.keys()) wake(i);

  const spreads = (i, liquid) => {              // does the liquid at i run sideways?
    const under = below(i);
    if (under < 0) return true;
    const [id, data] = at(under);
    if (liquidOf(id) === liquid) return !data;  // over a source yes, down a fall no
    return !!id && !washable(under);
  };
  for (let steps = 0; queue.length && steps < 40000; steps++) {
    const i = queue.shift();
    const [id, data] = at(i), own = liquidOf(id);
    if (tile.owner.has(i) || (own && !data) || (id && !own && !washable(i))) continue;
    if (own && !drain && !made.has(i)) continue;
    let best = null;                            // [liquid, level]
    const over = above(i) >= 0 && liquidOf(at(above(i))[0]);
    if (over) best = [over, 8];
    else {
      let sources = 0;
      for (const j of sides(i)) {
        const [other, value] = at(j), liquid = liquidOf(other);
        if (!liquid) continue;
        if (liquid === WATER && !value) sources++;
        if (!spreads(j, liquid)) continue;
        const level = (value & 8 ? 0 : value) + liquid.step;
        if (level <= 7 && (!best || level < best[1])) best = [liquid, level];
      }
      const under = below(i);
      if (sources >= 2 && under >= 0 && at(under)[0] && (!liquidOf(at(under)[0]) || !at(under)[1])) best = [WATER, 0];
    }
    if (!best) {
      if (own) { changes.set(i, [0, 0]); wake(i); }
      continue;
    }
    const [liquid, level] = best, number = level ? liquid.flowing : liquid.still;
    if (own && id === number && data === level) continue;
    changes.set(i, [number, level]);
    made.add(i);
    wake(i);
  }
}

// Make a block change, or take it back. Only the squares of the map it touches are drawn again.
async function applyCells({ cells }, back) {
  if (tile.world) return tile.world.apply(cells, back);
  const stale = new Set(), farStale = new Set(), touched = new Set();
  const write = (ids, data, i, id, value) => {
    const half = i >> 1;
    ids[i] = id;
    data[half] = i & 1 ? (data[half] & 0xF0) | value : (data[half] & 0x0F) | (value << 4);
  };
  for (const c of cells) {
    const target = c.to || tile, [sx, , sz] = target.size, across = Math.ceil(sx / CHUNK);
    const [id, value] = back ? c.before : c.after;
    write(target.baseIds, target.baseData, c.i, id, value);
    write(target.ids, target.data, c.i, id, value);
    const x = c.i % sx, z = Math.floor(c.i / sx) % sz;
    if (!c.to) {
      for (const [nx, nz] of [[x, z], [x - 1, z], [x + 1, z], [x, z - 1], [x, z + 1], [x - 1, z - 1], [x + 1, z - 1], [x - 1, z + 1], [x + 1, z + 1]]) {
        if (nx >= 0 && nz >= 0 && nx < sx && nz < sz) stale.add(Math.floor(nz / CHUNK) * across + Math.floor(nx / CHUNK));
      }
    }
    around?.mirror(c.to, [x, Math.floor(c.i / (sx * sz)), z], id, value, farStale);
    if (!touched.has(target)) { target.edited = { ...target.edited }; touched.add(target); }
    const entry = back ? c.had : c.after;
    if (entry) target.edited[c.key] = entry; else delete target.edited[c.key];
  }
  touched.forEach(saveBlocks);
  loading = true;
  try {
    await buildMesh([...stale]);
    if (farStale.size) await around.remesh(farStale);
    lampsStale = shadow.stale = dirty = true;
  } finally { loading = false; }
  showPicked();
}

const waitingSaves = new Map();                 // map -> its newest blocks, not on their way yet
function saveBlocks(target) {
  const key = `${target.group}/${target.id}`, waits = waitingSaves.has(key);
  waitingSaves.set(key, { group: target.group, id: target.id, blocks: target.edited });
  if (waits) return;                             // the save that waits already takes these along
  saving = saving.then(() => { const body = waitingSaves.get(key); waitingSaves.delete(key); return request('/api/setblocks', body); })
    .catch(error => status(`Could not save the blocks: ${error.message}`, undefined, true));
}

// ---- keys and mouse --------------------------------------------------------
// These listen ahead of everything else, so nothing of the other modes acts while building.
addEventListener('keydown', e => {
  if ($('keys').open) return;
  const typing = e.target.matches('input:not([type=checkbox]):not([type=range]), select, textarea');
  if (!building) {
    if (typing || flying || !tile || e.repeat || !pressed(e, 'build')) return;
    e.preventDefault();
    e.stopPropagation();
    return enterBuild();
  }
  e.stopPropagation();
  if (typing) {
    if (e.code === 'Escape') { e.preventDefault(); lockMouse(); }
    return;
  }
  if (/^F\d+$/.test(e.code)) return;                             // full screen, reload and the like
  e.preventDefault();
  const digit = /^Digit([1-9])$/.exec(e.code)?.[1];
  if (!$('inventory').hidden) {
    if (pressed(e, 'inventory') || e.code === 'Escape') lockMouse();
    else if (digit) { if (hovered) putInSlot(hovered, digit - 1); else takeSlot(digit - 1); }
    return;
  }
  if (!$('pause').hidden) {
    if (pressed(e, 'build')) leaveBuild();
    else if (e.code === 'Escape' && !e.repeat && performance.now() - menuAt > 200) lockMouse();
    return;
  }
  if (!locked() && ['forward', 'back', 'left', 'right', 'jump'].some(id => pressed(e, id))) lockMouse();   // moving takes it back
  if (pressed(e, 'undo')) return void undo();
  if (pressed(e, 'redo')) return void redo();
  if (e.code === 'Escape') return void (e.repeat || showPause());
  if (pressed(e, 'build')) return leaveBuild();
  if (pressed(e, 'inventory')) return openInventory();
  if (digit) return takeSlot(digit - 1);
  if (selectionKey(e)) return;
  if (pressed(e, 'region')) return void (e.repeat || makeRegion());     // regions.js: your own maps. After Ctrl+V, which pastes
  if (pressed(e, 'rotate')) {
    const info = hotbar[slot];
    if (!info || !turnable(info)) return toast(info ? `The ${niceName(info)} looks the same every way` : 'Nothing in hand');
    spin = (spin + 1) % 420;                                     // a round of every number of ways there is
    if (info.shape !== 'rail') return toast('Turned: it will be placed the next way round');
    const choice = railChoice(info);
    return toast(choice ? `Rail: ${RAIL_NAMES[railShapes(info)[choice - 1]]}` : 'Rail: joins up by itself');
  }
  if (pressed(e, 'fill')) return void fillBox();
  if (pressed(e, 'slower')) return changeSpeed(-1);
  if (pressed(e, 'faster')) return changeSpeed(1);
  const code = codeOf(e);
  if (!e.repeat) {                                               // tapped twice quickly
    const twice = tapped.code === code && performance.now() - tapped.at < TAP_MS;
    if (twice && code === binds.jump) { player.flying = !player.flying; player.vel[1] = 0; }
    if (twice && code === binds.forward) player.sprinting = true;
    tapped = { code, at: twice ? 0 : performance.now() };
  }
  held.add(code);
}, true);

addEventListener('mousemove', e => {
  if (gameView && e.target === canvas) mouseAt = [e.offsetX, e.offsetY];
  if (!building || !locked() || Math.abs(e.movementX) > 300 || Math.abs(e.movementY) > 300) return;
  const turn = 0.0007 * prefs.sens;
  camera.yaw -= e.movementX * turn;
  camera.pitch = clampPitch(camera.pitch + e.movementY * turn);
  placeCamera();
});
// Mouse buttons on the map are Build mode's alone. (Stopping the pointer events keeps the others off.)
for (const type of ['pointerdown', 'pointerup']) {
  addEventListener(type, e => { if (building && e.target === canvas) e.stopPropagation(); }, true);
}
addEventListener('mousedown', e => {
  if (!building || e.target !== canvas) return;
  e.preventDefault();
  e.stopPropagation();
  if (!gameView && !locked()) return lockMouse();
  if (gameView && !inMenu()) mouseAt = [e.offsetX, e.offsetY];
  if (e.button > 2) return;
  if (selectionClick(e.button)) return;                          // a paste in hand takes the click
  if (e.button !== 1) heldButton = e.button;                     // held down, it goes on
  use(e.button);
}, true);
addEventListener('mouseup', e => {
  if (!building) return;
  if (e.button === heldButton) heldButton = null;
}, true);
addEventListener('wheel', e => {
  if (!building || e.target !== canvas) return;
  e.preventDefault();
  e.stopPropagation();
  if (gameView) {                                              // the wheel moves the camera in and out
    camera.distance = Math.min(60, Math.max(8, Math.round(camera.distance) + Math.sign(e.deltaY) * 2));
    localStorage.setItem('gameDistance', camera.distance);
    placeCamera();
    return toast(`Camera distance ${camera.distance}`);
  }
  if (e.ctrlKey && !held.has(binds.forward)) changeSpeed(e.deltaY > 0 ? -1 : 1);       // not while sprinting
  else takeSlot(slot + (e.deltaY > 0 ? 1 : -1));
}, { capture: true, passive: false });
document.addEventListener('pointerlockchange', () => {
  if (!building) return;
  if (locked()) $('pause').hidden = $('inventory').hidden = $('resumeHint').hidden = true;
  else if ($('inventory').hidden) showPause();
});

// ---- buttons and sliders ---------------------------------------------------
$('buildMode').onclick = () => { $('buildMode').blur(); enterBuild(); };
$('game').onclick = () => { $('game').blur(); enterBuild(true); };
$('resume').onclick = () => { $('resume').blur(); lockMouse(); };
$('leave').onclick = () => { $('leave').blur(); leaveBuild(); };
$('pauseKeys').onclick = () => $('keybinds').onclick();
$('blockSearch').oninput = showBlocks;
for (const box of $('pause').querySelectorAll('[data-for]')) box.onchange = () => { $(box.dataset.for).click(); box.blur(); syncBoxes(); };
for (const [id, name] of [['bSpeed', 'speed'], ['bReach', 'reach'], ['bFov', 'fov'], ['bSens', 'sens']]) {
  $(id).oninput = () => {
    prefs[name] = +$(id).value;
    if (name === 'fov') { FOV = prefs.fov * Math.PI / 180; dirty = true; }
    savePrefs();
  };
}
for (const box of $('pause').querySelectorAll('[data-pref]')) {
  box.onchange = () => {
    prefs[box.dataset.pref] = box.checked;
    box.blur();
    savePrefs();
    if (box.dataset.pref === 'full') (box.checked ? fillScreen : leaveScreen)();
  };
}
$('blocksReset').onclick = () => {
  $('blocksReset').blur();
  if (tile.world) return tile.world.reset();
  if (!loading && Object.keys(tile.edited).length) commit({ moved: tile.moved, copies: tile.copies, edited: {} });
};
