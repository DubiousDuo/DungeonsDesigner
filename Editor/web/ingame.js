'use strict';
// The game's bar along the bottom of the screen, for the in-game view. It is drawn once, from pictures out of the
// user's own game, in the places they have on a 2000 x 1125 screen; the page then scales it to fit.

const HUD_AT = { x: 443, y: 961, width: 1114, height: 164, sharp: 2 };
let gameHudDrawn = null;

// A white picture again, in a colour.
function tint(g, image, colour, x, y, width, height) {
  const own = Object.assign(document.createElement('canvas'), { width: image.width, height: image.height });
  const c = own.getContext('2d');
  c.drawImage(image, 0, 0);
  c.globalCompositeOperation = 'source-in';
  c.fillStyle = colour;
  c.fillRect(0, 0, own.width, own.height);
  g.imageSmoothingEnabled = false;
  g.drawImage(own, x, y, width, height);
}

function showGameHud() {
  gameHudDrawn ||= drawGameHud().catch(error => { gameHudDrawn = null; console.error(error); });
}

async function drawGameHud() {
  const names = ['left', 'middle', 'right', 'big', 'small', 'heart_frame', 'heart', 'hexagon', 'chest', 'map', 'emerald',
                 'enchant', 'roll_left', 'roll_middle', 'roll_right', 'roll', 'arrow', 'potion'];
  const art = {};
  await Promise.all(names.map(async name => {             // one that is missing is left out, not the whole bar
    const image = new Image();
    image.src = `/hud/${name}.png`;
    art[name] = await image.decode().then(() => image, () => null);
  }));
  const g = $('gameHud').getContext('2d');
  g.setTransform(HUD_AT.sharp, 0, 0, HUD_AT.sharp, -HUD_AT.x * HUD_AT.sharp, -HUD_AT.y * HUD_AT.sharp);
  const smooth = (name, ...where) => { g.imageSmoothingEnabled = true; if (art[name]) g.drawImage(art[name], ...where); };
  const pixels = (name, ...where) => { g.imageSmoothingEnabled = false; if (art[name]) g.drawImage(art[name], ...where); };
  const block = (colour, ...box) => { g.fillStyle = colour; g.fillRect(...box); };
  const key = (text, x, y) => {
    g.font = 'bold 19px system-ui, sans-serif';
    g.textAlign = 'center';
    g.lineWidth = 4;
    g.strokeStyle = '#000';
    g.strokeText(text, x, y);
    g.fillStyle = '#ddd';
    g.fillText(text, x, y);
  };

  smooth('left', 443, 1036, 60, 89);
  smooth('middle', 503, 1036, 1001, 89);
  smooth('right', 1503, 1036, 54, 89);
  // the game colours this one itself
  if (art.enchant) tint(g, art.enchant, '#b45cd6', 455, 1051, 20, 22);

  // the chest and the map: the small slot's picture fills only the top left of its file
  for (const [x, icon, size, letter] of [[516, 'chest', 40, 'E'], [1182, 'map', 40, 'M']]) {
    if (art.small) smooth('small', 0, 0, 155, 155, x, 1001, 81, 81);
    if (icon === 'chest') pixels(icon, x + 20, 1022, size, size);
    else pixels(icon, 0, 0, 80, 80, x + 20, 1022, size, size);         // the rest of its file is solid black
    key(letter, x + 72, 1082);
  }
  for (const [x, letter] of [[625, '1'], [727, '2'], [829, '3'], [1076, '7']]) {
    smooth('big', x, 985, 95, 95);
    key(letter, x + 89, 1082);
  }
  pixels('potion', 1091, 1002, 62, 62);
  block('#2c5f5f', 651, 1097, 273, 5);
  block('#a855f7', 1077, 1097, 261, 5);

  if (art.heart_frame) smooth('heart_frame', 0, 0, 310, 270, 920, 961, 160, 150);
  smooth('heart', 931, 988, 138, 106);

  smooth('roll_left', 1280, 1036, 11, 48);
  smooth('roll_middle', 1291, 1036, 50, 48);
  smooth('roll_right', 1341, 1036, 11, 48);
  pixels('roll', 1292, 1036, 46, 30);

  smooth('hexagon', 1385, 998, 87, 100);
  for (const [x, y] of [[1404, 1038], [1416, 1028], [1428, 1022], [1440, 1028], [1452, 1038]]) pixels('arrow', x - 9, y - 4, 18, 56);

  block('#15161acc', 1508, 1086, 26, 26);
  block('#4ade50', 1516, 1095, 10, 10);
  pixels('emerald', 1521, 1044, 24, 33);
}
