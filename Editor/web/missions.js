// Missions, on demand: what can be set in the open map, or only at the spot picked in Prefab mode.
let hereFor = '';

function el(tag, text, attributes = {}) {
  const node = Object.assign(document.createElement(tag), attributes);
  if (text !== undefined) node.textContent = text;
  return node;
}

const mobLabel = entry => entry.startsWith('mob:') ? entry.slice(4) : entry;

function mobsEditor(data, slot, save) {
  const box = el('div'), now = slot.chosen || slot.game;
  const line = el('div', undefined, { className: 'chips' });
  const set = only => save(only.length ? { only, density: now?.density ?? null } : null);
  line.append(el('span', slot.chosen ? 'Your mobs: ' : slot.game ? 'Game’s mobs: ' : 'Same as the mission’s usual mobs'));
  for (const entry of now?.only || []) {
    const inside = data.groups[entry];
    const chip = el('button', `${mobLabel(entry)} ✕`, { title: inside ? inside.join(', ') : 'Take out' });
    chip.onclick = () => set(now.only.filter(e => e !== entry));
    line.append(chip);
  }
  const add = el('select');
  add.append(el('option', '+ add mobs', { value: '' }));
  const groups = el('optgroup', undefined, { label: 'This mission’s mixes' });
  groups.append(...Object.entries(data.groups).filter(([id]) => !id.startsWith('devkit-'))
    .map(([id, types]) => el('option', `${id} (${types.join(', ') || 'none'})`, { value: id })));
  const single = el('optgroup', undefined, { label: 'One kind of mob' });
  single.append(...data.types.map(type => el('option', type, { value: `mob:${type}` })));
  add.append(groups, single);
  // The first pick replaces the game's mix; later ones join it.
  add.onchange = () => set([...new Set([...(slot.chosen?.only || []), add.value])]);
  line.append(add);
  const density = el('input', undefined, { type: 'number', min: 0, max: 10, step: 0.1, value: now?.density ?? '',
                                           placeholder: 'usual', disabled: !slot.chosen });
  density.onchange = () => save({ only: slot.chosen.only, density: density.value });
  const amount = el('label', 'How many (1 is normal) ');
  amount.append(density);
  line.append(amount);
  if (slot.chosen) {
    const back = el('button', 'Back to the game’s');
    back.onclick = () => save(null);
    line.append(back);
  }
  box.append(line);
  return box;
}

// One select of everything that can be asked for: the mission's mixes, single kinds, and what is there now.
function mobSelect(data, value) {
  const select = el('select');
  const groups = el('optgroup', undefined, { label: 'This mission’s mixes' });
  groups.append(...Object.entries(data.groups).filter(([id]) => !id.startsWith('devkit-'))
    .map(([id, types]) => el('option', `${id} (${types.join(', ') || 'none'})`, { value: id })));
  const single = el('optgroup', undefined, { label: 'One kind of mob' });
  single.append(...data.types.map(type => el('option', type, { value: `mob:${type}` })));
  select.append(groups, single);
  if (!(value in data.groups) && !data.types.includes(value.slice(4))) select.append(el('option', value, { value }));
  select.value = value;
  return select;
}

// An arena's waves, or the one lot of mobs an objective calls up.
function fightEditor(data, fight, save) {
  const box = el('div', undefined, { className: 'fight' });
  const now = fight.chosen || fight.game;
  const change = edit => { const next = structuredClone(now); edit(next); save(next); };
  box.append(el('b', fight.label + (fight.chosen ? ' · changed' : '')));
  now.forEach((wave, i) => {
    const row = el('div', undefined, { className: 'chips' });
    row.append(el('span', fight.waves ? `wave ${i + 1}:` : 'mobs:'));
    if (Array.isArray(wave)) {
      const count = el('input', undefined, { type: 'number', min: 1, max: 50, value: wave[0], title: 'How many times' });
      count.onchange = () => change(next => { next[i][0] = +count.value || 1; });
      const mob = mobSelect(data, wave[1]);
      mob.onchange = () => change(next => { next[i][1] = mob.value; });
      row.append(count, el('span', '×'), mob);
    } else {
      row.append(el('span', `${(wave.groups || []).join(', ')} (kept as the game has it)`));
    }
    if (fight.waves && now.length > 1) {
      const out = el('button', '✕', { title: 'Take out this wave' });
      out.onclick = () => change(next => next.splice(i, 1));
      row.append(out);
    }
    box.append(row);
  });
  const row = el('div', undefined, { className: 'chips' });
  if (fight.waves && now.length < 40) {
    const more = el('button', '+ wave');
    more.onclick = () => change(next => next.push(structuredClone(next[next.length - 1])));
    row.append(more);
  }
  if (fight.chosen) {
    const back = el('button', 'Back to the game’s');
    back.onclick = () => save(null);
    row.append(back);
  }
  box.append(row);
  return box;
}

// The number of the marked area that is picked, or null.
const pickedRegion = () => picked?.startsWith('region:') ? +picked.slice(7) : null;

