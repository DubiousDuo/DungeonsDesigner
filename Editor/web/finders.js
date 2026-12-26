'use strict';
// "Check this map": rooms, narrow spots, ways out, dead ends, pacing and spots the game's camera can't see, coloured on the
// ground of a map of the user's own. The finding is done by finders.py. Loaded after regions.js.

const CHECKS = [
  ['rooms', 'Rooms', 'Each room in its own colour. What is left grey is corridor.'],
  ['narrow', 'Narrow spots', 'Where everybody has to pass. Good places for gates.'],
  ['out', 'Ways out', 'Where players could leave the map.'],
  ['secrets', 'Dead ends', 'Ends you can\'t see from the main way (green). Good places for secrets: a long detour deserves a good reward.'],
  ['pacing', 'Pacing', 'The way past every objective to the end: fights red, long empty stretches yellow, hardly a break orange.'],
  ['hidden', 'Hidden spots', 'Where something stands between a player and the game\'s camera. The game may turn a map: choose a way to see it.'],
];
const FOUND_COLOURS = {
  room0: [0.37, 0.65, 0.46], room1: [0.36, 0.55, 0.85], room2: [0.85, 0.68, 0.3], room3: [0.66, 0.44, 0.78], room4: [0.3, 0.72, 0.72], room5: [0.8, 0.5, 0.4],
  corridor: [0.6, 0.6, 0.65], narrow: [1, 1, 1], out: [1, 0.2, 0.2], way: [0.35, 0.7, 0.4], secret: [1, 0.8, 0.2], hidden: [0.95, 0.3, 0.75],
  'pace calm': [0.35, 0.75, 0.4], 'pace fight': [0.95, 0.25, 0.2], 'pace short': [1, 0.55, 0.15], 'pace empty': [1, 0.85, 0.2],
};
// Where the camera is for each way the game can turn a map; finders.py SIDES has the same four.
const SIDE_YAW = { 'as it is': 5 / 4, 'turned a quarter': 7 / 4, 'turned half': 1 / 4, 'turned three quarters': 3 / 4 };
const foundShader = program(
  `layout(location=0) in vec3 pos; uniform mat4 matrix; void main() { gl_Position = matrix * vec4(pos, 1); }`,
  `uniform vec4 tint; out vec4 color; void main() { color = tint; }`);
let found = null;                                   // {tile, what, marks: [{vao, buffer, count, tint, side, ...}], side}

function forgetFound() {
  for (const mark of found?.marks || []) { gl.deleteVertexArray(mark.vao); gl.deleteBuffer(mark.buffer); }
  found = null;
}

function foundTiles(cells) {
  const at = new Float32Array(cells.length * 6);
  for (let i = 0, n = 0; i < cells.length; i += 3) {
    const [x, y, z] = [cells[i], cells[i + 1] + 0.04, cells[i + 2]];
    for (const [a, b] of [[0, 0], [0, 1], [1, 1], [0, 0], [1, 1], [1, 0]]) { at[n++] = x + a; at[n++] = y; at[n++] = z + b; }
  }
  const vao = gl.createVertexArray(); gl.bindVertexArray(vao);
  const buffer = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
  gl.bufferData(gl.ARRAY_BUFFER, at, gl.STATIC_DRAW);
  gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 0, 0);
  gl.bindVertexArray(null);
  return { vao, buffer, count: at.length / 3 };
}

// Called by viewer.js as each picture is drawn, over the ground and before the water.
function drawFound(m) {
  if (found?.tile !== tile || !found.marks.length) return;
  gl.useProgram(foundShader);
  gl.uniformMatrix4fv(gl.getUniformLocation(foundShader, 'matrix'), false, m);
  gl.enable(gl.BLEND); gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA); gl.depthMask(false); gl.disable(gl.CULL_FACE);
  const draw = (mark, strength) => {
    gl.uniform4f(gl.getUniformLocation(foundShader, 'tint'), ...mark.tint, strength);
    gl.bindVertexArray(mark.vao);
    gl.drawArrays(gl.TRIANGLES, 0, mark.count);
  };
  for (const mark of found.marks) {
    if (mark.side && mark.side !== found.side) continue;
    if (mark.kind === 'hidden') {                   // what the camera can't see shows through what hides it
      gl.disable(gl.DEPTH_TEST);
      draw(mark, 0.35);
      gl.enable(gl.DEPTH_TEST);
    }
    draw(mark, 0.6);
  }
  gl.disable(gl.BLEND); gl.depthMask(true);
}

