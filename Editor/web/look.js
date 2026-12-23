// ---- a map of your own: its name, story, objective words, loading picture, reward and modifiers ---------------------------------
// The map is started through Creeper Woods, so these replace Creeper Woods' words and loading picture while it is in
// the game. A box left empty keeps Creeper Woods' own words.
const LOOK_BOXES = { name: 'lookName', story_title: 'lookTitle', story: 'lookStory', finish: 'lookFinish', fight: 'lookFight' };
const LOOK_SIZE = [1920, 1080];
const TRIAL_BOXES = { rarity: 'trialRarity', type: 'trialType', speed: 'trialSpeed', player_enchant: 'trialPlayer',
                      mob_enchant: 'trialMob', mob_chance: 'trialChance', damage: 'trialDamage', health: 'trialHealth',
                      mob_speed: 'trialMobSpeed', emerald_health: 'trialEmerald', lives: 'trialLives',
                      replace_melee: 'trialMelee', replace_melee_chance: 'trialMeleeChance',
                      replace_ranged: 'trialRanged', replace_ranged_chance: 'trialRangedChance' };

function lookNote(text, bad) {
  $('lookNote').textContent = text;
  $('lookNote').style.color = bad ? '#ff8f8f' : '#9a9eac';
}

function showLook(look) {
  const sky = $('lookSky');
  if (look.skies && !sky.options.length) for (const name of look.skies) sky.add(new Option(name, name));
  if (look.sky) sky.value = look.sky;
  const music = $('lookMusic');
  if (look.skies && !music.options.length) music.add(new Option('None', '')), look.skies.forEach(name => music.add(new Option(name, name)));
  music.value = look.music || '';
  for (const [field, id] of Object.entries(LOOK_BOXES)) $(id).value = look[field] || '';
  for (const [field, id] of Object.entries(TRIAL_BOXES)) $(id).value = look.trial?.[field] ?? '';
  $('lookPic').hidden = !look.picture;
  $('lookNoPic').hidden = !look.picture;
  if (look.picture) $('lookPic').src = look.picture;
}

$('openLook').onclick = async () => {
  try {
    const reply = await request('/api/look', { group: tile.group });
    if (reply.problem) return status(reply.problem, undefined, true);
    showLook(reply.look);
    lookNote('');
    $('lookBox').showModal();
  } catch (error) { status(error.message, undefined, true); }
};
$('lookClose').onclick = () => $('lookBox').close();
$('lookBox').addEventListener('keydown', e => e.stopPropagation());       // typing here is not for flying about

$('lookSave').onclick = async event => {
  event.preventDefault();
  const look = {};
  for (const [field, id] of Object.entries(LOOK_BOXES)) look[field] = $(id).value;
  look.sky = $('lookSky').value;
  look.music = $('lookMusic').value;
  const trial = {};
  for (const [field, id] of Object.entries(TRIAL_BOXES)) trial[field] = $(id).value;
  try {
    const reply = await request('/api/look', { group: tile.group, look, trial });
    if (reply.problem) return lookNote(say(reply.problem), true);
    showLook(reply.look);
    lookNote('Saved. Build to see it in the game.');
  } catch (error) { lookNote(error.message, true); }
};

// A chosen picture is cut to the loading screen's shape (filling it, the edges trimmed) and turned into the game's
// own picture form here; the server only keeps it.
$('lookFile').onchange = async () => {
  const file = $('lookFile').files[0];
  $('lookFile').value = '';
  if (!file) return;
  lookNote('Preparing the picture…');
  try {
    const image = await createImageBitmap(file);
    const [w, h] = LOOK_SIZE;
    const full = new OffscreenCanvas(w, h), draw = full.getContext('2d', { willReadFrequently: true });
    const scale = Math.max(w / image.width, h / image.height);
    draw.drawImage(image, (w - image.width * scale) / 2, (h - image.height * scale) / 2, image.width * scale, image.height * scale);
    const dxt = encodeDxt1(draw.getImageData(0, 0, w, h).data, w, h);
    const small = new OffscreenCanvas(480, 270);
    small.getContext('2d').drawImage(full, 0, 0, 480, 270);
    const blob = await small.convertToBlob({ type: 'image/jpeg', quality: 0.8 });
    const preview = await new Promise(done => { const r = new FileReader(); r.onload = () => done(r.result); r.readAsDataURL(blob); });
    let text = '';
    for (let i = 0; i < dxt.length; i += 0x8000) text += String.fromCharCode(...dxt.subarray(i, i + 0x8000));
    const reply = await request('/api/look', { group: tile.group, picture: { dxt: btoa(text), preview } });
    if (reply.problem) return lookNote(say(reply.problem), true);
    showLook(reply.look);
    lookNote('Picture saved. Build to see it in the game.');
  } catch (error) { lookNote(`That picture can't be used: ${error.message}`, true); }
};
$('lookNoPic').onclick = async () => {
  try {
    const reply = await request('/api/look', { group: tile.group, picture: { clear: true } });
    if (reply.problem) return lookNote(say(reply.problem), true);
    showLook(reply.look);
    lookNote("Creeper Woods' loading picture will be used.");
  } catch (error) { lookNote(error.message, true); }
};