function drawHere(data, ask) {
  const box = $('here'), number = pickedRegion();
  if (!data.mission) return box.replaceChildren();
  const saver = key => async choice => {
    try {
      data = await request('/api/here', { ...ask, key, choice });
      drawHere(data, ask);
      if (key.startsWith('spot:')) {                     // the spot's name is what the map shows
        const n = +key.slice(5);
        tile.spots ||= {};
        if (choice) tile.spots[n] = choice; else delete tile.spots[n];
        tile.regions[n].name = choice ? choice.mob : data.spot?.game || '';
        buildOutlines();
      }
      status('Saved. Drawing it…');
      await redrawModels();                              // the mobs and chests shown follow the choice
      status('Saved. Build mod to use it in game.');
    } catch (error) {
      status(`Not saved: ${error.message}`, undefined, true);
    }
  };
  const title = text => el('b', text, { className: 'heading' });
  const out = [title(number === null ? `In ${data.mission}, this map` : `At this spot (${data.mission})`)];
  if (data.spot) {
    const row = el('div', undefined, { className: 'chips' });
    const select = el('select');
    select.append(el('option', data.spot.game ? `the game’s: ${data.spot.game}` : 'any mob (as the game has it)', { value: '' }),
                  ...data.types.map(type => el('option', `only ${type}`, { value: type })));
    select.value = data.spot.chosen || '';
    const many = document.createElement('select');              // how many, where the place is a wide area
    for (let n = 1; n <= 12; n++) many.append(el('option', `how many: ${n}`, { value: n }));
    many.value = data.spot.count;
    many.style.display = data.spot.wide && data.spot.chosen ? '' : 'none';
    select.onchange = many.onchange = () => saver(data.spot.key)(select.value ? { mob: select.value, count: +many.value } : null);
    row.append(el('span', 'Mob spawning here:'), select);
    out.push(row);
  }
  for (const reward of data.rewards) {
    const row = el('div', undefined, { className: 'chips' });
    const select = el('select');
    select.append(el('option', 'the game’s chest', { value: '' }),
                  ...reward.choices.map(([asset, name]) => el('option', name, { value: asset })));
    select.value = reward.chosen || '';
    select.onchange = () => saver(reward.key)(select.value || null);
    row.append(el('span', `Reward chest (${reward.label}):`), select);
    out.push(row);
  }
  if (data.fights.length) {
    if (number !== null) out.push(el('p', 'This spot is part of:'));
    out.push(...data.fights.map(fight => fightEditor(data, fight, saver(fight.key))));
  }
  for (const part of data.sections) {
    const block = el('div', undefined, { className: 'part' });
    block.append(el('span', `Mobs in section “${part.label}”, which may use this map:`),
                 mobsEditor(data, part, saver(part.key)));
    out.push(block);
  }
  if (data.usual) {
    const usual = el('details');
    usual.append(el('summary', 'The whole mission’s usual mobs'), mobsEditor(data, data.usual, saver('default')));
    out.push(usual);
  }
  if (data.note) out.push(el('p', data.note));
  if (number !== null && out.length === 1) out.push(el('p', 'Nothing about mobs or chests can be set at this spot.'));
  box.replaceChildren(...out);
}

// A chest built into the map: which kind it is.
async function showChest(ask, key, wanted) {
  $('here').replaceChildren();
  if (!key.startsWith('object:')) return;
  try {
    const { chest } = await request('/api/chest', { ...ask, key });
    if (!chest || wanted !== hereFor) return;
    const select = el('select');
    select.append(el('option', `the game’s: ${chest.choices.find(c => c[0] === chest.game)[1]}`, { value: '' }),
                  ...chest.choices.filter(c => c[0] !== chest.game).map(([kind, name]) => el('option', name, { value: kind })));
    select.value = chest.chosen || '';
    select.onchange = async () => {
      select.disabled = true;
      try {
        await saving;
        await request('/api/chest', { ...ask, key, kind: select.value || null });
        tile.chestKinds ||= {};
        if (select.value) tile.chestKinds[key] = { kind: select.value }; else delete tile.chestKinds[key];
        status('Saved. Drawing the new chest…');
        await redrawModels();
        status('Saved. Build mod to use it in game.');
      } catch (error) {
        status(`Not saved: ${error.message}`, undefined, true);
      }
      select.disabled = false;
    };
    const row = el('div', undefined, { className: 'chips' });
    row.append(el('span', chest.hidden ? 'This hidden chest is a:' : 'This chest is a:'), select);
    $('here').replaceChildren(row, el('p', 'Copies of it change with it.'));
  } catch (error) {
    $('here').replaceChildren(el('p', `Could not read the chest: ${error.message}`));
  }
}

// Called whenever something is picked: fetch what can be set there.
async function showHere() {
  if (!tile) return $('here').replaceChildren();
  const ask = { group: tile.group, id: tile.id, region: pickedRegion(), mission: around?.mission };
  const wanted = JSON.stringify([ask, picked]);
  if (wanted === hereFor) return;
  hereFor = wanted;
  if (picked && ask.region === null) return showChest(ask, picked, wanted);
  $('here').replaceChildren(el('p', 'Reading the mission…'));        // never leave the last spot's boxes up
  try {
    const data = await request('/api/here', ask);
    if (wanted === hereFor) drawHere(data, ask);
  } catch (error) {
    $('here').replaceChildren(el('p', `Could not read the mission: ${error.message}`));
  }
}
// Typing and arrow keys in here are for these boxes, not for flying about.
$('here').addEventListener('keydown', e => e.stopPropagation());
