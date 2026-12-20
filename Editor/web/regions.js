// ---- regions made for a map of your own -----------------------------------
// [kind, what it's called, what it does, its outline's colour]
const REGION_KINDS = [
  ['', 'Choose a type…', 'Does nothing until it has a type.', [1, 1, 1]],
  ['mobs', 'Mobs standing here', 'These are here from the start.', [1, 0.3, 0.3]],
  ['fight', 'Fight (objective)', 'An objective: beat these mobs. Fights come in the order you made them.', [1, 0.5, 0.1]],
  ['finish', 'End point', 'Reach it to complete the objective. Comes after any fights.', [0.3, 1, 0.4]],
  ['start', 'Player start', 'Where you appear. It replaces the one the map came with.', [0.35, 0.7, 1]],
  ['checkpoint', 'Checkpoint', 'Where you come back after falling or dying.', [0.7, 0.5, 1]],
  ['death', 'Death zone', 'Walking in here counts as falling out of the map.', [0.8, 0.1, 0.1]],
  ['chest', 'Reward chest (after a fight)', 'Step here: two zombies appear. Beat them and a wooden chest appears here. Not yet tried in the game.', [1, 0.9, 0.2]],
];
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
    $('regionTool').hidden = !ownMap();
    drawRegions();
    if (ownMap()) loadRegions();
  }
  return myRegions.map((region, i) => {
    const box = outline(region.pos, region.size, i === chosenRegion ? [1, 1, 1] : regionKind(region.kind)[3],
                        'region', regionLabel(region, i));
    box.open = () => chooseRegion(i);
    return box;
  });
}

function showRegionBoxes() { buildOutlines(); dirty = true; }

async function loadRegions() {
  const at = tile;
  try {
    const reply = await request('/api/regions', { group: at.group });
    if (tile !== at || reply.problem) return;
    myRegions = reply.regions;
    mobNames = reply.types;
    drawRegions();
    showRegionBoxes();
  } catch (error) {
    status(`Could not read the regions: ${error.message}`, undefined, true);
  }
}

// One save after another, so an older one can never land on top of a newer.
function keepRegions() {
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