// The names over what was found. Called by viewer.js whenever the outlines are drawn.
function foundOutlines() {
  if (found?.tile !== tile) return [];
  return found.marks.filter(mark => mark.label).slice(0, 24).map(mark => {
    const cells = mark.cells, middle = [0, 1, 2].map(k => {
      let sum = 0;
      for (let i = k; i < cells.length; i += 3) sum += cells[i];
      return sum * 3 / cells.length;
    });
    let best = 0, near = Infinity;                  // over a spot of its own, not over a wall it bends around
    for (let i = 0; i < cells.length; i += 3) {
      const far = Math.abs(cells[i] - middle[0]) + Math.abs(cells[i + 1] - middle[1]) + Math.abs(cells[i + 2] - middle[2]);
      if (far < near) { near = far; best = i; }
    }
    return outline([cells[best], cells[best + 1], cells[best + 2]], [1, 1, 1], mark.tint, 'region', mark.label);
  });
}

function lookAtFound(at) {
  if (building) leaveBuild();
  Object.assign(camera, { target: at.slice(), distance: Math.min(camera.distance, 45) });
  dirty = true;
}

function showSide(side) {
  found.side = side;
  Object.assign(camera, { yaw: SIDE_YAW[side] * Math.PI, pitch: Math.PI / 4 });
  drawChecks();
  dirty = true;
}

async function checkMap(what) {
  if (!regionsReady()) return;
  if (building) leaveBuild();
  const at = tile;
  $('checkNotes').replaceChildren(el('p', 'Looking…'));
  try {
    await regionSaves;
    const reply = await request('/api/check', { group: at.group, id: at.id, what, jump: +$('checkJump').value || 0 });
    if (tile !== at) return;
    if (reply.problem) throw new Error(say(reply.problem));
    forgetFound();
    found = { tile: at, what, reply, side: reply.notes.find(note => note.side && note.text.includes('(the least)'))?.side || reply.marks[0]?.side,
              marks: reply.marks.filter(mark => mark.cells.length).map(mark => ({ ...mark, ...foundTiles(mark.cells), tint: FOUND_COLOURS[mark.kind] || [1, 1, 1] })) };
    drawChecks();
    if (found.side) showSide(found.side);
    showRegionBoxes();
  } catch (error) {
    $('checkNotes').replaceChildren(el('p', `Could not check it: ${error.message}`, { className: 'warn' }));
  }
}

function drawChecks() {
  const on = found?.tile === tile ? found.what : null;
  $('checkButtons').replaceChildren(...CHECKS.map(([what, name, about]) =>
    el('button', name, { title: about, className: what === on ? 'on' : '', onclick: e => { e.currentTarget.blur(); checkMap(what); } })));
  if (!on) return $('checkNotes').replaceChildren();
  const { reply } = found, parts = [el('p', CHECKS.find(([what]) => what === on)[2])];
  if (reply.bar) {
    const bar = el('div', undefined, { className: 'bar', title: `${reply.long} blocks from start to end` });
    bar.append(...reply.bar.map(([kind, long, what]) => {
      const piece = el('span', undefined, { title: `${long} blocks: ${what}` });
      piece.style.flexGrow = long;
      piece.style.background = `rgb(${FOUND_COLOURS[`pace ${kind}`].map(v => v * 255).join(',')})`;
      return piece;
    }));
    parts.push(bar, el('p', `${reply.long} blocks from start to end`));
  }
  parts.push(...reply.notes.map(note => note.side
    ? el('button', note.text, { className: note.side === found.side ? 'wide on' : 'wide', onclick: () => showSide(note.side) })
    : note.at ? el('button', note.text, { className: 'wide', title: 'Look there', onclick: () => lookAtFound(note.at) }) : el('p', note.text)));
  parts.push(el('button', 'Hide', { className: 'wide', onclick: () => { forgetFound(); drawChecks(); showRegionBoxes(); } }));
  $('checkNotes').replaceChildren(...parts);
}

$('checkJump').addEventListener('keydown', e => e.stopPropagation());
$('checkJump').onchange = () => { if (found?.tile === tile) checkMap(found.what); };
