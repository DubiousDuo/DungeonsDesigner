'use strict';
const $ = id => document.getElementById(id);
const canvas = $('view');
const gl = canvas.getContext('webgl2');
if (gl) {           // where a shader's settings are never changes, and a frame asks hundreds of times
  const ask = gl.getUniformLocation.bind(gl), places = new Map();
  gl.getUniformLocation = (shader, name) => {
    if (!places.has(shader)) places.set(shader, new Map());
    const known = places.get(shader);
    if (!known.has(name)) known.set(name, ask(shader, name));
    return known.get(name);
  };
}

function status(text, part, bad) {
  if (bad && document.body.classList.contains('building')) $('toast').textContent = text;
  $('text').textContent = text;
  $('status').className = bad ? 'bad' : '';
  $('bar').hidden = part === undefined;
  if (part !== undefined) $('bar').value = part;
}
addEventListener('error', e => status(`Error: ${e.message}`, undefined, true));
addEventListener('unhandledrejection', e => status(`Error: ${e.reason.message || e.reason}`, undefined, true));
const nextFrame = () => new Promise(done => setTimeout(done));

// ---- shaders ------------------------------------------------------------
function program(vs, fs) {
  const p = gl.createProgram();
  for (const [type, source] of [[gl.VERTEX_SHADER, vs], [gl.FRAGMENT_SHADER, fs]]) {
    const s = gl.createShader(type);
    gl.shaderSource(s, '#version 300 es\nprecision highp float; precision highp sampler2DArray;\n' + source);
    gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
    gl.attachShader(p, s);
  }
  gl.linkProgram(p);
  if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p));
  return p;
}
const lineShader = program(
  `layout(location=0) in vec3 pos; uniform mat4 matrix; uniform vec4 pull;
   void main() { gl_Position = matrix * vec4(mix(pos, pull.xyz, pull.w), 1); }`,     // pull: a hair toward the eye
  `uniform vec3 tint; out vec4 color; void main() { color = vec4(tint, 1); }`);
// ---- game lighting: the level's sun, sky, fog and lamps, approximated -----
// Unreal's renderer can't run here. This takes the colours and strengths from the game files and applies
// them the plain way: a sun with shadows, a tinted sky and lamps baked into a light grid. With lighting on
// these shaders write amounts of light; post.js turns them into the picture.
const LIGHT_GLSL = `
  uniform bool lit; uniform vec3 sunDir, sunColor, skyColor, fogColor, eye, mapSize;
  uniform mat4 sunMatrix; uniform float sunBias, focus, fogStart, haze;
  uniform highp sampler2DShadow shadowMap; uniform highp sampler3D lamps;
  vec3 amount(vec3 shown) { return pow(shown, vec3(2.2)); }               // a picture colour as light
  vec3 faceNormal(vec3 p) { return normalize(cross(dFdx(p), dFdy(p))); }
  vec3 gameLight(vec3 base, vec3 p, vec3 n) {
    if (abs(n.x) > 0.3 && abs(n.z) > 0.3 && abs(n.y) < 0.3) n = vec3(0, 1, 0);       // crossed plants
    vec3 at = (sunMatrix * vec4(p + n * 0.12, 1)).xyz * 0.5 + 0.5;
    vec2 px = 1.0 / vec2(textureSize(shadowMap, 0));
    float open = 0.0;
    for (int i = -1; i <= 1; i++) for (int j = -1; j <= 1; j++)
      open += texture(shadowMap, vec3(at.xy + vec2(i, j) * px, at.z - sunBias));
    vec4 near = texture(lamps, (p + n * 0.6) / mapSize);                             // lamps, and crowding
    vec3 light = sunColor * max(dot(n, sunDir), 0.0) * open / 9.0
               + skyColor * (0.8 + 0.2 * n.y) * (1.0 - 0.5 * near.a)
               + near.rgb * near.rgb * 8.0;
    vec3 c = amount(base) * light;
    float far = max(length(p - eye) - focus - fogStart, 0.0);                        // thicker behind the focus
    return mix(c, fogColor, haze + step(0.001, haze) * (0.75 - haze) * (1.0 - exp(-far * 0.006)));
  }`;

const blockShader = program(
  `layout(location=0) in vec3 pos; layout(location=1) in vec3 uvl; layout(location=2) in float shade;
   uniform mat4 matrix; uniform vec3 slide; uniform float frame; uniform float time;
   out vec3 vUvl; out float vShade; out vec3 vPos;
   // Above 10 the shade also says how the face moves: 10 flickers between two pictures, 20 floats and turns.
   void main() { float kind = floor((shade + 0.5) / 10.0), turn = 0.0; vec3 p = pos; vShade = shade - kind * 10.0;
                 if (kind == 1.0) turn = mod(floor(time * 6.0), 2.0);
                 if (kind == 2.0) {                       // about the middle of its block
                   vec2 middle = floor(p.xz) + 0.5, arm = p.xz - middle; float a = time * 0.7;
                   p.xz = middle + vec2(arm.x * cos(a) - arm.y * sin(a), arm.x * sin(a) + arm.y * cos(a));
                   p.y += 0.04 * sin(time * 2.0);
                 }
                 vUvl = uvl + vec3(0, 0, frame + turn); vPos = p + slide; gl_Position = matrix * vec4(vPos, 1); }`,
  `in vec3 vUvl; in float vShade; in vec3 vPos; uniform sampler2DArray tex; uniform float cut; uniform vec4 look; out vec4 color;
   uniform bool water; uniform mat4 matrix; uniform sampler2D sceneColor; uniform highp sampler2D sceneDepth;
   uniform float time;
   LIGHTING
   uniform float near;
   float distanceAt(float d) { return 6000.0 * near / (3000.0 + near - (d * 2.0 - 1.0) * (3000.0 - near)); }
   vec4 mirrored(vec3 p) {                       // follow the reflected line of sight until it goes behind something
     vec3 way = reflect(normalize(p - eye), vec3(0, 1, 0));
     for (int i = 1; i <= 32; i++) {
       vec4 q = matrix * vec4(p + way * (0.12 * float(i) + 0.008 * float(i * i)), 1);
       vec3 s = q.xyz / q.w * 0.5 + 0.5;
       if (any(lessThan(s.xy, vec2(0))) || any(greaterThan(s.xy, vec2(1)))) break;
       float behind = distanceAt(s.z) - distanceAt(texture(sceneDepth, s.xy).r);
       if (behind > 0.05 && behind < 1.5) {
         vec2 ripple = vec2(0.004 * sin(p.z * 7.0 + p.x * 3.0 + time * 2.4) + 0.002 * sin(p.x * 13.0 - p.z * 5.0 - time * 3.7), 0);
         return vec4(texture(sceneColor, s.xy + ripple).rgb, 1);
       }
     }
     return vec4(0);
   }
   void main() { if (vPos.y > cut + 0.001) discard; vec4 c = texture(tex, vUvl); if (c.a < 0.3) discard;
                 bool glows = vShade > 1.5;                                     // lava, torches and the like
                 if (!lit) color = vec4(c.rgb * (glows ? vShade - 2.0 : vShade), c.a) * look;
                 else if (glows) color = vec4(amount(c.rgb * look.rgb) * 1.4, c.a * look.a);
                 else {
                   vec3 n = faceNormal(vPos);
                   color = vec4(gameLight(c.rgb * look.rgb, vPos, n), c.a * look.a);
                   if (water && abs(n.y) > 0.5) {      // laid over the see-through water, not inside it
                     vec4 image = mirrored(vPos);
                     float shine = REFLECTION * image.a, cover = color.a + (1.0 - color.a) * shine;
                     color = vec4(mix(color.rgb * color.a, image.rgb, shine) / cover, cover);
                   }
                 } }`
    .replace('LIGHTING', () => LIGHT_GLSL).replace('REFLECTION', '0.5'));

const modelShader = program(
  `layout(location=0) in vec3 pos; layout(location=1) in vec2 uv; uniform mat4 matrix; uniform vec3 slide; out vec2 vUv; out vec3 vPos;
   void main() { vUv = uv; vPos = pos + slide; gl_Position = matrix * vec4(vPos, 1); }`,
  `in vec2 vUv; in vec3 vPos; uniform sampler2D tex; uniform sampler2D glow; uniform float cut; uniform float shift; uniform float opacity;
   uniform sampler2D shineMask; uniform vec3 shineColor; uniform float shineShift, shineSize;
   out vec4 color;
   LIGHTING
   vec3 glint(vec2 uv) {               // a soft slanted band sweeping over the screen: strong on the trim, faint elsewhere
     if (shineColor.r <= 0.0) return vec3(0);
     vec2 at = vec2(gl_FragCoord.x, -gl_FragCoord.y) / shineSize + vec2(shineShift, 0);
     float band = 1.0 - smoothstep(0.01, 0.12, abs(fract(at.x - at.y + 0.5) - 0.5));
     vec4 trim = texture(shineMask, uv);
     return (trim.rgb * 0.7 + trim.a * 0.3) * band * shineColor;
   }
   void main() { if (vPos.y > cut + 0.001) discard; vec2 uv = vUv + vec2(0, shift);
                 vec4 c = texture(tex, uv); if (c.a < 0.4) discard;
                 vec3 n = faceNormal(vPos);
                 vec3 shown = lit ? gameLight(c.rgb, vPos, n) : c.rgb * (0.55 + 0.4 * abs(n.y) + 0.2 * abs(n.z));
                 vec3 own = texture(glow, uv).rgb;
                 color = vec4(max(shown, lit ? amount(own) * 2.0 : own) + glint(uv), opacity); }`
    .replace('LIGHTING', () => LIGHT_GLSL));

// multiplier for red, green, blue, then opacity. The camp's pack is matched to an in-game screenshot.
const WATER_LOOK = { squidcoast: [0.1, 0.75, 0.68, 0.65], other: [0.85, 0.85, 0.85, 0.65] };
WATER_LOOK.world = WATER_LOOK.squidcoast;       // a whole Minecraft world: the same water picture, and the far water goes with it

// ---- animation: idle movement and effects loop; doors wait to be asked ----
const FRAMES_PER_SECOND = 10;               // Minecraft's usual two game ticks a frame
let waterFrames = 1, clock = 0;             // clock: seconds of animation played
const frameAt = frames => Math.floor(clock * FRAMES_PER_SECOND) % frames;

// stand-ins for the game's effect materials: ground shadows, light shafts, portal light
const effectShader = program(
  `layout(location=0) in vec3 pos; layout(location=1) in vec2 uv; uniform mat4 matrix; out vec2 vUv; out vec3 vPos;
   void main() { vUv = uv; vPos = pos; gl_Position = matrix * vec4(pos, 1); }`,
  `in vec2 vUv; in vec3 vPos; uniform int kind; uniform float cut; uniform float time; uniform bool lit; out vec4 color;
   void main() { if (vPos.y > cut + 0.001) discard;
     if (kind == 0) {                                              // shadow: a soft dark patch
       float r = length(vUv * 2.0 - 1.0);
       color = vec4(0, 0, 0, (lit ? 0.65 : 0.45) * (1.0 - smoothstep(0.35, 1.0, r)));
     } else {                                                      // light: brightest at the top, gently shifting
       float flicker = 0.85 + 0.15 * sin(time * 1.7 + vPos.x * 2.0 + vPos.z * 3.0);
       vec3 tint = kind == 1 ? vec3(1.0, 0.92, 0.7) : vec3(0.6, 0.25, 0.95);
       float strength = kind == 1 ? 0.10 * vUv.y : 0.28 * (1.0 - 0.6 * vUv.y);
       color = vec4((lit ? pow(tint, vec3(2.2)) * 1.5 : tint) * strength * flicker, 0);
     } }`);
const EFFECT_KINDS = ['shadow', 'shaft', 'portal'];
let effectMeshes = [];                      // [{vao, count, kind, buffers}]

// What the game files don't say, or what our plain lighting needs trimmed, to look like the game. These were
// fitted by comparing the viewer's picture with a screenshot of the camp from the same camera.
const LOOK = {
  sunTurn: -45, sunUp: 60,          // towards the sun, in degrees: round from east toward south, and up
  sun: 0.5, sky: 1.05, fill: 0.05,  // strengths; fill is plain light, so shade does not go black
  haze: 0.6, hazeColour: 0.155,     // stands in for Unreal's height fog
  hazeBlue: 1, occlusion: 1.6,
  exposure: 1, saturation: 1.11, contrast: 1, lift: 0.006,
  red: 1, green: 1, blue: 0.75,     // the last colour balance
};
function sunDirection() {
  const turn = LOOK.sunTurn * Math.PI / 180, up = LOOK.sunUp * Math.PI / 180;
  return [Math.cos(up) * Math.cos(turn), Math.sin(up), Math.cos(up) * Math.sin(turn)];
}
// The level's own colour grading, with ours on top.
function gradeFor(post) {
  const all = { ...NEUTRAL_WHEELS(), ...post.wheels?.all };
  for (const key of ['saturation', 'contrast']) all[key] = all[key].map((v, i) => i === 3 ? v * LOOK[key] : v);
  all.gain = all.gain.map((v, i) => v * [LOOK.red, LOOK.green, LOOK.blue, 1][i]);
  all.offset = all.offset.map((v, i) => i === 3 ? v + LOOK.lift : v);
  return { ...post, wheels: { ...post.wheels, all } };
}
const LAMP_SCALE = 0.6 / Math.PI;  // the grid lights every side
const HAZE_MOST = 0.3;
const NIGHT_FILL = 0.03;          // less plain light where the level has its own night, or the night washes out
const PLAIN_DAY = { sun: { color: [1, 0.9, 0.75], intensity: 8 }, sky: { color: [0.5, 0.65, 1], intensity: 1, temperature: 6500 }, fog: null };
// Blocks that give light: how far it reaches (Minecraft's levels, 15 at most) and its colour.
const WARM = [1, 0.6, 0.27], FIERY = [1, 0.36, 0.07], PALE = [1, 0.8, 0.52], COOL = [0.62, 0.85, 1],
      SOUL = [0.2, 0.72, 1], RED = [1, 0.1, 0.05], PURPLE = [0.6, 0.24, 1];
const GLOWING = [
  [/^soul_(torch|lantern|fire|campfire)$/, 10, SOUL],
  [/^(flowing_)?lava$|^(lit_)?(fire|campfire)$/, 15, FIERY],
  [/^(colored_)?torch(_\w+)?$/, 14, WARM],
  [/^redstone_torch$/, 7, RED],
  [/^(glowstone|lit_pumpkin|jack_o_lantern|lantern|beacon|shroomlight|lit_redstone_lamp)$/, 15, PALE],
  [/^(sea_?lantern|conduit|end_rod)$/i, 14, COOL],
  [/^lit_(furnace|blast_furnace|smoker)$/, 13, WARM],
  [/^glowingobsidian$/, 12, RED],
  [/^(portal|end_portal)$/, 11, PURPLE],
  [/^lit_redstone_ore$/, 9, RED],
  [/^magma$/, 3, FIERY],
];
const glowsKnown = new Map();               // asked for every block, so kept by name
const glowOf = name => {
  if (!glowsKnown.has(name)) glowsKnown.set(name, GLOWING.find(([match]) => match.test(name || '')));
  return glowsKnown.get(name);
};
const GLOW_SCALE = 1.7;            // light right beside the brightest of them; fitted by eye
const shadow = { size: 0, texture: null, frame: null, matrix: new Float32Array(16), bias: 0, stale: true };
let lampGrid = null, lampsStale = true, lampList = [];

function depthTexture(size) {
  const texture = gl.createTexture();
  gl.bindTexture(gl.TEXTURE_2D, texture);
  gl.texStorage2D(gl.TEXTURE_2D, 1, gl.DEPTH_COMPONENT24, size, size);
  for (const [key, value] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR],
                              [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE],
                              [gl.TEXTURE_COMPARE_MODE, gl.COMPARE_REF_TO_TEXTURE], [gl.TEXTURE_COMPARE_FUNC, gl.LEQUAL]])
    gl.texParameteri(gl.TEXTURE_2D, key, value);
  return texture;
}
function gridTexture(width, height, depth, data) {
  const texture = gl.createTexture();
  gl.bindTexture(gl.TEXTURE_3D, texture);
  gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1);
  gl.texImage3D(gl.TEXTURE_3D, 0, gl.RGBA8, width, height, depth, 0, gl.RGBA, gl.UNSIGNED_BYTE, data);
  for (const [key, value] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR],
                              [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE],
                              [gl.TEXTURE_WRAP_R, gl.CLAMP_TO_EDGE]])
    gl.texParameteri(gl.TEXTURE_3D, key, value);
  return texture;
}

// Stand-ins so the lighting's textures are always there, lit or not.
gl.activeTexture(gl.TEXTURE2); const noShadow = depthTexture(1);
gl.activeTexture(gl.TEXTURE3); const noLamps = gridTexture(1, 1, 1, new Uint8Array(4));
gl.activeTexture(gl.TEXTURE0);
for (const p of [blockShader, modelShader]) {
  gl.useProgram(p);
  gl.uniform1i(gl.getUniformLocation(p, 'shadowMap'), 2);
  gl.uniform1i(gl.getUniformLocation(p, 'lamps'), 3);
}
// null if this browser can't draw off screen in HDR, or a viewer started before post.js existed is still running
const post = typeof createPost === 'function' ? createPost(gl, program) : null;
gl.useProgram(blockShader);                              // samplers must not share the block textures' place
gl.uniform1i(gl.getUniformLocation(blockShader, 'sceneColor'), 4);
gl.uniform1i(gl.getUniformLocation(blockShader, 'sceneDepth'), 5);
if (!post) { $('lit').disabled = $('night').disabled = $('postEffects').disabled = true; $('lit').parentElement.title = 'Restart the viewer; if it stays grey, this browser cannot do it.'; }

// Lamps don't cast shadows in the game either, so their light can be worked out once for every block space.
let lampSums = { from: null, size: '', sum: new Map() };       // the level's lamps: unchanged by editing blocks
function lampTotals(nx, ny, nz, cell) {
  const size = `${nx},${ny},${nz},${cell}`;
  if (lampSums.from === lampList && lampSums.size === size) return lampSums.sum;
  const sum = new Map();                                       // only the spaces a lamp reaches
  for (const lamp of lampList) {
    const reach = lamp.radius;
    const range = (at, limit) => [Math.max(0, Math.floor((at - reach) / cell)), Math.min(limit - 1, Math.floor((at + reach) / cell))];
    const [x0, x1] = range(lamp.position[0], nx), [y0, y1] = range(lamp.position[1], ny), [z0, z1] = range(lamp.position[2], nz);
    for (let z = z0; z <= z1; z++) for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) {
      const way = [(x + 0.5) * cell - lamp.position[0], (y + 0.5) * cell - lamp.position[1], (z + 0.5) * cell - lamp.position[2]];
      const d = Math.hypot(...way), part = d / reach;
      if (part >= 1) continue;
      // the game's two ways of fading: its own exponent, or the physical inverse square
      let strength = lamp.falloff !== null ? lamp.intensity * Math.pow(1 - part * part, lamp.falloff)
        : lamp.intensity * 16 / Math.max(d * 100, 100) ** 2 * (1 - part ** 4) ** 2;
      if (lamp.cone) {
        const inside = d ? dot(way, lamp.forward) / d : 1;
        strength *= Math.max(0, Math.min(1, (inside - lamp.cone.outer) / (lamp.cone.inner - lamp.cone.outer || 1)));
      }
      if (strength <= 0) continue;
      const at = (z * ny + y) * nx + x;
      let total = sum.get(at);
      if (!total) sum.set(at, total = [0, 0, 0]);
      for (let k = 0; k < 3; k++) total[k] += lamp.color[k] * strength * LAMP_SCALE;
    }
  }
  lampSums = { from: lampList, size, sum };
  return sum;
}

// Light from blocks spreads as it does in Minecraft: one level weaker each block, round anything solid.
function blockLight(solid, sources) {
  const [sx, sy, sz] = tile.size, layer = sx * sz, level = new Uint8Array(solid.length), out = new Map();
  for (const [colour, list] of sources) {                     // one colour at a time, so that they add up
    const queues = Array.from({ length: 16 }, () => []), reached = [];
    const light = (i, strength) => {
      if (level[i] >= strength) return;
      if (!level[i]) reached.push(i);
      level[i] = strength;
      queues[strength].push(i);
    };
    for (const [i, strength] of list) light(i, strength);
    for (let strength = 15; strength > 1; strength--) for (const i of queues[strength]) {
      if (level[i] !== strength) continue;
      const x = i % sx, z = Math.floor(i / sx) % sz;
      for (const j of [x > 0 ? i - 1 : -1, x < sx - 1 ? i + 1 : -1, z > 0 ? i - sx : -1, z < sz - 1 ? i + sx : -1,
                       i - layer, i + layer < layer * sy ? i + layer : -1]) {
        if (j >= 0 && !solid[j]) light(j, strength - 1);
      }
    }
    for (const i of reached) {
      const amount = GLOW_SCALE * (level[i] / 15) ** 2.4;
      let total = out.get(i);
      if (!total) out.set(i, total = [0, 0, 0]);
      for (let k = 0; k < 3; k++) total[k] += colour[k] * amount;
      level[i] = 0;
    }
  }
  return out;
}

function buildLampGrid() {
  const [sx, sy, sz] = tile.size, biggest = gl.getParameter(gl.MAX_3D_TEXTURE_SIZE);
  const cell = Math.max(1, Math.ceil(Math.max(sx, sy, sz) / biggest), sx * sy * sz > 24e6 ? 2 : 1);
  const nx = Math.ceil(sx / cell), ny = Math.ceil(sy / cell), nz = Math.ceil(sz / cell);
  const out = new Uint8Array(nx * ny * nz * 4);
  const spot = i => (Math.floor(Math.floor(i / sx) % sz / cell) * ny + Math.floor(Math.floor(i / (sx * sz)) / cell)) * nx
                    + Math.floor(i % sx / cell);
  const solid = new Uint8Array(tile.ids.length), sources = new Map(), known = [];      // known: by number and data
  for (let i = 0; i < tile.ids.length; i++) {
    const id = tile.ids[i];
    if (!id) continue;
    const key = id * 16 + ((tile.data[i >> 1] >> (i & 1 ? 0 : 4)) & 15);
    let kind = known[key];
    if (kind === undefined) {
      const p = tile.lookup.get(key);
      kind = known[key] = p ? { full: ['cube', 'log', 'path'].includes(p.shape) && !SEE_THROUGH.test(p.name || ''), glow: glowOf(p.name) } : null;
    }
    if (!kind) continue;
    if (kind.full) { solid[i] = 1; out[spot(i) * 4 + 3] = 255; }              // how crowded: full blocks
    if (kind.glow) {
      const [, strength, colour] = kind.glow;
      if (!sources.has(colour)) sources.set(colour, []);
      sources.get(colour).push([i, strength]);
    }
  }
  const glow = new Map();                                                       // by grid cell
  for (const [i, light] of blockLight(solid, sources)) {
    const at = spot(i), had = glow.get(at);
    glow.set(at, had ? had.map((v, k) => Math.max(v, light[k])) : light);
  }
  const lamps = lampTotals(nx, ny, nz, cell);
  const write = (at, k, total) => out[at * 4 + k] = Math.min(255, Math.sqrt(total / 8) * 255);
  for (const [at, total] of lamps) for (let k = 0; k < 3; k++) write(at, k, total[k] + (glow.get(at)?.[k] || 0));
  for (const [at, total] of glow) if (!lamps.has(at)) for (let k = 0; k < 3; k++) write(at, k, total[k]);
  if (lampGrid) gl.deleteTexture(lampGrid);
  gl.activeTexture(gl.TEXTURE3);
  lampGrid = gridTexture(nx, ny, nz, out);
  gl.activeTexture(gl.TEXTURE0);
  lampsStale = false;
}

// What the sun can see, drawn once until the blocks or objects change.
function drawShadows(cut) {
  if (!shadow.texture) {
    shadow.size = Math.min(4096, gl.getParameter(gl.MAX_TEXTURE_SIZE));
    gl.activeTexture(gl.TEXTURE2);
    shadow.texture = depthTexture(shadow.size);
    gl.activeTexture(gl.TEXTURE0);
    shadow.frame = gl.createFramebuffer();
    gl.bindFramebuffer(gl.FRAMEBUFFER, shadow.frame);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.TEXTURE_2D, shadow.texture, 0);
    gl.drawBuffers([gl.NONE]); gl.readBuffer(gl.NONE);
  }
  // a box around the whole tile, seen from the sun
  const back = sunDirection(), right = unit(cross([0, 1, 0], back)), up = cross(back, right);
  const corners = [0, 1, 2, 3, 4, 5, 6, 7].map(n => tile.size.map((v, i) => (n >> i & 1) * v));
  const spans = [right, up, back].map(axis => { const d = corners.map(c => dot(axis, c)); return [Math.min(...d), Math.max(...d)]; });
  const rows = [right, up, back].map((axis, i) => {
    const [low, high] = spans[i], half = (high - low) / 2, flip = i === 2 ? -1 : 1;       // nearer the sun is nearer
    return [...axis.map(v => flip * v / half), -flip * (low + high) / 2 / half];
  });
  rows.push([0, 0, 0, 1]);
  shadow.matrix = new Float32Array([0, 1, 2, 3].flatMap(col => rows.map(row => row[col])));
  shadow.bias = 0.1 / (spans[2][1] - spans[2][0]);

  gl.activeTexture(gl.TEXTURE2); gl.bindTexture(gl.TEXTURE_2D, noShadow); gl.activeTexture(gl.TEXTURE0);
  gl.bindFramebuffer(gl.FRAMEBUFFER, shadow.frame);
  gl.viewport(0, 0, shadow.size, shadow.size);
  gl.enable(gl.DEPTH_TEST);
  gl.clear(gl.DEPTH_BUFFER_BIT);
  gl.useProgram(blockShader);
  gl.uniform1i(gl.getUniformLocation(blockShader, 'lit'), 0);
  gl.uniformMatrix4fv(gl.getUniformLocation(blockShader, 'matrix'), false, shadow.matrix);
  gl.uniform1f(gl.getUniformLocation(blockShader, 'cut'), cut);
  gl.uniform4f(gl.getUniformLocation(blockShader, 'look'), 1, 1, 1, 1);
  gl.uniform1f(gl.getUniformLocation(blockShader, 'frame'), 0);
  gl.bindTexture(gl.TEXTURE_2D_ARRAY, textureArray);
  for (const mesh of meshes) if (!mesh.blend) {
    gl.bindVertexArray(mesh.vao);
    gl.drawElements(gl.TRIANGLES, mesh.count, gl.UNSIGNED_INT, 0);
  }
  gl.useProgram(modelShader);
  gl.uniform1i(gl.getUniformLocation(modelShader, 'lit'), 0);
  drawModels(shadow.matrix, cut);
  gl.bindFramebuffer(gl.FRAMEBUFFER, null);
  gl.activeTexture(gl.TEXTURE2); gl.bindTexture(gl.TEXTURE_2D, shadow.texture); gl.activeTexture(gl.TEXTURE0);
  shadow.stale = false;
}

// The level's lights: its night when that box is ticked, otherwise the set it starts with.
function lightSet() {
  const day = tile.lighting || PLAIN_DAY;
  return $('night').checked && day.night || day;
}

// Hands the lighting to the block and model shaders; returns the colour of the empty sky.
function setLighting(cut) {
  const on = $('lit').checked;
  let sky = [0.08, 0.085, 0.11];
  if (on) {
    if (lampsStale) buildLampGrid();
    if (shadow.stale) drawShadows(cut);
  }
  const level = lightSet();
  const times = (color, k) => color.map(v => v * k);
  const sun = level.sun ? times(level.sun.color, level.sun.intensity / Math.PI * LOOK.sun) : [0, 0, 0];
  const ambient = times(level.sky ? level.sky.color : PLAIN_DAY.sky.color, (level.sky ? level.sky.intensity : 1) * LOOK.sky)
    .map(v => v + (level.own ? NIGHT_FILL : LOOK.fill));
  const fog = level.fog;
  const haze = fog ? times(fog.color, LOOK.hazeColour).map((v, i) => i === 2 ? v * LOOK.hazeBlue : v) : [0, 0, 0];
  if (on) sky = fog ? haze.map(v => v * 0.45) : [0.006, 0.007, 0.012];       // as light, like the rest
  for (const p of [blockShader, modelShader]) {
    gl.useProgram(p);
    const at = name => gl.getUniformLocation(p, name);
    gl.uniform1i(at('lit'), on ? 1 : 0);
    if (!on) continue;
    gl.uniform3fv(at('sunDir'), sunDirection());
    gl.uniform3fv(at('sunColor'), sun);
    gl.uniform3fv(at('skyColor'), ambient);
    gl.uniform3fv(at('fogColor'), haze);
    gl.uniform3fv(at('eye'), basis().eye);
    gl.uniform3fv(at('mapSize'), tile.size);
    gl.uniformMatrix4fv(at('sunMatrix'), false, shadow.matrix);
    gl.uniform1f(at('sunBias'), shadow.bias);
    gl.uniform1f(at('focus'), building ? 48 : camera.distance);
    gl.uniform1f(at('fogStart'), fog ? Math.min(fog.start, 30) : 0);
    gl.uniform1f(at('haze'), fog ? Math.min(HAZE_MOST, fog.density * LOOK.haze) : 0);
  }
  return sky;
}

// ---- state --------------------------------------------------------------
let tile = null;          // {size, ids, data, lookup, regions, doors, palette}
let meshes = [];          // [{vao, count, blend}]
let meshed = null;        // what they were built from, square by square: {tile, textures, ids, data, chunks}
let boxes = [];           // [{vao, count, tint, kind, label, anchor}]
let textureArray = null;
const camera = { target: [0, 0, 0], yaw: Math.PI * 5 / 4, pitch: 0.95, distance: 60 };
let dirty = true;

// ---- loading ------------------------------------------------------------
const fromBase64 = Uint8Array.fromBase64 ? text => Uint8Array.fromBase64(text) : text => {
  const raw = atob(text), out = new Uint8Array(raw.length);
  for (let i = 0; i < out.length; i++) out[i] = raw.charCodeAt(i);
  return out;
};
async function inflate(b64) {
  if (b64[0] === '=') return fromBase64(b64.slice(1));       // small things are sent as they are: sent() in server.py
  const bytes = fromBase64(b64);
  const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream('deflate'));
  return new Uint8Array(await new Response(stream).arrayBuffer());
}
const GONE = 'Dungeons Designer has stopped. Open it again to continue.';
// What the server says went wrong, as a sentence.
const say = problem => problem[0].toUpperCase() + problem.slice(1) + (/[.!?]$/.test(problem) ? '' : '.');
const PAGE = crypto.randomUUID();             // tells the server which window this is
async function getJson(url) {
  const reply = await fetch(url, { headers: { 'X-Page': PAGE } }).catch(() => { throw new Error(GONE); });
  const body = await reply.json();
  if (body.error) throw new Error(body.error);
  return body;
}

// ---- prefabs: swap a level's pieces into the tile's marked areas --------
// Each piece starts "lift" blocks below its area marker and replaces the box it covers.
// Each added thing is one more area: a copy shows whatever the shop it copies shows, and a piece from
// another map shows itself.
function allAreas() {
  const copies = Object.entries(tile.copies || {}).map(([key, copy]) => {
    const own = tile.pieces[copy.of];
    if (own) {
      const [px, , pz] = own.variants[0].size;
      return { ...own, key, chosen: 0, pos: copy.pos, size: [px, 1, pz] };
    }
    const source = tile.prefabs.find(area => `region:${area.region}` === copy.of);
    return source && { ...source, key, pos: copy.pos };
  });
  for (const area of tile.prefabs) area.key = `region:${area.region}`;
  return [...tile.prefabs, ...copies.filter(Boolean)];
}
// How a piece lies in its area: its width and depth there, and which of its blocks is at (x, y, z) of that.
function layoutOf(area, piece) {
  const [px, , pz] = piece.size;
  const turned = area.size[0] === pz && area.size[2] === px && px !== pz;
  return { width: turned ? pz : px, depth: turned ? px : pz,
           at: (x, y, z) => (y * pz + (turned ? pz - 1 - x : z)) * px + (turned ? z : x) };
}
function applyPrefabs() {
  const [sx, sy, sz] = tile.size;
  const under = lifted?.out && lifted.base;        // the tile as it is without the thing being carried
  tile.ids = (under ? under.ids : tile.baseIds).slice();
  tile.data = (under ? under.data : tile.baseData).slice();
  tile.owner = new Map();                       // block index -> piece name
  for (const [number, area] of allAreas().entries()) {
    if (lifted?.out && area.key === lifted.key) continue;
    const piece = area.variants[area.chosen];
    if (!piece || piece.empty) continue;        // objects such as chests have no blocks
    const added = number >= tile.prefabs.length;
    const py = piece.size[1], { width, depth, at } = layoutOf(area, piece);
    for (let z = 0; z < depth; z++) for (let x = 0; x < width; x++) {
      // Something added only takes the room it needs, as edits.py writes it: its blocks and the space under them.
      let top = py - 1;
      while (added && top >= 0 && !piece.ids[at(x, top, z)]) top--;
      for (let y = 0; y < py; y++) {
        const tx = area.pos[0] + x, ty = area.pos[1] - piece.lift + y, tz = area.pos[2] + z;
        if (tx < 0 || ty < 0 || tz < 0 || tx >= sx || ty >= sy || tz >= sz) continue;
        const from = at(x, y, z), to = (ty * sz + tz) * sx + tx;
        const sunk = added && top >= 0 && y > top && y < piece.lift;            // a hollow in its floor
        if (added && !piece.ids[from] && !sunk && (y < piece.lift || y > top)) continue;
        const value = (piece.data[from >> 1] >> (from & 1 ? 0 : 4)) & 15;
        tile.ids[to] = piece.ids[from];
        tile.data[to >> 1] = to & 1 ? (tile.data[to >> 1] & 0xF0) | value : (tile.data[to >> 1] & 0x0F) | (value << 4);
        if (piece.ids[from]) tile.owner.set(to, piece.id);
      }
    }
  }
  if (lifted?.out) for (const i of lifted.clear) tile.ids[i] = 0;
  for (const [key, [id, value]] of Object.entries(tile.edited || {})) {      // blocks placed by hand stay put
    const [x, y, z] = key.split(',').map(Number), i = (y * sz + z) * sx + x;
    if (x >= sx || y >= sy || z >= sz || tile.owner.has(i)) continue;
    tile.ids[i] = id;
    tile.data[i >> 1] = i & 1 ? (tile.data[i >> 1] & 0xF0) | value : (tile.data[i >> 1] & 0x0F) | (value << 4);
  }
}

async function rebuild() {
  if (loading) return;
  loading = true;
  try {
    applyPrefabs();
    const faces = await buildMesh();
    await buildModels();
    dirty = true;
    status(`${tile.id}: ${faces.toLocaleString()} faces`);
  } finally {
    loading = false;
  }
}

function buildPrefabPanel() {
  const shown = tile.prefabs.filter(a => a.variants.some(v => !v.empty || v.models.length));
  $('prefabs').hidden = !shown.length;
  const option = (value, text) => Object.assign(document.createElement('option'), { value, textContent: text });
  // leftover pieces the game never unlocks sit at the end of the list; the stage switch stops before them
  const last = a => a.variants.filter(v => !v.unused).length - 1;
  const top = Math.max(0, ...shown.map(last));
  $('stage').replaceChildren(
    option(-1, 'Tile only'), option(0, 'Nothing unlocked'),
    ...Array.from({ length: top }, (_, i) => option(i + 1, i + 1 === top ? 'Everything maxed' : `Upgrade stage ${i + 1}`)));
  $('stage').value = 0;
  const selects = shown.map(area => {
    const label = document.createElement('label'), select = document.createElement('select');
    select.append(option(-1, 'none'), ...area.variants.map((v, i) => option(i, v.unused ? `${v.id} (leftover, unused)` : v.id)));
    select.value = area.chosen;
    select.title = 'Unlock rule: ' + area.variants.map(v => `${v.id}: ${v.keys.join(', ') || 'always'}`).join(' | ');
    select.onchange = () => { area.chosen = +select.value; rebuild(); };
    label.append(area.name, select);
    area.select = select;
    return label;
  });
  $('areas').replaceChildren(...selects);
  $('stage').onchange = () => {
    const stage = +$('stage').value;
    for (const area of tile.prefabs) {
      area.chosen = stage < 0 ? -1 : Math.min(stage, last(area));
      if (area.select) area.select.value = area.chosen;
    }
    rebuild();
  };
}

function hashColour(n) { return `rgb(${90 + n * 37 % 140},${90 + n * 61 % 140},${90 + n * 83 % 140})`; }

// Redstone dust is drawn in white and coloured by how strong its signal is, 0 to 15, as Minecraft does it.
function wireColour(level) {
  const f = level / 15;
  return [level ? f * 0.6 + 0.4 : 0.3, Math.max(0, f * f * 0.7 - 0.5), Math.max(0, f * f * 0.6 - 0.7)];
}
function tinted(picture, colour) {
  const [c, g] = smallCanvas();
  g.drawImage(picture, 0, 0, 16, 16);
  const image = g.getImageData(0, 0, 16, 16);
  for (let i = 0; i < image.data.length; i += 4) for (let k = 0; k < 3; k++) image.data[i + k] *= colour[k];
  g.putImageData(image, 0, 0);
  return c;
}

// The ways a wire runs: for north, east, south and west, null, 'flat', or 'up' the side of the block there.
const SIDEWAYS = [[0, -1], [1, 0], [0, 1], [-1, 0]];
const TAKES_WIRE = /^(redstone_torch|unlit_redstone_torch|redstone_block|lever|detector_rail|\w*_button|\w*pressure_plate|\w*comparator)$/;
const isSolid = p => !!p && ['cube', 'log', 'path'].includes(p.shape) && !SEE_THROUGH.test(p.name || '');
function wireArms(x, y, z, look) {                        // look(x, y, z): the block there, if any
  const roof = isSolid(look(x, y + 1, z));
  return SIDEWAYS.map(([dx, dz], way) => {
    const there = look(x + dx, y, z + dz);
    if (there?.shape === 'wire' || TAKES_WIRE.test(there?.name || '')
        || (there?.shape === 'repeater' && (there.data & 1) === (way & 1))) return 'flat';
    if (isSolid(there)) return !roof && look(x + dx, y + 1, z + dz)?.shape === 'wire' ? 'up' : null;
    return look(x + dx, y - 1, z + dz)?.shape === 'wire' ? 'flat' : null;
  });
}

// Every block of the list, and the ones each turns into: their pictures are loaded with the tile, so placing one for
// the first time doesn't have to stop and read them all again.
function stockKinds(stock) {
  return stock.flatMap(info => [info, info.other].filter(Boolean)).flatMap(info => info.shape === 'wire'
    ? Array.from({ length: 16 }, (_, data) => ({ ...info, data })) : [info]);      // wire has a colour for each strength
}
const pictureKey = p => JSON.stringify([p.id, p.faces, p.front, p.strip, p.outer, p.book, p.shape === 'wire' ? p.data : '']);
let stockLayers = new Map();
// A 16x16 picture to draw on. Its pixels are read back, so it is not to live on the graphics card.
function smallCanvas() {
  const c = document.createElement('canvas'); c.width = c.height = 16;
  return [c, c.getContext('2d', { willReadFrequently: true })];
}
const pixelsKnown = new WeakMap();
function pixelsOf(c) {
  if (!pixelsKnown.has(c)) pixelsKnown.set(c, c.getContext('2d').getImageData(0, 0, 16, 16).data);
  return pixelsKnown.get(c);
}
// Block pictures already read, by path: most maps share them, so the next map does not read them again.
const blockImages = new Map(), blockPictures = new Map();
function readOnce(kept, path, read) {
  if (!kept.has(path)) kept.set(path, read(path).catch(error => { kept.delete(path); throw error; }));
  return kept.get(path);
}
const blockImage = path => readOnce(blockImages, path, async () => {
  const image = new Image();
  image.src = '/tex/' + path.split('/').map(encodeURIComponent).join('/');
  await image.decode();
  return image;
});
const blockPicture = path => readOnce(blockPictures, path, async () => {
  const image = await blockImage(path);
  const [c, g] = smallCanvas(), side = Math.min(image.width, image.height);            // first frame of animations
  g.drawImage(image, 0, 0, side, side, 0, 0, 16, 16);
  return c;
});
async function loadTextures(palette, stock = tile?.stock || []) {
  // in a whole world the kinds learnt since it was opened come last: the others keep their places, and their chunks stay as they are
  const first = tile?.world && palette === tile.palette ? tile.world.info.palette.length : palette.length;
  const every = [...palette.slice(0, first), ...stockKinds(stock), ...palette.slice(first)];
  const layers = [];                       // canvases, 16x16
  const byKey = new Map();
  const flat = colour => {
    const [c, g] = smallCanvas();
    g.fillStyle = colour; g.fillRect(0, 0, 16, 16);
    g.fillStyle = '#0004'; g.fillRect(0, 0, 16, 1); g.fillRect(0, 0, 1, 16);
    return c;
  };
  const wanted = new Map();
  for (const p of every) for (const path of [...(p.faces || []), p.front]) if (path) wanted.set(path, null);
  const strips = new Map();                  // water: every frame, as layers that follow each other
  for (const p of every) {
    if (!p.strip || strips.has(p.strip)) continue;
    const image = await blockImage(p.strip).catch(() => null);
    if (!image) continue;
    const frames = [];
    for (let n = 0; n < Math.floor(image.height / image.width); n++) {
      const [c, g] = smallCanvas();
      g.drawImage(image, 0, n * image.width, image.width, image.width, 0, 0, 16, 16);
      frames.push(c);
    }
    strips.set(p.strip, frames);
  }
  await Promise.all([...wanted.keys()].map(async path => wanted.set(path, await blockPicture(path).catch(() => null))));
  // the sprays of leaves round a bush are drawn twice as wide as a block: cut into four block-sized pictures
  const sprays = new Map();
  for (const path of new Set(every.map(p => p.outer).filter(Boolean))) {
    const image = await blockImage(path).catch(() => null);
    if (!image) continue;
    const half = image.width / 2;
    sprays.set(path, [[0, 0], [1, 0], [0, 1], [1, 1]].map(([cx, cy]) => {      // left to right, top to bottom
      const [c, g] = smallCanvas();
      g.drawImage(image, cx * half, cy * half, half, half, 0, 0, 16, 16);
      return c;
    }));
  }
  const layer = (key, make) => {
    if (!byKey.has(key)) { byKey.set(key, layers.length); layers.push(make()); }
    return byKey.get(key);
  };
  const books = new Map();
  for (const path of new Set(every.map(p => p.book).filter(Boolean))) {
    const image = await blockImage(path).catch(() => null);
    if (!image) continue;
    books.set(path, image);
  }
  for (const p of every) {
    p.layers = [0, 1, 2, 3].map(face => {                   // top, bottom, side, front
      const path = face === 3 ? p.front || p.faces?.[2] : p.faces?.[face];
      return path && wanted.get(path) ? layer(path, () => wanted.get(path))
                                      : layer('#' + p.id, () => flat(hashColour(p.id)));
    });
    p.textured = !!(p.faces && p.faces.every(path => path && wanted.get(path)));
    if (p.shape === 'wire' && p.textured) {
      p.layers = [0, 1, 0, 0].map(face => {
        const path = p.faces[face];
        return layer(`${path} at ${p.data}`, () => tinted(wanted.get(path), wireColour(p.data)));
      });
    }
    if (p.shape === 'fire' && p.textured) {               // the two pictures, then the first again, side by side
      const [one, two] = p.faces;
      p.flame = layer(`flame ${one} 0`, () => wanted.get(one));
      layer(`flame ${one} 1`, () => wanted.get(two));
      layer(`flame ${one} 2`, () => wanted.get(one));
    }
    if (books.has(p.book)) {                              // covers 6 x 10 pixels, pages 5 x 8, as the game cuts them
      p.pages = [[0, 0, 6, 10], [16, 0, 6, 10], [1, 11, 5, 8], [13, 11, 5, 8]].map(([x, y, w, h]) =>
        layer(`${p.book} ${x} ${y}`, () => {
          const [c, g] = smallCanvas();
          g.drawImage(books.get(p.book), x, y, w, h, 0, 0, w, h);
          return c;
        }));
    }
    p.spray = sprays.has(p.outer) ? sprays.get(p.outer).map((c, i) => layer(`${p.outer} ${i}`, () => c)) : null;
  }
  waterFrames = 1;
  for (const [path, frames] of strips) {
    const first = layers.length;
    layers.push(...frames);
    for (const p of every) if (p.strip === path) p.layers = [first, first, first, first];
    waterFrames = frames.length;
  }
  if (textureArray) gl.deleteTexture(textureArray);
  textureArray = gl.createTexture();
  gl.bindTexture(gl.TEXTURE_2D_ARRAY, textureArray);
  const count = Math.max(1, layers.length);
  gl.texStorage3D(gl.TEXTURE_2D_ARRAY, 5, gl.RGBA8, 16, 16, count);
  const all = new Uint8Array(count * 1024);                 // all of them in one go: each by itself costs as much
  layers.forEach((c, i) => all.set(pixelsOf(c), i * 1024));
  gl.texSubImage3D(gl.TEXTURE_2D_ARRAY, 0, 0, 0, 0, 16, 16, count, gl.RGBA, gl.UNSIGNED_BYTE, all);
  gl.generateMipmap(gl.TEXTURE_2D_ARRAY);
  gl.texParameteri(gl.TEXTURE_2D_ARRAY, gl.TEXTURE_MIN_FILTER, gl.NEAREST_MIPMAP_LINEAR);
  gl.texParameteri(gl.TEXTURE_2D_ARRAY, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
  stockLayers = new Map(every.map(p => [pictureKey(p), p]));
}

// ---- meshing ------------------------------------------------------------
// face: neighbour offset, texture slot (0 top, 1 bottom, 2 side), brightness, corners (0 = low side, 1 = high side)
const FACES = [
  { n: [0, 1, 0], slot: 0, shade: 1.0,  c: [[0,1,0],[0,1,1],[1,1,1],[1,1,0]] },
  { n: [0,-1, 0], slot: 1, shade: 0.45, c: [[0,0,1],[0,0,0],[1,0,0],[1,0,1]] },
  { n: [0, 0, 1], slot: 2, shade: 0.8,  c: [[0,1,1],[0,0,1],[1,0,1],[1,1,1]] },
  { n: [0, 0,-1], slot: 2, shade: 0.7,  c: [[1,1,0],[1,0,0],[0,0,0],[0,1,0]] },
  { n: [1, 0, 0], slot: 2, shade: 0.65, c: [[1,1,1],[1,0,1],[1,0,0],[1,1,0]] },
  { n: [-1,0, 0], slot: 2, shade: 0.55, c: [[0,1,0],[0,0,0],[0,0,1],[0,1,1]] },
];
const CROSS = [
  [[0,1,0,0,0],[0,0,0,0,1],[1,0,1,1,1],[1,1,1,1,0]],
  [[1,1,0,0,0],[1,0,0,0,1],[0,0,1,1,1],[0,1,1,1,0]],
];
const SEE_THROUGH = /leaves|glass|web|bars|spawner|ice/;
// two upright planes crossing a leaf block from corner to corner, each two blocks wide and two high,
// in quarters that match the four pictures: [layer, corners]
const SPRAY = [1, -1].flatMap(turn => [0, 1, 2, 3].map(quarter => {
  const s = (quarter & 1) - 1, t = -(quarter >> 1);                     // this quarter's left side and bottom
  const at = (a, b, u, v) => [0.5 + a * Math.SQRT1_2, 0.5 + b, 0.5 + a * turn * Math.SQRT1_2, u, v];
  return [quarter, [at(s, t + 1, 0, 0), at(s, t, 0, 1), at(s + 1, t, 1, 1), at(s + 1, t + 1, 1, 0)]];
}));
const FULL = [[0, 0, 0, 1, 1, 1]];
// Which way things face: beds and pumpkins count south, west, north, east; the rest down, up, north, south, west, east.
const HORIZONTAL = [[0,0,1], [-1,0,0], [0,0,-1], [1,0,0]];
const WALLS = [[0,-1,0], [0,1,0], [0,0,-1], [0,0,1], [-1,0,0], [1,0,0]];
const part = (box, opts) => Object.assign(box, { opts });                 // a box with its own way of being painted
const px = n => n / 16;
const slabOf = (inset, height) => [[px(inset), 0, px(inset), 1 - px(inset), px(height), 1 - px(inset)]];

// A box a quarter turn on, n times: north becomes east.
function turnBox(box, n) {
  let out = box;
  for (let i = 0; i < n; i++) out = part([1 - out[5], out[1], out[0], 1 - out[2], out[4], out[3]], box.opts);
  return out;
}
// The little torch that stands on a repeater or comparator, with its corner at (x, z) sixteenths.
const stub = (x, z) => part([px(x), px(2), px(z), px(x + 2), px(7), px(z + 2)],
                            { fit: true, pic: 1, all: true, uv: [px(7), px(6), px(9), px(11)] });

// The lever: a stone foot, and a handle tilted 45 degrees one way or the other. Its data says which side of a block
// it is on (1 east, 2 west, 3 south, 4 north; 5 and 6 the floor, 0 and 7 a ceiling), and 8 that it is on.
const LEVER_SIDES = [[[0,-1,0], [1,0,0]], [[1,0,0], [0,-1,0]], [[-1,0,0], [0,-1,0]], [[0,0,1], [0,-1,0]],
                     [[0,0,-1], [0,-1,0]], [[0,1,0], [0,0,1]], [[0,1,0], [1,0,0]], [[0,-1,0], [0,0,1]]];
function leverParts(data) {
  const [out, long] = LEVER_SIDES[data & 7], wide = cross(out, long);
  const lean = (data & 8 ? 1 : -1) * Math.PI / 4, cos = Math.cos(lean), sin = Math.sin(lean);
  // the eight corners of a box measured across, out from the surface and along
  const corners = (w, n0, n1, l, turn) => [0, 1, 2, 3, 4, 5, 6, 7].map(i => {
    const s = (i & 1 ? w : -w);
    let n = i & 2 ? n1 : n0, a = i & 4 ? l : -l;
    if (turn) [n, a] = [n0 + (n - n0) * cos - a * sin, a * cos + (n - n0) * sin];
    return [0, 1, 2].map(k => 0.5 - out[k] * 0.5 + wide[k] * s + out[k] * n + long[k] * a);
  });
  return [{ at: corners(px(3), 0, px(3), px(4)), pic: 3, side: [4, 13, 12, 16], cap: [5, 4, 11, 12] },      // the foot
          { at: corners(px(1), px(1), px(11), px(1), true), pic: 2, side: [7, 6, 9, 16], cap: [7, 6, 9, 8] }];
}

function frontOf(p, value) {
  if (p.shape === 'bed' || p.facing === 'pumpkin') return HORIZONTAL[value & 3];
  if (p.facing === 'four') return (value & 7) > 1 && WALLS[value & 7] || WALLS[3];
  if (p.facing === 'six') return WALLS[value & 7] || WALLS[3];
  return null;
}
const SIDES = [[0, -1], [0, 1], [-1, 0], [1, 0]];                       // north, south, west, east
const PANEL = t => [[0,0,0,t,1,1], [0,0,0,1,1,t], [1-t,0,0,1,1,1], [0,0,1-t,1,1,1]];   // west, north, east, south

// Stairs beside each other at right angles turn a corner together, as they do in the game. "there(dx, dz)" gives
// the data of the stair in that direction, or null. A stair's data says the way it climbs: east, west, south, north.
const CLIMBS = [[1, 0], [-1, 0], [0, 1], [0, -1]];
function stairTurn(data, there) {
  const way = data & 3, look = dir => there(...CLIMBS[dir]);
  const square = other => other !== null && (other & 4) === (data & 4) && (other & 2) !== (data & 2);
  const free = other => other === null || (other & 7) !== (data & 7);       // no stair running on the same way there
  const ahead = look(way), behind = look(way ^ 1);
  if (square(ahead) && free(look((ahead & 3) ^ 1))) return { inner: false, way: ahead & 3 };    // an outer corner
  if (square(behind) && free(look(behind & 3))) return { inner: true, way: behind & 3 };
  return null;
}
// the same for a stair of the open tile
function stairCornerAt(x, y, z, value) {
  const [sx, , sz] = tile.size;
  return stairTurn(value, (dx, dz) => {
    if (x + dx < 0 || z + dz < 0 || x + dx >= sx || z + dz >= sz) return null;
    const i = (y * sz + z + dz) * sx + x + dx, data = (tile.data[Math.floor(i / 2)] >> (i & 1 ? 0 : 4)) & 15;
    return tile.ids[i] && tile.lookup.get(tile.ids[i] * 16 + data)?.shape === 'stairs' ? data : null;
  });
}

// The boxes, inside one block, that make up a shaped block: [x0, y0, z0, x1, y1, z1].
// Directions follow the legacy block data. "joins[i]" says whether side SIDES[i] has something to connect to.
function shapeBoxes(shape, data, joins) {
  const arms = (lo, hi, y0, y1) => [[lo,y0,0,hi,y1,lo], [lo,y0,hi,hi,y1,1], [0,y0,lo,lo,y1,hi], [hi,y0,lo,1,y1,hi]]
    .filter((_, i) => joins[i]);
  switch (shape) {
    case 'slab': return data & 8 ? [[0,0.5,0,1,1,1]] : [[0,0,0,1,0.5,1]];
    case 'stairs': {                                     // "joins" is the corner it turns, from stairTurn
      const [y0, y1] = data & 4 ? [0, 0.5] : [0.5, 1];
      const half = way => [[0.5,0,1,1], [0,0,0.5,1], [0,0.5,1,1], [0,0,1,0.5]][way];                  // x0, z0, x1, z1
      const both = (a, b) => [Math.max(a[0], b[0]), Math.max(a[1], b[1]), Math.min(a[2], b[2]), Math.min(a[3], b[3])];
      const mine = half(data & 3), turn = joins?.way === undefined ? null : joins;
      const high = !turn ? [mine] : !turn.inner ? [both(mine, half(turn.way))]
        : [mine, both(half(turn.way), half((data & 3) ^ 1))];
      return [data & 4 ? [0,0.5,0,1,1,1] : [0,0,0,1,0.5,1], ...high.map(([x0, z0, x1, z1]) => [x0,y0,z0,x1,y1,z1])];
    }
    case 'path': return slabOf(0, 15);
    case 'flat': return [[0,0,0,1,0.08,1]];
    case 'snow': return [[0,0,0,1,((data & 7) + 1) / 8,1]];
    case 'anvil': {
      const boxes = [[0.125,0,0.125,0.875,0.25,0.875], [0.25,0.25,0.3125,0.75,0.3125,0.6875],
                     [0.375,0.3125,0.25,0.625,0.625,0.75], [0.1875,0.625,0,0.8125,1,1]];
      // the top picture is clear beside the head's face, so the parts below wear plain iron all over
      return (data & 1 ? boxes.map(([a, b, c, d, e, f]) => [c, b, a, f, e, d]) : boxes)
        .map((box, n) => n < 3 ? part(box, { pic: 2, all: true }) : box);
    }
    case 'liquid': return [[0,0,0,1, data & 8 ? 1 : data ? (8 - data) / 9 : 0.88, 1]];   // thinner the further it flowed
    case 'lever': return leverParts(data).map(piece =>                   // for aiming: the space each piece takes
      [Math.min, Math.max].flatMap(most => [0, 1, 2].map(k => most(...piece.at.map(c => c[k])))));
    case 'bed': return slabOf(0, 9);
    case 'portal': return slabOf(0, 13);
    case 'table': return slabOf(0, 12);
    case 'cutter': return slabOf(0, 9);
    case 'detector': return slabOf(0, 6);
    case 'repeater': case 'comparator': {
      const stubs = shape === 'repeater' ? [stub(7, 2), stub(7, 6 + 2 * (data >> 2 & 3))] : [stub(4, 11), stub(10, 11), stub(7, 2)];
      return [...slabOf(0, 2), ...stubs.map(box => turnBox(box, data & 3))];
    }
    case 'rail': return [[0,0,0,1,0.08,1]];
    case 'cake': return slabOf(1, 8);
    case 'plate': return slabOf(1, 1);
    case 'flowerpot': return slabOf(5, 6);
    case 'cactus': return slabOf(1, 16);
    case 'button': {                  // its data is the way it faces: down, up, north, south, west, east
      const boxes = [[px(5),px(14),px(6),px(11),1,px(10)], [px(5),0,px(6),px(11),px(2),px(10)],
                     [px(5),px(6),px(14),px(11),px(10),1], [px(5),px(6),0,px(11),px(10),px(2)],
                     [px(14),px(6),px(5),1,px(10),px(11)], [0,px(6),px(5),px(2),px(10),px(11)]];
      return [boxes[data & 7] || boxes[1]];
    }
    case 'chest': {
      const front = (data & 7) > 1 && (data & 7) < 6 ? data & 7 : 3;
      const latch = { 2: [px(7),px(8),0,px(9),px(11),px(1)], 3: [px(7),px(8),px(15),px(9),px(11),1],
                      4: [0,px(8),px(7),px(1),px(11),px(9)], 5: [px(15),px(8),px(7),1,px(11),px(9)] }[front];
      return [part([px(1),0,px(1),px(15),px(14),px(15)], { fit: true }),
              part(latch, { fit: true, pic: 3, uv: [px(7), px(3), px(9), px(7)] })];
    }
    case 'brewing': {
      const plate = (x0, z0) => part([px(x0),0,px(z0),px(x0 + 6),px(2),px(z0 + 6)], { pic: 1, all: true });
      return [[px(7),0,px(7),px(9),px(14),px(9)], plate(9, 5), plate(2, 1), plate(2, 9)];
    }
    case 'cauldron': return [[0,0,0,px(2),1,1], [px(14),0,0,1,1,1], [px(2),0,0,px(14),1,px(2)],
                             [px(2),0,px(14),px(14),1,1], part([px(2),px(3),px(2),px(14),px(4),px(14)], { pic: 2, all: true })];
    case 'hopper': return [[0,px(10),0,1,1,1], part([px(4),px(4),px(4),px(12),px(10),px(12)], { pic: 2, all: true }),
                          part([px(6),0,px(6),px(10),px(4),px(10)], { pic: 2, all: true })];
    case 'torch': {
      const wall = { 1: [1, 0], 2: [-1, 0], 3: [0, 1], 4: [0, -1] }[data & 7];
      if (!wall) return [[0.4375,0,0.4375,0.5625,0.625,0.5625]];
      const [x, z] = wall.map(w => 0.5 - w * 0.34);
      return [[x - 0.16, px(3), z - 0.16, x + 0.16, px(13), z + 0.16]];
    }
    case 'wire': return [[0,0,0,1,px(1),1]];
    case 'fire': return [[0,0,0,1,1,1]];
    case 'cocoa': {                                      // a pod hung on the side of its log: south, turned by the data
      const age = Math.min(2, data >> 2 & 3);
      const [box, side, cap] = [[[6,7,11,10,12,15], [11,4,15,9], 4], [[5,5,9,11,12,15], [9,4,15,11], 6],
                                [[4,3,7,12,12,15], [7,4,15,13], 7]][age];
      const how = uv => ({ fit: true, all: true, pic: 2, uv: uv.map(px), cap: [0, 0, cap, cap].map(px), outline: true });
      return [part(box.map(px), how(side)),
              part([px(7.9), px(12), px(12), px(8.1), 1, 1], how([12, 0, 16, 4]))].map(b => turnBox(b, data & 3));
    }
    case 'fence': return [[0.375,0,0.375,0.625,1,0.625],
                          ...arms(0.4375, 0.5625, 0.375, 0.5625), ...arms(0.4375, 0.5625, 0.75, 0.9375)];
    case 'wall': return [[0.25,0,0.25,0.75,1,0.75], ...arms(0.3125, 0.6875, 0, 0.8125)];
    case 'pane': return [[0.4375,0,0.4375,0.5625,1,0.5625], ...arms(0.4375, 0.5625, 0, 1)];
    case 'gate': {
      const boxes = [[0,0.3125,0.4375,0.125,1,0.5625], [0.875,0.3125,0.4375,1,1,0.5625]];
      if (!(data & 4)) boxes.push([0.125,0.375,0.4375,0.875,0.5625,0.5625], [0.125,0.75,0.4375,0.875,0.9375,0.5625]);
      return data & 1 ? boxes.map(([a, b, c, d, e, f]) => [c, b, a, f, e, d]) : boxes;
    }
    case 'ladder': return [PANEL(0.0625)[{ 2: 3, 3: 1, 4: 2, 5: 0 }[data] ?? 1]];
    case 'door': return [PANEL(0.1875)[(data + (data & 4 ? 1 : 0)) & 3]];
    case 'trapdoor': return data & 8 ? [PANEL(0.1875)[data & 3]] : data & 4 ? [[0,0.8125,0,1,1,1]] : [[0,0,0,1,0.1875,1]];
    case 'vine': {
      const boxes = [[1, 3], [2, 0], [4, 1], [8, 2]].filter(([bit]) => data & bit).map(([, i]) => PANEL(0.0625)[i]);
      return boxes.length ? boxes : [[0,0.9375,0,1,1,1]];
    }
    default: return FULL;
  }
}

// One face of one box: which of the block's pictures it shows (0 top, 1 bottom, 2 side, 3 front) and its corners
// as [x, y, z, u, v] inside the block. Null for a face that is never seen.
const SHEETS = new Set(['rail', 'flat', 'ladder', 'vine']);
// The narrow edges of a door or trapdoor are painted from the plain top rows of its picture: the part that would
// fall there otherwise takes in bits of hinges and handles.
function plainEdge(points, box, n) {
  const thin = [0, 1, 2].find(k => box[k + 3] - box[k] < 0.25);
  if (thin === undefined || n[thin]) return;                         // a broad side keeps the whole picture
  const long = [0, 1, 2].find(k => k !== thin && !n[k]), along = k => point => (point[k] - box[k]) / (box[k + 3] - box[k]);
  for (const point of points) {
    point[3] = px(1) + along(long)(point) * px(14);
    point[4] = along(thin)(point) * px(3);
  }
}
function faceOf(p, value, box, face) {
  const n = face.n, opts = box.opts || {}, front = frontOf(p, value), towards = a => dot(a, n);
  if (SHEETS.has(p.shape)) {      // one flat picture, facing into the block: thin sides would show its outer rows
    const thin = [0, 1, 2].find(k => box[k + 3] - box[k] < 0.1);
    if (thin !== undefined && (!n[thin] || (n[thin] > 0) !== (box[thin] < 0.5))) return null;
  }
  let pic = face.slot, along = null, right = null;          // where the top and the right of the picture point
  if (p.shape === 'log') {
    const axis = value >> 2;                                // 0 upright, 1 lying east-west, 2 north-south
    if (axis === 1 || axis === 2) {
      const lie = axis === 1 ? [1,0,0] : [0,0,1];
      if (towards(lie)) pic = 0; else { pic = 2; along = lie; }
    } else if (axis === 3) pic = 2;
  } else if (p.shape === 'door') {
    pic = value & 8 ? 2 : 0;                                // the two halves have a picture each
  } else if (p.shape === 'bed') {
    const head = value & 8, ahead = towards(front);
    if (ahead === (head ? -1 : 1)) return null;             // where the two halves meet
    if (ahead) pic = 3;
    else if (n[1] > 0) along = cross(n, front);             // the pillow lies towards the head
    else if (!n[1]) right = front;                          // the long sides, seen from either side
  } else if ((p.shape === 'repeater' || p.shape === 'comparator') && n[1] > 0 && !opts.all) {
    along = [[0,0,-1], [1,0,0], [0,0,1], [-1,0,0]][value & 3];
  } else if (p.shape === 'anvil' && n[1] > 0 && value & 1) {
    along = [1,0,0];
  } else if (p.shape === 'rail' && n[1] > 0) {
    if (p.front && value >= 6 && value <= 9) { pic = 3; along = [[0,0,-1], [1,0,0], [0,0,1], [-1,0,0]][value - 6]; }
    else { pic = 2; along = (value & 7) >= 1 && (value & 7) <= 3 ? [1,0,0] : [0,0,-1]; }
  } else if (front) {
    const ahead = towards(front);
    if (ahead === 1) pic = 3;
    else if (p.turnsSides) { if (ahead === -1) pic = 1; else { pic = 2; along = front; } }
    else if (!n[1]) pic = 2;
  } else if (p.name === 'crafting_table' && !n[1]) {
    pic = n[2] ? 3 : 2;                                     // a crafting table: its front on two sides
  }
  if (opts.pic !== undefined && (opts.all || opts.pic === 3 || n[1] > 0)) pic = opts.pic;
  const points = face.c.map(([cx, cy, cz]) => {
    const at = [box[cx ? 3 : 0], box[cy ? 4 : 1], box[cz ? 5 : 2]];
    const q = opts.fit ? at.map((v, i) => (v - box[i]) / (box[i + 3] - box[i])) : at;
    const c = q.map(v => v - 0.5);
    let u, v;
    if (along) { u = dot(c, cross(along, n)) + 0.5; v = 0.5 - dot(c, along); }
    else {
      u = right ? dot(c, right) + 0.5 : n[1] ? q[0] : n[2] ? (n[2] > 0 ? q[0] : 1 - q[0]) : (n[0] > 0 ? 1 - q[2] : q[2]);
      v = n[1] ? (n[1] > 0 ? q[2] : 1 - q[2]) : 1 - q[1];
    }
    const rect = opts.cap && n[1] ? opts.cap : opts.uv;            // the part of the picture this face shows
    if (rect) { u = rect[0] + u * (rect[2] - rect[0]); v = rect[1] + v * (rect[3] - rect[1]); }
    // a rail that climbs rises a whole block: toward the east (2), west (3), north (4) or south (5)
    const climb = p.shape === 'rail' && [at[0], 1 - at[0], 1 - at[2], at[2]][(value & 7) - 2] || 0;
    return [at[0], at[1] + climb, at[2], u, v];
  });
  if (p.shape === 'door' || p.shape === 'trapdoor') plainEdge(points, box, n);
  return { pic, points };
}

class Builder {
  constructor() { this.data = new Float32Array(1 << 12); this.used = 0; this.quads = 0; }
  quad(points, x, y, z, layer, shade) {                  // points: 4 of [x, y, z, u, v] inside the block
    if (this.used + 28 > this.data.length) {
      const bigger = new Float32Array(this.data.length * 2); bigger.set(this.data); this.data = bigger;
    }
    const d = this.data;
    for (const [px, py, pz, u, v] of points) {
      d[this.used++] = x + px; d[this.used++] = y + py; d[this.used++] = z + pz;
      d[this.used++] = u; d[this.used++] = v; d[this.used++] = layer;
      d[this.used++] = shade;
    }
    this.quads++;
  }
  upload() {
    const vao = gl.createVertexArray(); gl.bindVertexArray(vao);
    const vertices = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, vertices);
    gl.bufferData(gl.ARRAY_BUFFER, this.data.subarray(0, this.used), gl.STATIC_DRAW);
    [[0, 3, 0], [1, 3, 12], [2, 1, 24]].forEach(([i, size, offset]) => {
      gl.enableVertexAttribArray(i); gl.vertexAttribPointer(i, size, gl.FLOAT, false, 28, offset);
    });
    const index = new Uint32Array(this.quads * 6);
    for (let q = 0, i = 0; q < this.quads * 4; q += 4) {
      index[i++] = q; index[i++] = q + 1; index[i++] = q + 2;
      index[i++] = q; index[i++] = q + 2; index[i++] = q + 3;
    }
    const indices = gl.createBuffer(); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, indices);
    gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, index, gl.STATIC_DRAW);
    gl.bindVertexArray(null);
    return { vao, count: index.length, buffers: [vertices, indices] };
  }
}

// The blocks are drawn in squares of CHUNK by CHUNK columns. After an edit only those that look different are
// built again: the ones holding a changed block, and the neighbour of a changed block on a square's edge.
const CHUNK = 32;
function changedChunks(across, along) {
  const [sx, , sz] = tile.size, { ids, data } = tile, was = meshed.ids, wasData = meshed.data;
  const stale = new Set();
  const touch = i => {
    const x = i % sx, z = Math.floor(i / sx) % sz;
    for (const [nx, nz] of [[x, z], [x - 1, z], [x + 1, z], [x, z - 1], [x, z + 1]]) {
      if (nx >= 0 && nz >= 0 && nx < sx && nz < sz) stale.add(Math.floor(nz / CHUNK) * across + Math.floor(nx / CHUNK));
    }
  };
  for (let i = 0; i < ids.length; i++) if (ids[i] !== was[i]) touch(i);
  for (let i = 0; i < data.length; i++) if (data[i] !== wasData[i]) {
    if ((data[i] ^ wasData[i]) & 0xF0) touch(i * 2);
    if ((data[i] ^ wasData[i]) & 0x0F) touch(i * 2 + 1);
  }
  return stale;
}

// Fills builders with the square of CHUNK by CHUNK columns at (x0, z0) of any box of blocks.
function filler([sx, sy, sz], ids, data, lookup) {
  const dataAt = i => (data[i >> 1] >> (i & 1 ? 0 : 4)) & 15;
  const infoAt = i => ids[i] ? lookup.get(ids[i] * 16 + dataAt(i)) : null;
  // does the block at i hide the face of a neighbour? Asked for every side of every block, so kept for each kind
  const hiding = [];
  const hides = i => {
    if (!ids[i]) return false;
    const key = ids[i] * 16 + dataAt(i);
    if (hiding[key] === undefined) {
      const p = lookup.get(key);
      hiding[key] = !!p && (p.shape === 'cube' || p.shape === 'log') && !SEE_THROUGH.test(p.name || '');
    }
    return hiding[key];
  };
  const joinsTo = (x, z, y, shape) => SIDES.map(([dx, dz]) => {
    const nx = x + dx, nz = z + dz;
    if (nx < 0 || nz < 0 || nx >= sx || nz >= sz) return false;
    const j = (y * sz + nz) * sx + nx, p = infoAt(j);
    if (!p) return false;
    if (hides(j) || p.shape === 'path') return true;
    return shape === 'pane' ? p.shape === 'pane' || /glass/.test(p.name || '') : ['fence', 'wall', 'gate'].includes(p.shape);
  });
  const kindOf = j => { const p = infoAt(j); return p?.shape === 'liquid' ? (/water/.test(p.name) ? 'water' : 'lava') : null; };
  const holds = j => { const p = infoAt(j); return !!p && !['cross', 'torch', 'fire', 'wire', 'none', 'liquid'].includes(p.shape); };
  const look = (x, y, z) => x >= 0 && y >= 0 && z >= 0 && x < sx && y < sy && z < sz ? infoAt((y * sz + z) * sx + x) : null;
  // redstone dust: flat on the ground, only the arms that lead somewhere
  const dust = (out, x, y, z, p) => {
    const arms = wireArms(x, y, z, look), on = arms.map(Boolean), h = 1 / 64;
    const count = on.filter(Boolean).length;
    if (!count) on.fill(true);
    else if (count === 1) on[(on.indexOf(true) + 2) % 4] = true;
    const flat = (x0, z0, x1, z1, layer, turned) => out.quad([[x0, z0], [x0, z1], [x1, z1], [x1, z0]].map(([a, b]) =>
      [a, h, b, turned ? b : a, turned ? a : b]), x, y, z, layer, 1);
    if (on[0] && on[2] && !on[1] && !on[3]) flat(0, 0, 1, 1, p.layers[1], true);
    else if (on[1] && on[3] && !on[0] && !on[2]) flat(0, 0, 1, 1, p.layers[1], false);
    else {
      const a = px(4), b = px(12);
      flat(a, a, b, b, p.layers[0], false);
      [[a, 0, b, a], [b, a, 1, b], [a, b, b, 1], [0, a, a, b]].forEach((r, way) => { if (on[way]) flat(...r, p.layers[0], false); });
    }
    arms.forEach((arm, way) => {
      if (arm !== 'up') return;
      const [dx, dz] = SIDEWAYS[way];
      out.quad([[0, 1], [0, 0], [1, 0], [1, 1]].map(([s, t]) =>
        [dx ? 0.5 + dx * (0.5 - h) : s, t, dz ? 0.5 + dz * (0.5 - h) : s, t, s]), x, y, z, p.layers[1], 0.9);
    });
  };
  // Iron bars and panes are flat sheets from the middle to each neighbour they join, as Minecraft draws bars: as
  // little boxes their inner faces lay on one another and flickered through the gaps.
  const bars = (out, x, y, z, p, joins) => {                  // joins: north, south, west, east
    const [north, south, west, east] = joins, alone = !joins.some(Boolean), layer = p.layers[2];
    const open = !(y + 1 < sy && infoAt((y * sz + z) * sx + x + sx * sz)?.shape === 'pane');
    const sheet = (from, to, eastWest) => {
      const points = [[from, 1], [from, 0], [to, 0], [to, 1]];
      out.quad(points.map(([a, h]) => eastWest ? [a, h, 0.5, a, 1 - h] : [0.5, h, a, a, 1 - h]), x, y, z, layer, eastWest ? 0.8 : 0.65);
    };
    if (alone) { sheet(px(7), px(9), true); sheet(px(7), px(9), false); }
    if (north || south) sheet(north ? 0 : 0.5, south ? 1 : 0.5, false);
    if (west || east) sheet(west ? 0 : 0.5, east ? 1 : 0.5, true);
    if (!open) return;
    const cap = (x0, z0, x1, z1, turned) => out.quad([[x0, z0], [x0, z1], [x1, z1], [x1, z0]].map(([a, b]) =>
      [a, 1, b, turned ? b : a, turned ? a : b]), x, y, z, layer, 1);
    const [low, high] = [px(7), px(9)];
    cap(low, low, high, high, false);
    if (north) cap(low, 0, high, low, true);
    if (south) cap(low, high, high, 1, true);
    if (west) cap(0, low, low, high, false);
    if (east) cap(high, low, 1, high, false);
  };
  // The lever's two pieces.
  const lever = (out, x, y, z, p, value) => {
    const faces = [[[2, 6, 7, 3], 1, 'cap'], [[0, 1, 5, 4], 0.5, 'cap'], [[2, 0, 4, 6], 0.65], [[7, 5, 1, 3], 0.65],
                   [[3, 1, 0, 2], 0.8], [[6, 4, 5, 7], 0.8]];
    for (const piece of leverParts(value)) {
      for (const [corners, shade, end] of faces) {
        const [u0, v0, u1, v1] = piece[end || 'side'].map(px), uv = [[u0, v0], [u0, v1], [u1, v1], [u1, v0]];
        out.quad(corners.map((c, i) => [...piece.at[c], ...uv[i]]), x, y, z, p.layers[piece.pic], shade);
      }
    }
  };
  // A torch: its picture stood up four times round the stick, which is what gives it the flanges of light.
  const torch = (out, x, y, z, p, value) => {
    const wall = { 1: [1, 0], 2: [-1, 0], 3: [0, 1], 4: [0, -1] }[value & 7], lit = !!glowOf(p.name);
    const split = px(/redstone/.test(p.name) ? 7 : 8);
    const cos = Math.cos(Math.PI / 8), sin = Math.sin(Math.PI / 8);        // on a wall it leans out 22.5 degrees
    const put = ([a, b, c, u, v]) => {
      if (!wall) return [a, b, c, u, v];
      const [wx, wz] = wall, along = (a - 0.5) * wx + (c - 0.5) * wz, across = (c - 0.5) * wx - (a - 0.5) * wz;
      const away = along * cos + b * sin - 0.5;
      return [0.5 + wx * away - wz * across, px(3.5) + b * cos - along * sin, 0.5 + wz * away + wx * across, u, v];
    };
    const add = (points, glows) => out.quad(points.map(put), x, y, z, p.layers[2], glows && lit ? 2.9 : 0.9);
    for (const [low, high] of [[0, split], [split, 1]]) for (const at of [px(7), px(9)]) {
      add([[0, high, at, 0, 1 - high], [0, low, at, 0, 1 - low], [1, low, at, 1, 1 - low], [1, high, at, 1, 1 - high]], low > 0);
      add([[at, high, 0, 0, 1 - high], [at, low, 0, 0, 1 - low], [at, low, 1, 1, 1 - low], [at, high, 1, 1, 1 - high]], low > 0);
    }
    const [a, b, top] = [px(7), px(9), px(10)];
    add([[a, top, a], [a, top, b], [b, top, b], [b, top, a]].map(([i, j, k]) => [i, j, k, i, k - px(1)]), true);
  };
  // Floor fire: flames leaning in from the four sides, and two crossed in the middle, flickering.
  const flames = (out, x, y, z, p) => {
    const near = 0.02, lean = 0.3, tall = 1.25, layer = n => p.flame + n;
    const side = [[0, tall, lean, 0, 0], [0, 0, near, 0, 1], [1, 0, near, 1, 1], [1, tall, lean, 1, 0]];
    [([a, b, c, u, v]) => [a, b, c, u, v], ([a, b, c, u, v]) => [1 - c, b, a, u, v],
     ([a, b, c, u, v]) => [1 - a, b, 1 - c, u, v], ([a, b, c, u, v]) => [c, b, 1 - a, u, v]].forEach((turn, way) =>
      out.quad(side.map(turn), x, y, z, layer(way % 2), 12.9));
    CROSS.forEach((points, n) => out.quad(points, x, y, z, layer(1 - n), 12.9));
  };
  // The enchanting table's book, open and floating above it.
  const book = (out, x, y, z, p) => {
    const half = (way, layer, long, deep, from, rise) => {
      const u = long / 16, v = deep / 16, z0 = px(8 - deep / 2), z1 = px(8 + deep / 2), tip = px(8 + way * long);
      out.quad([[px(8), px(from), z0, 0, 0], [px(8), px(from), z1, 0, v], [tip, px(from + rise), z1, u, v],
                [tip, px(from + rise), z0, u, 0]], x, y, z, layer, 21);
    };
    half(1, p.pages[0], 6, 10, 14, 2.6); half(-1, p.pages[1], 6, 10, 14, 2.6);
    half(1, p.pages[2], 5, 8, 14.7, 2.3); half(-1, p.pages[3], 5, 8, 14.7, 2.3);
  };
  // How high a liquid stands at the grid corner (x, z), from the four blocks round it, as Minecraft works it out.
  const cornerHeight = (x, y, z, kind) => {
    let total = 0, weight = 0;
    for (const cx of [x - 1, x]) for (const cz of [z - 1, z]) {
      if (cx < 0 || cz < 0 || cx >= sx || cz >= sz) continue;
      const j = (y * sz + cz) * sx + cx;
      if (y + 1 < sy && kindOf(j + sx * sz) === kind) return 1;
      if (kindOf(j) === kind) {
        const value = dataAt(j), full = !value || value & 8, count = full ? 10 : 1;
        total += (full ? 8 / 9 : (8 - value) / 9) * count;
        weight += count;
      } else if (!holds(j)) weight++;                        // open air pulls the surface down
    }
    return weight ? total / weight : 0;
  };
  const pour = (out, x, y, z, i, p, lit) => {
    const kind = kindOf(i), high = [0, 1].map(cx => [0, 1].map(cz => cornerHeight(x + cx, y, z + cz, kind)));
    for (const face of FACES) {
      const [dx, dy, dz] = face.n, nx = x + dx, ny = y + dy, nz = z + dz;
      const inside = nx >= 0 && ny >= 0 && nz >= 0 && nx < sx && ny < sy && nz < sz, j = (ny * sz + nz) * sx + nx;
      if (inside && (kindOf(j) === kind || (hides(j) && (dy !== 1 || high.flat().every(h => h > 0.999))))) continue;
      if (dy === -1 && y === 0) continue;
      const points = face.c.map(([cx, cy, cz]) => {
        const h = cy ? high[cx][cz] : 0;
        const u = dy ? cx : dz ? (dz > 0 ? cx : 1 - cx) : (dx > 0 ? 1 - cz : cz);
        return [cx, h, cz, u, dy ? (dy > 0 ? cz : 1 - cz) : 1 - h];
      });
      out.quad(points, x, y, z, p.layers[face.slot], lit ? 2 + face.shade : face.shade);
    }
  };
  const fill = (solid, liquid, x0, z0, wide = CHUNK, skip = null) => {        // skip: 1 for blocks known to be out of sight
  for (let y = 0; y < sy; y++) {
    for (let z = z0; z < Math.min(sz, z0 + wide); z++) {
      for (let x = x0; x < Math.min(sx, x0 + wide); x++) {
        const i = (y * sz + z) * sx + x;
        const b = ids[i];
        if (!b || skip?.[i]) continue;
        const value = dataAt(i), p = lookup.get(b * 16 + value);
        if (!p) { unknownBlocks.add(b * 16 + value); continue; }        // learnt after, and drawn again
        if (p.shape === 'none') continue;
        if (p.shape === 'cross') {
          for (const points of CROSS) solid.quad(points, x, y, z, p.layers[2], glowOf(p.name) ? 2.9 : 0.9);
          if (p.flower) {             // sunflower head, facing east: its front, and its back just behind
            solid.quad([[0.57,1,1,0,0],[0.57,0,1,0,1],[0.57,0,0,1,1],[0.57,1,0,1,0]], x, y, z, p.layers[0], 1);
            solid.quad([[0.56,1,0,0,0],[0.56,0,0,0,1],[0.56,0,1,1,1],[0.56,1,1,1,0]], x, y, z, p.layers[1], 0.8);
          }
          continue;
        }
        if (p.spray) {                 // only where the bush meets the open: buried sprays would never show
          const open = [[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, 0, 1], [0, 0, -1]].some(([dx, dy, dz]) => {
            const nx = x + dx, ny = y + dy, nz = z + dz;
            if (nx < 0 || ny < 0 || nz < 0 || nx >= sx || ny >= sy || nz >= sz) return true;
            const j = (ny * sz + nz) * sx + nx;
            return !hides(j) && !/leaves/.test((infoAt(j) || {}).name || '');
          });
          if (open) for (const [quarter, points] of SPRAY) solid.quad(points, x, y, z, p.spray[quarter], 0.85);
        }
        const joins = ['fence', 'wall', 'pane'].includes(p.shape) ? joinsTo(x, z, y, p.shape)
          : p.shape === 'stairs' ? stairTurn(value, (dx, dz) => {
            if (x + dx < 0 || z + dz < 0 || x + dx >= sx || z + dz >= sz) return null;
            const j = (y * sz + z + dz) * sx + x + dx;
            return infoAt(j)?.shape === 'stairs' ? dataAt(j) : null;
          }) : null;
        if (p.shape === 'pane') { bars(solid, x, y, z, p, joins); continue; }
        if (p.shape === 'lever') { lever(solid, x, y, z, p, value); continue; }
        // the upper half of a door faces the way the lower half does
        const facing = p.shape === 'door' && value & 8 && y > 0 ? dataAt(i - sx * sz) & 7 | 8 : value;
        const out = p.shape === 'liquid' && /water/.test(p.name) ? liquid : solid;     // lava stays solid
        const lit = !!glowOf(p.name);
        if (p.shape === 'liquid') { pour(out, x, y, z, i, p, lit); continue; }
        if (p.shape === 'wire') { dust(out, x, y, z, p); continue; }
        if (p.shape === 'torch') { torch(out, x, y, z, p, value); continue; }
        if (p.shape === 'fire' && p.flame !== undefined) { flames(out, x, y, z, p); continue; }
        if (p.pages) book(out, x, y, z, p);
        const boxes = shapeBoxes(p.shape, p.shape === 'door' ? facing & 7 : value, joins);
        if (p.shape === 'brewing') solid.quad([[0,1,0.5,0,0],[0,0,0.5,0,1],[1,0,0.5,1,1],[1,1,0.5,1,0]], x, y, z, p.layers[2], 0.8);
        for (const box of boxes) {
          for (const face of FACES) {
            const [dx, dy, dz] = face.n;
            const edge = dx ? box[dx > 0 ? 3 : 0] === (dx > 0 ? 1 : 0)
                       : dy ? box[dy > 0 ? 4 : 1] === (dy > 0 ? 1 : 0)
                       : box[dz > 0 ? 5 : 2] === (dz > 0 ? 1 : 0);
            const nx = x + dx, ny = y + dy, nz = z + dz;
            const inside = nx >= 0 && ny >= 0 && nz >= 0 && nx < sx && ny < sy && nz < sz;
            const j = (ny * sz + nz) * sx + nx;
            if (edge && inside && hides(j)) continue;
            // A path is a sixteenth short: it covers what is under it, and the sides of other paths.
            if (edge && inside && dy !== -1 && (dy === 1 || p.shape === 'path') && infoAt(j)?.shape === 'path') continue;
            if (dy === -1 && y === 0) continue;
            const drawn = faceOf(p, facing, box, face);
            if (drawn) out.quad(drawn.points, x, y, z, p.layers[drawn.pic], lit ? 2 + face.shade : face.shade);
          }
        }
      }
    }
  }
  };
  return fill;
}

const unknownBlocks = new Set();             // blocks met while drawing that there is no picture for yet
const givenUp = new Set();

// Fetch what is needed to draw them. True if there is now more to draw.
async function learnBlocks() {
  const kinds = kindsById(), strange = [];
  let added = false;
  for (const key of unknownBlocks) {
    if (givenUp.has(key)) continue;
    const id = key >> 4, value = key & 15, known = kinds.get(id);
    if (known) { addKind(known, value); added = true; } else strange.push(`${id}:${value}`);
    givenUp.add(key);                          // once only, whether or not it works
    console.warn('No picture for block', id, value, known?.name);
  }
  unknownBlocks.clear();
  if (added) await loadTextures(tile.palette);
  if (strange.length) status(`Unknown blocks, not shown: ${strange.join(', ')}`, undefined, true);
  return added;
}

async function buildMesh(touched) {
  const [sx, , sz] = tile.size, { ids, data } = tile;
  const across = Math.ceil(sx / CHUNK), along = Math.ceil(sz / CHUNK);
  const fresh = !meshed || meshed.tile !== tile || meshed.textures !== textureArray;
  const stale = fresh ? Array.from({ length: across * along }, (_, i) => i) : touched || [...changedChunks(across, along)];
  const fill = filler(tile.size, ids, data, tile.lookup);
  const built = new Map();
  for (const [n, chunk] of stale.entries()) {
    const solid = new Builder(), liquid = new Builder();
    fill(solid, liquid, (chunk % across) * CHUNK, Math.floor(chunk / across) * CHUNK);
    built.set(chunk, [solid, liquid].map((builder, blend) =>
      builder.quads ? { ...builder.upload(), blend: blend === 1, quads: builder.quads } : null));
    if (fresh && n % 4 === 3) { status('Building the 3D view…', n / stale.length); await nextFrame(); }
  }
  // swap them in all at once, so a frame never shows half an edit
  const chunks = fresh ? new Map() : meshed.chunks;
  const drop = pair => { for (const m of pair) if (m) { gl.deleteVertexArray(m.vao); m.buffers.forEach(b => gl.deleteBuffer(b)); } };
  if (fresh && meshed) for (const pair of meshed.chunks.values()) drop(pair);
  for (const [chunk, pair] of built) {
    if (chunks.has(chunk)) drop(chunks.get(chunk));
    chunks.set(chunk, pair);
  }
  meshed = { tile, textures: textureArray, ids, data, chunks };
  meshes = [...chunks.values()].flat().filter(Boolean);
  if (around) await around.mesh();
  if (unknownBlocks.size && await learnBlocks()) return buildMesh(stale);
  return meshes.reduce((total, mesh) => total + mesh.quads, 0);
}

// ---- models: objects the game places on top of the blocks ----------------
let modelMeshes = [];                       // one per texture: [{vao, count, texture, buffers}]
const modelTextures = new Map();            // texture key -> GL texture

async function unpackModels(list) {
  for (const m of list) {
    if (m.motion) {
      m.motion.positions = new Float32Array((await inflate(m.motion.positions)).buffer);
      m.motion.bones = await inflate(m.motion.bones);
      m.motion.weights = await inflate(m.motion.weights);
    }
    if (m.effect === 'particles' || m.effect === 'light') continue;
    m.positions = new Float32Array((await inflate(m.positions)).buffer);
    m.uvs = new Float32Array((await inflate(m.uvs)).buffer);
    m.indices = new Uint32Array((await inflate(m.indices)).buffer);
  }
}

async function loadModelTexture(key, plain = '#8a8a8a') {
  const stored = key || plain;
  if (modelTextures.has(stored)) return stored;
  let source = document.createElement('canvas'); source.width = source.height = 1;
  const g = source.getContext('2d'); g.fillStyle = plain; g.fillRect(0, 0, 1, 1);
  if (key) {
    const image = new Image();
    image.src = '/modeltex/' + encodeURIComponent(key);
    try { await image.decode(); source = image; } catch { console.warn(`texture not loaded: ${key}`); }
  }
  const texture = gl.createTexture();
  gl.bindTexture(gl.TEXTURE_2D, texture);
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, source);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
  modelTextures.set(stored, texture);
  return stored;
}

// The objects that stand under the lights shown: each set has lamps and decorations of its own.
function objectsOf(from) {
  return [...from.models, ...(($('night').checked ? from.nightModels : from.dayModels) || [])];
}

// A marked area's objects, each with the way from its own place to its place in the map.
function areaModels(area) {
  const piece = area.variants[area.chosen];
  if (!piece) return [];
  const [px, , pz] = piece.size;
  const turned = area.size[0] === pz && area.size[2] === px && px !== pz;      // same rule as the blocks
  // A piece turned by hand comes with its blocks turned, but its objects are still where it was made.
  const quarters = piece.turn || (turned ? 1 : 0);
  const [w, d] = piece.turn % 2 ? [pz, px] : [px, pz];                          // its size as made
  const round = [(x, z) => [x, z], (x, z) => [d - z, x], (x, z) => [w - x, d - z], (x, z) => [z, w - x]][quarters];
  const move = ([x, y, z]) => {
    const [tx, tz] = round(x, z);
    return [area.pos[0] + tx, area.pos[1] - piece.lift + y, area.pos[2] + tz];
  };
  const known = {}, copiesOf = {};                             // the piece's parts that are props
  for (const [key, thing] of Object.entries(tile.movable)) {
    if (thing.kind === 'prop' && key.startsWith('prop:')) for (const ref of [key.slice(5), ...(thing.also || [])]) known[ref] = key;
  }
  for (const copy of Object.values(tile.copies)) (copiesOf[copy.of] ||= []).push(copy.pos);
  return objectsOf(piece).flatMap(model => {
    const key = known[`${piece.id}/${model.copy || model.actor}`];
    if (!key) return [{ model, move }];
    const home = tile.movable[key].pos;                         // itself, where it was put, and its copies
    return [tile.moved[key] || home, ...(copiesOf[key] || [])].filter(pos => pos.length).map(pos => {
      const by = pos.map((v, i) => v - home[i]);
      return { model, move: p => move([p[0] + by[0], p[1] + by[1], p[2] + by[2]]) };
    });
  });
}

// The tile's own objects, plus those of whichever prefab is chosen in each marked area.
function placedModels() {
  // The tile's own objects go where they were moved, and again for each copy; a removed one has [] for a place.
  const placed = [], shifted = by => ([x, y, z]) => [x + by[0], y + by[1], z + by[2]];
  const copiesOf = {};
  for (const copy of Object.values(tile.copies)) (copiesOf[copy.of] ||= []).push(copy.pos);
  const known = {};                                            // the same thing in the other season's map too
  for (const [key, thing] of Object.entries(tile.movable)) {
    if (thing.kind === 'object') for (const ref of thing.also || []) known[`object:${ref}`] = key;
  }
  for (const model of objectsOf(tile)) {
    const key = known[`object:${model.actor}`] || `object:${model.actor}`, thing = tile.movable[key];
    if (!thing) { placed.push({ model, move: p => p }); continue; }
    for (const pos of [tile.moved[key] || thing.pos, ...(copiesOf[key] || [])]) {
      if (pos.length) placed.push({ model, move: shifted(pos.map((v, i) => v - thing.pos[i])) });
    }
  }
  for (const area of allAreas()) if (!(lifted?.out && area.key === lifted.key)) placed.push(...areaModels(area));
  return placed;
}

// A solid object goes in with the others that are drawn the same way; one that moves gets a buffer of its own.
async function addModel(groups, movers, model, move) {
  const texture = await loadModelTexture(model.texture);
  const glow = await loadModelTexture(model.glow, '#000000');
  const shine = model.shine && { colour: model.shine.colour, speed: model.shine.speed,
    mask: modelTextures.get(await loadModelTexture(model.shine.mask)) };
  const key = model.motion ? movers.length : `${texture} ${glow} ${model.frames} ${model.shine ? model.shine.mask : ''} ${model.flow || 0}`;
  if (!groups.has(key)) groups.set(key, { texture, glow, shine, flow: model.flow, frames: model.frames, vertices: [], indices: [] });
  if (model.motion) movers.push({ key, model, move });
  const group = groups.get(key), base = group.vertices.length / 5;
  for (let v = 0; v < model.positions.length / 3; v++) {
    group.vertices.push(...move(model.positions.subarray(v * 3, v * 3 + 3)), model.uvs[v * 2], model.uvs[v * 2 + 1]);
  }
  for (const i of model.indices) group.indices.push(base + i);
}

function uploadModels(groups, movers) {
  return [...groups].map(([key, group]) => {
    const vao = gl.createVertexArray(); gl.bindVertexArray(vao);
    const vertices = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, vertices);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(group.vertices), gl.STATIC_DRAW);
    gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 20, 0);
    gl.enableVertexAttribArray(1); gl.vertexAttribPointer(1, 2, gl.FLOAT, false, 20, 12);
    const indices = gl.createBuffer(); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, indices);
    gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, new Uint32Array(group.indices), gl.STATIC_DRAW);
    gl.bindVertexArray(null);
    const mover = movers.find(m => m.key === key);
    return { vao, count: group.indices.length, frames: group.frames, flow: group.flow, shine: group.shine, buffers: [vertices, indices],
             mover: mover && { ...mover, data: new Float32Array(group.vertices), shown: 0, progress: 0 },
             texture: modelTextures.get(group.texture), glow: modelTextures.get(group.glow) };
  });
}

// One of each mob a spawn spot may bring out, side by side within the spot, shrunk if need be so that each
// keeps to its own share of it. Spots sharing a kind share its mesh.
function mobParts() {
  if (!tile.mobSpots || !$('showMobs').checked) return [];
  const wide = new Map(Object.entries(tile.mobModels).map(([type, parts]) => {       // how much floor each takes
    let most = 0.01;
    for (const axis of [0, 2]) {
      let low = Infinity, high = -Infinity;
      for (const { positions } of parts) {
        for (let i = axis; i < positions.length; i += 3) { low = Math.min(low, positions[i]); high = Math.max(high, positions[i]); }
      }
      most = Math.max(most, high - low);
    }
    return [type, most];
  }));
  const places = new Map();                    // type -> where one of it stands, and at what size
  for (const { region, types } of tile.mobSpots) {
    const { pos, size } = tile.regions[region] || {};
    if (!pos) continue;
    const shown = types.filter(type => tile.mobModels[type]);
    if (!shown.length) continue;
    const across = Math.min(shown.length, Math.max(1, Math.round(Math.sqrt(shown.length * size[0] / size[2]))));
    const deep = Math.ceil(shown.length / across);
    const cell = [size[0] / across, size[2] / deep];
    shown.forEach((type, i) => {
      if (!places.has(type)) places.set(type, []);
      places.get(type).push({ at: [pos[0] + (i % across + 0.5) * cell[0], pos[1], pos[2] + (Math.floor(i / across) + 0.5) * cell[1]],
                              scale: Math.min(1, Math.min(...cell) * 0.9 / wide.get(type)) });
    });
  }
  const out = [];
  for (const [type, spots] of places) {
    for (const part of tile.mobModels[type]) {
      const count = part.positions.length / 3;
      const positions = new Float32Array(count * 3 * spots.length), uvs = new Float32Array(count * 2 * spots.length);
      const indices = new Uint32Array(part.indices.length * spots.length);
      spots.forEach(({ at, scale }, n) => {
        part.positions.forEach((v, i) => { positions[n * count * 3 + i] = v * scale + at[i % 3]; });
        uvs.set(part.uvs, n * count * 2);
        part.indices.forEach((v, i) => { indices[n * part.indices.length + i] = v + n * count; });
      });
      out.push({ model: { ...part, positions, uvs, indices }, move: p => p });
    }
  }
  return out;
}

async function buildModels() {
  const groups = new Map();                 // texture, glow and frame count -> {vertices, indices}
  const movers = [];                        // models that animate get a buffer of their own
  const placed = [...placedModels(), ...mobParts()];
  const effects = new Map();                // kind -> {vertices, indices}
  const sources = [];                       // particle emitters and where they sit
  const lights = [];
  for (const { model, move } of placed) {
    if (model.effect === 'light') {
      const { position, cone } = model.light, at = move(position);
      const forward = cone && sub(move(position.map((v, i) => v + cone.forward[i])), at);
      lights.push({ ...model.light, position: at, forward });
      continue;
    }
    if (model.effect === 'particles') {
      for (const emitter of tile.particles[model.system] || []) {
        const texture = emitter.texture && await loadModelTexture(emitter.texture);
        sources.push({ emitter, place: model.place, move, texture: texture && modelTextures.get(texture),
                       seed: sources.length * 7919 + 13 });
      }
      continue;
    }
    if (model.effect) {
      if (!effects.has(model.effect)) effects.set(model.effect, { vertices: [], indices: [] });
      const group = effects.get(model.effect), base = group.vertices.length / 5;
      for (let v = 0; v < model.positions.length / 3; v++) {
        const at = move(model.positions.subarray(v * 3, v * 3 + 3));
        // a shadow lies exactly on the floor in the game; lift it a hair so the floor doesn't swallow it
        group.vertices.push(at[0], at[1] + (model.effect === 'shadow' ? 0.02 : 0), at[2], model.uvs[v * 2], model.uvs[v * 2 + 1]);
      }
      for (const i of model.indices) group.indices.push(base + i);
      continue;
    }
    await addModel(groups, movers, model, move);
  }
  for (const m of modelMeshes) { gl.deleteVertexArray(m.vao); m.buffers.forEach(b => gl.deleteBuffer(b)); }
  modelMeshes = uploadModels(groups, movers);
  for (const m of effectMeshes) { gl.deleteVertexArray(m.vao); m.buffers.forEach(b => gl.deleteBuffer(b)); }
  effectMeshes = [...effects].map(([kind, group]) => {
    const vao = gl.createVertexArray(); gl.bindVertexArray(vao);
    const vertices = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, vertices);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(group.vertices), gl.STATIC_DRAW);
    gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 20, 0);
    gl.enableVertexAttribArray(1); gl.vertexAttribPointer(1, 2, gl.FLOAT, false, 20, 12);
    const indices = gl.createBuffer(); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, indices);
    gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, new Uint32Array(group.indices), gl.STATIC_DRAW);
    gl.bindVertexArray(null);
    return { vao, count: group.indices.length, kind: EFFECT_KINDS.indexOf(kind), buffers: [vertices, indices] };
  });
  particleSources = sources;
  lampList = lights;
  lampsStale = shadow.stale = true;
  dirty = true;
  return placed.length;
}

// Drawn after everything solid: they only darken or brighten what is behind them.
function drawEffects(m, cut) {
  if (!$('showEffects').checked || !effectMeshes.length) return;
  gl.useProgram(effectShader);
  gl.uniformMatrix4fv(gl.getUniformLocation(effectShader, 'matrix'), false, m);
  gl.uniform1f(gl.getUniformLocation(effectShader, 'cut'), cut);
  gl.uniform1f(gl.getUniformLocation(effectShader, 'time'), clock);
  gl.uniform1i(gl.getUniformLocation(effectShader, 'lit'), $('lit').checked ? 1 : 0);
  gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA); gl.depthMask(false);   // alpha 0 = adds light
  for (const mesh of effectMeshes) {
    gl.uniform1i(gl.getUniformLocation(effectShader, 'kind'), mesh.kind);
    gl.bindVertexArray(mesh.vao);
    gl.drawElements(gl.TRIANGLES, mesh.count, gl.UNSIGNED_INT, 0);
  }
  gl.disable(gl.BLEND); gl.depthMask(true);
}

// ---- particles: a plain imitation of the game's particle systems ---------
const particleShader = program(
  `layout(location=0) in vec3 pos; layout(location=1) in vec2 uv; layout(location=2) in vec4 tint;
   uniform mat4 matrix; out vec2 vUv; out vec4 vTint; out float vHeight;
   void main() { vUv = uv; vTint = tint; vHeight = pos.y; gl_Position = matrix * vec4(pos, 1); }`,
  `in vec2 vUv; in vec4 vTint; in float vHeight; uniform int shape; uniform int adds; uniform float cut;
   uniform int glows; uniform sampler2D sheet; uniform bool lit; out vec4 color;
   void main() { if (vHeight > cut + 0.001) discard;
     vec4 c = vTint;
     if (shape == 1) c.a *= 1.0 - smoothstep(0.0, 1.0, length(vUv * 2.0 - 1.0));          // soft glow
     else if (shape == 2) { vec4 t = texture(sheet, vUv); if (t.a < 0.4) discard;          // flame: red marks the core
       c.rgb = mix(c.rgb, min(c.rgb * 1.6 + vec3(0.35, 0.3, 0.05), 1.0), t.r); }
     else if (shape == 3) c.a *= texture(sheet, vUv).a;                                    // smoke
     else if (shape == 4) c.a *= texture(sheet, vUv).a;                                    // a picture
     else if (shape == 5) c.a *= (1.0 - abs(vUv.x * 2.0 - 1.0)) * smoothstep(0.0, 0.35, vUv.y) * (1.0 - vUv.y * 0.3);
     if (c.a <= 0.003) discard;
     if (lit) c.rgb = pow(c.rgb, vec3(2.2)) * (glows == 1 && shape == 0 ? 6.0 : shape == 2 ? 3.0 : adds == 1 ? 1.6 : 0.7); // smoke doesn't glow
     color = vec4(c.rgb * c.a, adds == 1 ? 0.0 : c.a); }`);
const SHAPES = { square: 0, soft: 1, flame: 2, smoke: 3, skull: 4, beam: 5 };
let particleSources = [];
const particleBuffer = (() => {
  const vao = gl.createVertexArray(); gl.bindVertexArray(vao);
  const vertices = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, vertices);
  gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 36, 0);
  gl.enableVertexAttribArray(1); gl.vertexAttribPointer(1, 2, gl.FLOAT, false, 36, 12);
  gl.enableVertexAttribArray(2); gl.vertexAttribPointer(2, 4, gl.FLOAT, false, 36, 20);
  gl.bindVertexArray(null);
  return { vao, vertices };
})();

// the same particle number always gets the same "random" numbers, so nothing has to be remembered
function chance(seed, n, k) {
  let h = Math.imul(seed ^ Math.imul(n + 1, 374761393) ^ Math.imul(k + 1, 668265263), 1274126177);
  h = Math.imul(h ^ (h >>> 15), 2246822519);
  return ((h ^ (h >>> 13)) >>> 0) / 4294967296;
}

function along(samples, t) {
  const at = Math.min(0.9999, Math.max(0, t)) * (samples.length - 1), i = at | 0, f = at - i;
  const a = samples[i], b = samples[i + 1] ?? a;
  return Array.isArray(a) ? a.map((v, k) => v + (b[k] - v) * f) : a + (b - a) * f;
}

// Turn a vector about the three axes in order; angles are in whole turns.
function turned([x, y, z], [rx, ry, rz]) {
  let c = Math.cos(rx * 6.2832), s = Math.sin(rx * 6.2832);
  [y, z] = [y * c - z * s, y * s + z * c];
  c = Math.cos(ry * 6.2832); s = Math.sin(ry * 6.2832);
  [z, x] = [z * c - x * s, z * s + x * c];
  c = Math.cos(rz * 6.2832); s = Math.sin(rz * 6.2832);
  return [x * c - y * s, x * s + y * c, z];
}

// Where particle n of an emitter is at a given age, in the system's own Unreal units.
function particleAt(e, seed, n, age, life) {
  let k = 0;
  const roll = () => chance(seed, n, k++);
  const pick = ([low, high]) => low.map((v, i) => v + (high[i] - v) * roll());
  let p;
  if (e.cylinder) {
    const [radius, height] = e.cylinder, angle = roll() * 6.2832, out = radius * Math.sqrt(roll());
    p = pick(e.box);
    p = [p[0] + Math.cos(angle) * out, p[1] + Math.sin(angle) * out, p[2] + (roll() - 0.5) * height];
  } else p = pick(e.box);
  let v = pick(e.velocity);
  if (e.cone) {
    const spread = (e.cone.angle[0] + (e.cone.angle[1] - e.cone.angle[0]) * roll()) * Math.PI / 180;
    const speed = e.cone.speed[0] + (e.cone.speed[1] - e.cone.speed[0]) * roll();
    const toward = unit(e.cone.toward), side = unit(cross(toward, Math.abs(toward[2]) < 0.9 ? [0, 0, 1] : [1, 0, 0]));
    const other = cross(toward, side), turn = roll() * 6.2832, tilt = spread * Math.sqrt(roll());
    v = v.map((old, i) => old + speed * (toward[i] * Math.cos(tilt) +
                                         (side[i] * Math.cos(turn) + other[i] * Math.sin(turn)) * Math.sin(tilt)));
  }
  const accel = pick(e.accel), moved = e.drag > 0.01 ? (1 - Math.exp(-e.drag * age)) / e.drag : age;
  p = p.map((value, i) => value + v[i] * moved + accel[i] * age * age / 2);
  if (e.pull) p = p.map(value => value * (1 - (age / life) ** 2));                        // drawn into the middle
  if (e.orbit) {
    const offset = pick(e.orbit.offset), turn = pick(e.orbit.turn), spin = pick(e.orbit.spin);
    const circle = turned(offset, turn.map((a, i) => a + spin[i] * age));
    p = p.map((value, i) => value + circle[i]);
  }
  return p;
}

const HALO = 7;                             // how far a glowing particle's light reaches, in particle widths
function drawParticles(m, cut) {
  if (!$('showEffects').checked || !particleSources.length) return;
  const { eye, right, up } = basis();
  gl.useProgram(particleShader);
  gl.uniformMatrix4fv(gl.getUniformLocation(particleShader, 'matrix'), false, m);
  gl.uniform1f(gl.getUniformLocation(particleShader, 'cut'), cut);
  gl.uniform1i(gl.getUniformLocation(particleShader, 'sheet'), 0);
  gl.uniform1i(gl.getUniformLocation(particleShader, 'lit'), $('lit').checked ? 1 : 0);
  gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA); gl.depthMask(false);
  gl.bindVertexArray(particleBuffer.vao);
  gl.bindBuffer(gl.ARRAY_BUFFER, particleBuffer.vertices);
  const batches = new Map();                // shape, blend and texture -> vertex numbers
  for (const { emitter: e, place: P, move, texture, seed } of particleSources) {
    const batch = (key, emitter) => {
      if (!batches.has(key)) batches.set(key, { emitter, texture, data: [] });
      return batches.get(key).data;
    };
    const data = batch(`${e.shape} ${e.adds} ${e.texture} ${e.glows}`, e);
    // what gives off light has a soft ring of it round each particle
    const halo = e.glows && batch('halo', { shape: 'soft', adds: true });
    // to block space: the component's place in its map, then the piece's place in the tile
    const world = p => move([0, 4, 8].map(r => P[r] * p[0] + P[r + 1] * p[1] + P[r + 2] * p[2] + P[r + 3]));
    if (dot(sub(world([0, 0, 0]), eye), sub(world([0, 0, 0]), eye)) > 140 * 140) continue;     // too far to make out
    const size = Math.hypot(P[0], P[4], P[8]);                                              // blocks per unit
    const longest = Math.max(...e.life, 0.05);
    const born = [];                        // [particle number, age]
    if (e.rate > 0) {
      for (let n = Math.ceil((clock - longest) * e.rate); n <= clock * e.rate && born.length < 160; n++)
        born.push([n, clock - n / e.rate]);
    }
    const endless = e.life[1] <= 0;         // the game's "never dies": one still particle per burst
    if (endless) for (let i = 0; i < e.burst; i++) born.push([i, 0]);
    else if (e.burst) {
      for (let c = Math.ceil((clock - longest) / e.period); c <= clock / e.period; c++)
        for (let i = 0; i < Math.min(e.burst, 40); i++) born.push([c * 41 + i, clock - c * e.period]);
    }
    for (const [n, age] of born) {
      const life = endless ? 1 : e.life[0] + (e.life[1] - e.life[0]) * chance(seed, n, 90);
      if (age < 0 || age >= life) continue;
      const t = age / life, alpha = along(e.alpha, t) * e.opacity;
      if (alpha <= 0.003) continue;
      const grow = along(e.grow, t), roll = chance(seed, n, 91);
      const wide = (e.size[0][0] + (e.size[1][0] - e.size[0][0]) * roll) * grow * size / 2;
      const tall = (e.size[0][1] + (e.size[1][1] - e.size[0][1]) * roll) * grow * size / 2;
      const at = world(particleAt(e, seed, n, age, life));
      let colour = along(e.color, t);
      const bright = Math.max(1, ...colour);                         // the game's colours go past white
      colour = colour.map(v => Math.max(0, v) / bright);
      let across = right.map(v => v * wide), rise = up.map(v => v * tall);
      if (e.align === 'velocity') {                                  // stretched along the way it is going
        const next = world(particleAt(e, seed, n, age + 0.05, life)), way = unit(sub(next, at));
        const side = unit(cross(way, sub(eye, at)));
        across = side.map(v => v * wide); rise = way.map(v => v * tall);
      } else if (e.align === 'upright') {
        const side = unit(cross([0, 1, 0], sub(eye, at)));
        across = side.map(v => v * wide); rise = [0, tall, 0];
      }
      const [columns, rows] = e.sheet, shot = Math.min(columns * rows - 1, t * columns * rows | 0);
      const u = (shot % columns) / columns, v = (shot / columns | 0) / rows;
      for (const [sx, sy] of [[-1, -1], [1, -1], [1, 1], [-1, -1], [1, 1], [-1, 1]]) {
        if (halo) halo.push(at[0] + (across[0] * sx + rise[0] * sy) * HALO, at[1] + (across[1] * sx + rise[1] * sy) * HALO,
                            at[2] + (across[2] * sx + rise[2] * sy) * HALO,
                            (sx + 1) / 2, (1 - sy) / 2, colour[0], colour[1], colour[2], alpha * 0.7);
        data.push(at[0] + across[0] * sx + rise[0] * sy, at[1] + across[1] * sx + rise[1] * sy,
                  at[2] + across[2] * sx + rise[2] * sy,
                  u + (sx + 1) / 2 / columns, v + (1 - sy) / 2 / rows, colour[0], colour[1], colour[2], alpha);
      }
    }
  }
  for (const { emitter: e, texture, data } of batches.values()) {
    if (!data.length) continue;
    gl.uniform1i(gl.getUniformLocation(particleShader, 'shape'), SHAPES[e.shape]);
    gl.uniform1i(gl.getUniformLocation(particleShader, 'adds'), e.adds ? 1 : 0);
    gl.uniform1i(gl.getUniformLocation(particleShader, 'glows'), e.glows ? 1 : 0);
    if (texture) gl.bindTexture(gl.TEXTURE_2D, texture);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(data), gl.STREAM_DRAW);
    gl.drawArrays(gl.TRIANGLES, 0, data.length / 9);
  }
  gl.disable(gl.BLEND); gl.depthMask(true);
}

// Bend a model's vertices to one moment of its animation.
function pose(mesh, frame) {
  const mover = mesh.mover, motion = mover.model.motion, { bones, matrices, frames } = tile.animations[motion.animation];
  const P = motion.place, carried = new Float32Array(bones * 12);
  const first = Math.floor(frame), second = Math.min(frames - 1, first + 1), share = frame - first;
  for (let b = 0; b < bones; b++) {                      // bone movement, then the model's place in the map
    const at = (first * bones + b) * 12, next = (second * bones + b) * 12;
    const blend = i => matrices[at + i] + (matrices[next + i] - matrices[at + i]) * share;
    for (let r = 0; r < 12; r += 4) for (let c = 0; c < 4; c++) {
      carried[b * 12 + r + c] = P[r] * blend(c) + P[r + 1] * blend(4 + c) +
                                P[r + 2] * blend(8 + c) + (c === 3 ? P[r + 3] : 0);
    }
  }
  const rest = motion.positions;
  for (let v = 0; v < rest.length / 3; v++) {
    const x = rest[v * 3], y = rest[v * 3 + 1], z = rest[v * 3 + 2];
    let total = 0, px = 0, py = 0, pz = 0;
    for (let k = 0; k < 4; k++) {
      const weight = motion.weights[v * 4 + k];
      if (!weight) continue;
      const at = motion.bones[v * 4 + k] * 12;
      total += weight;
      px += weight * (carried[at] * x + carried[at + 1] * y + carried[at + 2] * z + carried[at + 3]);
      py += weight * (carried[at + 4] * x + carried[at + 5] * y + carried[at + 6] * z + carried[at + 7]);
      pz += weight * (carried[at + 8] * x + carried[at + 9] * y + carried[at + 10] * z + carried[at + 11]);
    }
    if (total) mover.data.set(mover.move([px / total, py / total, pz / total]), v * 5);
  }
  gl.bindBuffer(gl.ARRAY_BUFFER, mesh.buffers[0]);
  gl.bufferSubData(gl.ARRAY_BUFFER, 0, mover.data);
}

// Idle movement loops while "Play animations" is ticked; doors and chests move only when asked.
function animateModels(seconds) {
  for (const mesh of modelMeshes) {
    if (!mesh.mover || !tile.animations[mesh.mover.model.motion.animation]) continue;    // a new tile is still loading
    const motion = mesh.mover.model.motion, { frames, length } = tile.animations[motion.animation];
    let frame = 0;
    if (motion.once) {
      const goal = doorsPlayed === tile ? 1 : 0, mover = mesh.mover;
      if (mover.progress === goal) frame = goal * (frames - 1);
      else {
        mover.progress = Math.max(0, Math.min(1, mover.progress + (goal ? 1 : -1) * seconds / length));
        frame = mover.progress * (frames - 1);
        dirty = true;
      }
    } else if ($('animate').checked) {
      frame = (clock % length) / length * (frames - 1);
    }
    if (frame !== mesh.mover.shown) {
      pose(mesh, frame); mesh.mover.shown = frame; dirty = true;
      if (motion.once) shadow.stale = true;          // idle sway is too small to redraw shadows for
    }
  }
}

function drawModels(m, cut, sheer = false, list = modelMeshes, slide = [0, 0, 0]) {    // sheer: see-through, falling water
  if (!$('showModels').checked) return;
  gl.useProgram(modelShader);
  gl.uniformMatrix4fv(gl.getUniformLocation(modelShader, 'matrix'), false, m);
  gl.uniform1f(gl.getUniformLocation(modelShader, 'cut'), cut);
  gl.uniform1i(gl.getUniformLocation(modelShader, 'glow'), 1);
  gl.uniform1i(gl.getUniformLocation(modelShader, 'shineMask'), 8);
  gl.uniform1f(gl.getUniformLocation(modelShader, 'shineSize'), canvas.height / 2);
  gl.uniform3fv(gl.getUniformLocation(modelShader, 'slide'), slide);
  for (const mesh of list) {
    if (!mesh.flow !== !sheer) continue;
    const shine = $('animate').checked && mesh.shine;
    // a slime's shell (flow too small to move) is clearer than falling water, so the face inside shows
    gl.uniform1f(gl.getUniformLocation(modelShader, 'opacity'), !sheer ? 1 : mesh.flow < 1e-6 ? 0.4 : 0.78);
    gl.uniform3fv(gl.getUniformLocation(modelShader, 'shineColor'), shine ? shine.colour : [0, 0, 0]);
    if (shine) {
      gl.uniform1f(gl.getUniformLocation(modelShader, 'shineShift'), (clock * shine.speed) % 1);
      gl.activeTexture(gl.TEXTURE8); gl.bindTexture(gl.TEXTURE_2D, shine.mask);
    }
    gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, mesh.glow); gl.activeTexture(gl.TEXTURE0);
    gl.uniform1f(gl.getUniformLocation(modelShader, 'shift'),      // frame strips step, falling water slides
                 mesh.flow ? -(clock * mesh.flow % 1) : frameAt(mesh.frames) / mesh.frames);
    gl.bindTexture(gl.TEXTURE_2D, mesh.texture);
    gl.bindVertexArray(mesh.vao);
    gl.drawElements(gl.TRIANGLES, mesh.count, gl.UNSIGNED_INT, 0);
  }
  gl.activeTexture(gl.TEXTURE0);
}

// ---- region and door outlines -------------------------------------------
function outline(pos, size, tint, kind, label) {
  const [x0, y0, z0] = pos, [x1, y1, z1] = pos.map((v, i) => v + size[i]);
  const c = [[x0,y0,z0],[x1,y0,z0],[x1,y0,z1],[x0,y0,z1],[x0,y1,z0],[x1,y1,z0],[x1,y1,z1],[x0,y1,z1]];
  const edges = [0,1,1,2,2,3,3,0,4,5,5,6,6,7,7,4,0,4,1,5,2,6,3,7];
  const vao = gl.createVertexArray(); gl.bindVertexArray(vao);
  const buffer = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(edges.flatMap(i => c[i])), gl.STATIC_DRAW);
  gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 0, 0);
  gl.bindVertexArray(null);
  return { vao, buffer, count: edges.length, tint, kind, label, anchor: [(x0 + x1) / 2, y1, (z0 + z1) / 2] };
}
function buildOutlines() {
  for (const b of boxes) { gl.deleteVertexArray(b.vao); gl.deleteBuffer(b.buffer); }
  $('labels').textContent = '';
  const colour = r => ({ trigger: [1, 0.6, 0.15], spawn: [1, 0.25, 0.25], loot: [1, 0.9, 0.2] })[r.type] || [1, 0.2, 0.8];
  boxes = [
    ...tile.regions.map(r => outline(r.pos, r.size, colour(r), 'region', r.name || r.tags || (r.type === 'loot' ? 'chest spot (chance)' : r.type === 'spawn' ? 'mob spawn' : ''))),
    ...tile.doors.map(d => outline(d.pos, d.size, [0, 0.9, 1], 'door', d.name)),
    ...(around?.outlines() || []),                              // the rest of the mission, round this tile
    ...(typeof madeOutlines === 'function' ? madeOutlines() : []),       // regions.js, loaded after this
    ...(typeof foundOutlines === 'function' ? foundOutlines() : []),     // finders.js, too
    ...(typeof markOutlines === 'function' ? markOutlines() : []),       // marks.js, too
    ...(tile.chests || []).flatMap(c => {                        // a chest of the map's own moves with its label
      const key = `object:${c.actor}`, now = c.actor !== 'placed' && tile.moved[key];
      if (now && !now.length) return [];
      const low = now ? c.low.map((v, i) => v + now[i] - tile.movable[key].pos[i]) : c.low;
      return [outline(low, c.size, [1, 0.9, 0.2], 'region', c.name)];
    }),
  ];
  $('travel').style.display = 'none';
  for (const b of boxes) if (b.label) {
    b.span = document.createElement('span');
    b.span.textContent = b.label;
    // a door the game teleports you through; another tile's, in a whole map, brings its own
    const to = b.other ? b.travel : tile.travels?.[b.label];
    if (to) {
      b.span.textContent = `${b.label} ▸ teleport`;
      b.open = event => offerTravel(to, event);
    }
    if (b.open) { b.span.onclick = b.open; b.span.className = 'section'; }
    b.span.style.color = `rgb(${b.tint.map(v => v * 255).join(',')})`;
    $('labels').append(b.span);
  }
}

// Names that would land on one another are stacked upwards, the lowest on screen keeping its place.
function stackLabels(named) {
  const taken = [];
  for (const n of named) n.span.wide ||= n.span.offsetWidth, n.span.tall ||= n.span.offsetHeight;
  for (const n of named.sort((a, b) => b.y - a.y)) {
    const { wide, tall } = n.span;                   // the span hangs above its point, centred on it
    let y = n.y, hit;
    while ((hit = taken.find(t => Math.abs(t.x - n.x) * 2 < t.wide + wide && y > t.y - t.tall && y - tall < t.y))) y = hit.y - hit.tall - 1;
    taken.push({ x: n.x, y, wide, tall });
    n.span.style.left = `${n.x}px`;
    n.span.style.top = `${y}px`;
  }
}

// "Teleport to ...?" under a clicked travel door's name, one button for each place it may lead.
function offerTravel(places, event) {
  const box = $('travel');
  if (!places.length) {
    box.replaceChildren(Object.assign(document.createElement('span'), { textContent: 'The level files don’t say where this one leads.' }));
  } else box.replaceChildren(...places.flatMap(place => {
    const button = (textContent, onclick) => Object.assign(document.createElement('button'), { textContent, onclick });
    const one = button(`Teleport to ${place.where === 'back' ? 'where you came from' : place.where}: ${place.tile}?`, () => travelTo(place));
    // a side area of several tiles can be seen joined up, as a map of its own
    const all = place.map && button(`Show all of ${place.where} as one map`, () => { box.style.display = 'none'; openWholeMap(place.map); });
    return all ? [one, all] : [one];
  }));
  box.style.display = 'flex';
  box.style.left = `${Math.min(event.clientX, innerWidth - 320)}px`;
  box.style.top = `${event.clientY + 8}px`;
}
async function travelTo(place) {
  $('travel').style.display = 'none';
  await openAlone(place.group, place.tile);
  if (tile?.id !== place.tile) return;
  const there = [...tile.doors, ...tile.regions].find(t => (t.name || '').toLowerCase() === place.at);
  if (there) {
    camera.target = there.pos.map((v, i) => v + there.size[i] / 2);
    camera.distance = 45;
  }
  dirty = true;
}
addEventListener('pointerdown', event => { if (!$('travel').contains(event.target)) $('travel').style.display = 'none'; });
addEventListener('keydown', event => { if (event.key === 'Escape') $('travel').style.display = 'none'; });

// ---- camera -------------------------------------------------------------
const sub = (a, b) => [a[0]-b[0], a[1]-b[1], a[2]-b[2]];
const dot = (a, b) => a[0]*b[0] + a[1]*b[1] + a[2]*b[2];
const cross = (a, b) => [a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]];
const unit = a => { const l = Math.hypot(...a) || 1; return a.map(v => v / l); };
let FOV = 0.7, NEAR = 0.5;           // Build mode looks wider, and from much closer

function basis() {
  const { yaw, pitch, distance, target } = camera;
  const back = [Math.cos(pitch) * Math.sin(yaw), Math.sin(pitch), Math.cos(pitch) * Math.cos(yaw)];
  const right = [Math.cos(yaw), 0, -Math.sin(yaw)];
  const up = cross(back, right);
  const eye = target.map((v, i) => v + back[i] * distance);
  return { eye, back, right, up };
}
function matrix() {
  const { eye, back, right, up } = basis();
  const f = 1 / Math.tan(FOV / 2), aspect = canvas.width / canvas.height, near = NEAR, far = tile?.world ? 9000 : 3000;
  const view = [right, up, back].map(axis => [...axis, -dot(axis, eye)]);
  const rows = [
    view[0].map(v => v * f / aspect),
    view[1].map(v => v * f),
    view[2].map((v, i) => v * -(far + near) / (far - near) - (i === 3 ? 2 * far * near / (far - near) : 0)),
    view[2].map(v => -v),
  ];
  return new Float32Array([0, 1, 2, 3].flatMap(col => rows.map(row => row[col])));
}

// Whether this screen refresh gets a frame under the frame rate setting; drawing and movement share the answer.
let frameAsked = -1, frameGiven = true, frameNext = 0;
function frameDue(now) {
  if (now !== frameAsked) {
    const limit = +$('fps').value;                   // 0: every refresh
    frameAsked = now;
    frameGiven = !limit || now >= frameNext - 1;     // a millisecond early counts, refreshes are never exact
    if (limit && frameGiven) frameNext = Math.max(frameNext + 1000 / limit, now);
  }
  return frameGiven;
}

// Flat arrows from "centre" toward each of "ways", turned to face the eye. One alone is centred on the spot.
const arrowVao = gl.createVertexArray(), arrowBuffer = gl.createBuffer();
gl.bindVertexArray(arrowVao);
gl.bindBuffer(gl.ARRAY_BUFFER, arrowBuffer);
gl.enableVertexAttribArray(0);
gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 0, 0);
gl.bindVertexArray(null);
function drawArrows(centre, ways, long) {
  const eye = basis().eye, start = ways.length > 1 ? 0 : -0.45;
  const paint = (points, mode, tint) => {
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(points.flat()), gl.STREAM_DRAW);
    gl.uniform3fv(gl.getUniformLocation(lineShader, 'tint'), tint);
    gl.drawArrays(mode, 0, points.length);
  };
  gl.bindVertexArray(arrowVao);
  gl.bindBuffer(gl.ARRAY_BUFFER, arrowBuffer);
  for (const way of ways) {
    const side = unit(cross(way, sub(eye, centre)));
    const at = (along, across) => centre.map((v, i) => v + (way[i] * along + side[i] * across) * long);
    const edge = [at(start, -0.04), at(0.27, -0.04), at(0.27, -0.13), at(0.5, 0), at(0.27, 0.13), at(0.27, 0.04), at(start, 0.04)];
    paint([0, 1, 5, 0, 5, 6, 2, 3, 4].map(i => edge[i]), gl.TRIANGLES, [1, 0.85, 0.1]);
    paint(edge, gl.LINE_LOOP, [0, 0, 0]);
  }
}

// The arrow at the mouse while something is dragged (a prefab, a model or a region), pointing the way it is going.
// What counts is the last bit of the way, about 3% of the screen's height, so it turns soon after the mouse does and
// does not shake. trailDrag(null): the mouse has let go.
let dragTrail = null;
function trailDrag(point) {
  dirty = true;
  if (!point) { dragTrail = null; return; }
  const high = Math.hypot(...sub(point, basis().eye)) * Math.tan(FOV / 2) * 2, lately = high * 0.03;   // the screen's height there
  dragTrail ??= { at: point, sum: [0, 0, 0], way: null };
  const step = sub(point, dragTrail.at), keep = Math.exp(-Math.hypot(...step) / lately);
  dragTrail.sum = dragTrail.sum.map((v, k) => v * keep + step[k]);
  dragTrail.at = point;
  dragTrail.long = high * 0.16;
  if (Math.hypot(...dragTrail.sum) > lately * 0.4) dragTrail.way = unit(dragTrail.sum);
}

function draw(now = performance.now()) {
  requestAnimationFrame(draw);
  const scale = devicePixelRatio * $('resolution').value;
  const width = canvas.clientWidth * scale | 0, height = canvas.clientHeight * scale | 0;
  if (canvas.width !== width || canvas.height !== height) { canvas.width = width; canvas.height = height; dirty = true; }
  tile?.world?.keepUp();                                    // world.js: chunks round the view
  if (!dirty || !tile || !frameDue(now)) return;
  dirty = false;
  const m = matrix(), cut = +$('cut').value;
  const lit = $('lit').checked, light = setLighting(cut), sky = tile.world ? SKY : light;
  if (lit) post.begin(width, height);
  else gl.viewport(0, 0, width, height);
  gl.clearColor(...sky, 1);
  gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
  gl.enable(gl.DEPTH_TEST);
  tile.world?.drawFar(m, cut);
  gl.useProgram(blockShader);
  gl.uniformMatrix4fv(gl.getUniformLocation(blockShader, 'matrix'), false, m);
  gl.uniform1f(gl.getUniformLocation(blockShader, 'cut'), cut);
  gl.uniform4f(gl.getUniformLocation(blockShader, 'look'), 1, 1, 1, 1);     // colour multiplier, opacity
  gl.uniform1f(gl.getUniformLocation(blockShader, 'frame'), 0);
  gl.uniform1f(gl.getUniformLocation(blockShader, 'time'), clock);
  gl.uniform1i(gl.getUniformLocation(blockShader, 'water'), 0);
  gl.uniform1f(gl.getUniformLocation(blockShader, 'near'), NEAR);
  gl.bindTexture(gl.TEXTURE_2D_ARRAY, textureArray);
  const slideAt = gl.getUniformLocation(blockShader, 'slide'), carry = liftedSlide();
  const drawList = (list, blend) => {
    for (const mesh of list) if (mesh.blend === blend) {
      gl.bindVertexArray(mesh.vao);
      gl.drawElements(gl.TRIANGLES, mesh.count, gl.UNSIGNED_INT, 0);
    }
  };
  const drawBlocks = blend => {
    gl.uniform3f(slideAt, 0, 0, 0);
    drawList(meshes, blend);
    if (tile.world) {
      tile.world.draw(blend, slideAt);
      gl.uniform3f(slideAt, 0, 0, 0);
    }
    if (around) {
      gl.uniform3fv(slideAt, around.at);
      drawList(around.blocks, blend);
      gl.uniform3f(slideAt, 0, 0, 0);
    }
    if (carry) {
      gl.uniform3fv(slideAt, carry.blocks);
      drawList(lifted.blocks, blend);
    }
    if (building && typeof pasteGhost !== 'undefined' && pasteGhost?.at) {      // what would be pasted, where
      gl.uniform3fv(slideAt, pasteGhost.at);
      drawList(pasteGhost.blocks, blend);
    }
    if (typeof pools !== 'undefined') for (const pool of pools) {      // regions.js: where Freezing water will be
      gl.uniform3fv(slideAt, pool.at);
      drawList(pool.blocks, blend);
    }
    gl.uniform3f(slideAt, 0, 0, 0);
  };
  drawBlocks(false);
  // water comes last, over everything solid, models included
  drawModels(m, cut);
  if (around) drawModels(m, cut, false, around.models);
  if (typeof madeMeshes !== 'undefined') drawModels(m, cut, false, madeMeshes);      // regions.js: gates, levers and the like
  if (carry) drawModels(m, cut, false, lifted.models, carry.models);
  if (typeof drawFound === 'function') drawFound(m);
  const marks = !building || typeof selectionLine === 'undefined' ? []
    : [selected() && selectionLine, pasteGhost?.at && pasteGhost.line].filter(Boolean);
  if (building && (cursor || marks.length)) {       // before the water, so it is depth tested against the blocks and seen through water
    gl.useProgram(lineShader);
    gl.uniformMatrix4fv(gl.getUniformLocation(lineShader, 'matrix'), false, m);
    gl.uniform4f(gl.getUniformLocation(lineShader, 'pull'), ...basis().eye, 0.003);
    for (const line of [...(cursor || []), ...marks]) {
      gl.uniform3fv(gl.getUniformLocation(lineShader, 'tint'), line.tint);
      gl.bindVertexArray(line.vao);
      gl.drawArrays(gl.LINES, 0, line.count);
    }
    gl.uniform4f(gl.getUniformLocation(lineShader, 'pull'), 0, 0, 0, 0);
  }
  if (lit) post.resolve();
  gl.useProgram(blockShader);
  gl.uniform1i(gl.getUniformLocation(blockShader, 'water'), lit && $('postEffects').checked ? 1 : 0);
  gl.uniform1f(gl.getUniformLocation(blockShader, 'time'), clock);          // the ripples move with the animations
  // the game shows water see-through and tinted by its own shader and lighting, not as the texture is
  gl.uniform4fv(gl.getUniformLocation(blockShader, 'look'), WATER_LOOK[tile.pack] || WATER_LOOK.other);
  gl.uniform1f(gl.getUniformLocation(blockShader, 'frame'), frameAt(waterFrames));
  // Only the nearest surface of the water: note how far it is first, then colour what matches.
  gl.enable(gl.BLEND); gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
  gl.depthMask(true); gl.colorMask(false, false, false, false);
  drawBlocks(true);
  gl.colorMask(true, true, true, true); gl.depthMask(false); gl.depthFunc(gl.LEQUAL);
  drawBlocks(true);
  gl.depthFunc(gl.LESS);
  if (modelMeshes.some(mesh => mesh.flow)) {
    // only the nearest surface of the falling water: note how far it is first, then colour what matches
    gl.enable(gl.BLEND); gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
    gl.depthMask(true); gl.colorMask(false, false, false, false);
    drawModels(m, cut, true);
    if (around) drawModels(m, cut, true, around.models);
    gl.colorMask(true, true, true, true); gl.depthMask(false); gl.depthFunc(gl.LEQUAL);
    drawModels(m, cut, true);
    if (around) drawModels(m, cut, true, around.models);
    gl.depthFunc(gl.LESS);
  }
  gl.disable(gl.BLEND); gl.depthMask(true);
  drawEffects(m, cut);
  drawParticles(m, cut);
  if (lit) {
    const look = lightSet().post || {};
    post.finish({ on: $('postEffects').checked, grade: gradeFor(look), exposure: LOOK.exposure * 2 ** (look.exposure || 0),
                  bloom: look.bloom ?? 0.675, threshold: look.bloomThreshold ?? -1,
                  vignette: look.vignette ?? 0.4, occlusion: (look.occlusion ?? 0.5) * LOOK.occlusion },
                [Math.tan(FOV / 2) * width / height, Math.tan(FOV / 2)], NEAR);
  }
  gl.disable(gl.DEPTH_TEST);
  gl.useProgram(lineShader);
  gl.uniformMatrix4fv(gl.getUniformLocation(lineShader, 'matrix'), false, m);
  const named = [];
  if (typeof updateHandles === 'function') updateHandles();        // regions.js: the resize boxes keep their size on screen
  for (const b of building ? [] : boxes) {
    const shown = $(b.kind === 'door' ? 'showDoors' : 'showRegions').checked;
    if (shown) {
      gl.uniform3fv(gl.getUniformLocation(lineShader, 'tint'), b.tint);
      gl.bindVertexArray(b.vao);
      gl.drawArrays(b.mode ?? gl.LINES, 0, b.count);
    }
    if (!b.span) continue;
    const [x, y, z] = b.anchor;
    const at = i => m[i] * x + m[4 + i] * y + m[8 + i] * z + m[12 + i];
    const w = at(3);
    const visible = shown && $('showLabels').checked && w > 0 && (b.kind === 'section' || (around ? w < 200 : camera.distance < 320));
    b.span.style.display = visible ? '' : 'none';
    if (visible) named.push({ span: b.span, x: (at(0) / w * 0.5 + 0.5) * canvas.clientWidth,
                              y: (0.5 - at(1) / w * 0.5) * canvas.clientHeight });
  }
  stackLabels(named);
  if (building && facingArrow) drawArrows(facingArrow.at, facingArrow.ways, 0.9);
  const chosen = editing && !building && picked && thingOf(picked);
  if (chosen?.kind === 'piece') {       // over a piece: where its north side as built points now
    const { low, size } = boxOf(picked, ghost || placeOf(picked));
    drawArrows([low[0] + size[0] / 2, low[1] + size[1] + 2, low[2] + size[2] / 2],
               [[[0,0,-1], [1,0,0], [0,0,1], [-1,0,0]][(chosen.turn || 0) % 4]], Math.max(4, Math.min(size[0], size[2]) * 0.7));
  }
  if (dragTrail?.way) {                 // just ahead of the mouse
    const { at, way, long } = dragTrail;
    drawArrows(at.map((v, k) => v + way[k] * long * 0.65), [way], long);
  }
  if (editing && marker) {
    gl.uniform3fv(gl.getUniformLocation(lineShader, 'tint'), marker.tint);
    gl.bindVertexArray(marker.vao);
    gl.drawArrays(gl.LINES, 0, marker.count);
  }
  gl.bindVertexArray(null);
}

// ---- editing: pick a thing, move it, build the mod ------------------------
// Positions are kept by the server: it moves the blocks, saves the project and sends back the new tile.
let editing = false, picked = null, ghost = null, marker = null, carrying = null, nudgeTimer = 0;
let past = [], future = [];             // earlier and undone sets of changes, for this tile
let stepCount = 0;                      // regions.js keeps an undo list of its own: "when" tells which came last
const stepped = change => Object.assign(change, { when: ++stepCount });
let building = false;                   // in Build mode (blocks.js)
let saving = Promise.resolve();         // block changes on their way to the project file

const placeOf = key => tile.copies[key]?.pos || tile.moved[key] || tile.movable[key].pos;
const changes = () => ({ moved: tile.moved, copies: tile.copies, edited: tile.edited });
// what a thing is like now: one being carried may have been turned since it was picked up
const thingOf = key => (lifted?.key === key && lifted.thing) || tile.movable[key];
function boxOf(key, pos = placeOf(key)) {
  const thing = thingOf(key), shift = shiftOf(key);
  return { low: pos.map((v, i) => v + thing.offset[i] + shift[i]), size: thing.size };
}
// A prop's place is kept as it is with its shop at home; this is how far the shop has since gone.
function shiftOf(key) {
  const shop = thingOf(key).shop;
  return shop ? placeOf(shop).map((v, i) => v - tile.movable[shop].pos[i]) : [0, 0, 0];
}
// Is this prop there to be seen: its shop at a stage that has it?
function standing(thing) {
  const area = allAreas().find(area => area.key === thing.shop);
  return thing.pieces.includes(area?.variants[area.chosen]?.id);
}
// What goes where this goes: what stands on an object, or for a copy, the copies that were made with it.
function ridersOf(key) {
  if (tile.copies[key]) return Object.keys(tile.copies).filter(k => tile.copies[k].on === key);
  return (tile.movable[key]?.riders || []).filter(k => tile.moved[k]?.length !== 0);
}
// regions marking exactly the same spot move as one, such as where you spawn and its checkpoint
function together(key) {
  const thing = tile.movable[key];
  if (thing.kind !== 'region' || ownMap()) return [key];
  const same = other => other.kind === 'region' && other.size.join() === thing.size.join();
  return Object.keys(tile.movable).filter(k => same(tile.movable[k]) && placeOf(k).join() === placeOf(key).join());
}

// how far along the line of sight a box is entered, or null if it is missed
function entered({ eye, dir }, { low, size }) {
  let near = 0, far = Infinity;
  for (let i = 0; i < 3; i++) {
    const a = (low[i] - eye[i]) / dir[i], b = (low[i] + (size[i] || 1) - eye[i]) / dir[i];
    near = Math.max(near, Math.min(a, b));
    far = Math.min(far, Math.max(a, b));
  }
  return near <= far ? near : null;
}
function pickThing(x, y) {
  const line = ray(x, y);
  let best = null;
  for (const [key, thing] of Object.entries(tile.movable)) {
    if (thing.kind === 'door' && !$('showDoors').checked) continue;
    if (['object', 'prop'].includes(thing.kind) && (!$('showModels').checked || tile.moved[key]?.length === 0)) continue;
    if (thing.kind === 'prop' && !standing(thing)) continue;
    if (thing.kind === 'region' && (!$('showRegions').checked || thing.size[0] * thing.size[2] > 2000)) continue;
    const distance = entered(line, boxOf(key));
    if (distance === null) continue;
    const spread = thing.size[0] * thing.size[2];       // the smallest thing under the mouse, then the nearest
    if (!best || spread < best.spread || spread === best.spread && distance < best.distance) best = { key, spread, distance };
  }
  return best && best.key;
}

function mark() {
  if (marker) { gl.deleteVertexArray(marker.vao); gl.deleteBuffer(marker.buffer); }
  marker = null;
  if (picked) {
    const { low, size } = boxOf(picked, ghost || placeOf(picked));
    marker = outline(low, size.map(v => v || 1), [1, 1, 1], 'picked', null);
  }
  dirty = true;
}
function showPicked() {
  const thing = picked && thingOf(picked);
  $('picked').textContent = thing
    ? `${together(picked).map(k => tile.movable[k].label).join(' + ')} (${thing.kind === 'piece' ? `piece from ${thing.group}`
        : thing.kind + (thing.kind === 'shop' ? ', with its blocks' : '')}${thing.turn ? `, turned ${thing.turn * 90}°` : ''})`
    : 'Click a shop, chest, region or door to select it.';
  $('position').hidden = !thing;
  if (thing) [$('atX').value, $('atY').value, $('atZ').value] = ghost || placeOf(picked);
  const count = tile ? Object.keys(tile.moved).length : 0, copied = tile ? Object.keys(tile.copies).length : 0;
  const blocks = tile ? Object.keys(tile.edited || {}).length : 0;
  const done = [count && `${count} moved`, copied && `${copied} added`, blocks && `${blocks} blocks changed`].filter(Boolean);
  $('changes').textContent = done.length ? `Saved: ${done.join(', ')}` : 'No changes in this map yet.';
  $('copy').disabled = !(thing && ['shop', 'piece', 'object', 'prop'].includes(thing.kind));
  $('removeCopy').disabled = !(picked && (tile.copies[picked] || ['object', 'prop'].includes(thing?.kind)));
  $('turn').disabled = !(thing && thing.kind === 'piece');
  $('undo').disabled = !past.length;
  $('redo').disabled = !future.length;
  $('putBack').disabled = !(picked && tile.moved[picked]);
  mark();
  showHere();
}
function select(key) {
  if (ghost && (loading || lifted?.turning)) { setTimeout(() => select(key), 100); return; }
  if (ghost) commitGhost();
  picked = key;
  ghost = null;
  showPicked();
}

async function request(url, body = {}) {
  const reply = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Page': PAGE }, body: JSON.stringify(body) })
    .catch(() => { throw new Error(GONE); });
  const out = await reply.json();
  if (out.error) throw new Error(out.error);
  return out;
}

// Bring in what is needed to draw a piece from another map, if it isn't here yet.
async function unpackPiece(area) {
  for (const v of area.variants) {
    await unpackModels(v.models);
    await unpackModels(v.dayModels || []);
    await unpackModels(v.nightModels || []);
    v.ids = new Uint16Array((await inflate(v.ids)).buffer);
    v.data = await inflate(v.data);
  }
}
async function loadPiece(key) {
  if (tile.pieces[key]) return;
  const reply = await getJson(`/api/piece?group=${encodeURIComponent(tile.group)}&id=${encodeURIComponent(tile.id)}&piece=${encodeURIComponent(key)}`);
  if (reply.problem) throw new Error(reply.problem);
  await unpackPiece(reply.area);
  for (const [name, a] of Object.entries(reply.animations)) {
    if (tile.animations[name]) continue;
    a.matrices = new Float32Array((await inflate(a.matrices)).buffer);
    tile.animations[name] = a;
  }
  Object.assign(tile.particles, reply.particles);
  const fresh = reply.palette.filter(p => !tile.lookup.has(p.id * 16 + p.data));
  if (fresh.length) {                                  // kinds of block this map didn't have
    tile.palette.push(...fresh);
    for (const p of fresh) tile.lookup.set(p.id * 16 + p.data, p);
    await loadTextures(tile.palette);
  }
  tile.pieces[key] = reply.area;
}

// ---- carrying --------------------------------------------------------------
// While a shop or piece is being moved it is lifted out of the map and drawn on its own, built once, so it can
// follow the mouse without anything being rebuilt. Lights, effects and particles come back when it is put down.
let lifted = null;    // {key, from, to, of, thing, origin, out, blocks, models, base, clear, ready, turning, dropping}

function liftedSlide() {
  if (!lifted) return null;
  const moved = lifted.to.map((v, i) => v - lifted.from[i]);
  // a hair up, so its own ground layer doesn't flicker against the ground it passes over
  return { models: moved, blocks: [lifted.origin[0] + moved[0], lifted.origin[1] + moved[1] + 0.02, lifted.origin[2] + moved[2]] };
}

function freeMeshes(list) {
  for (const m of list) { gl.deleteVertexArray(m.vao); m.buffers.forEach(b => gl.deleteBuffer(b)); }
}
function letGo() {
  if (!lifted) return;
  freeMeshes(lifted.blocks);
  freeMeshes(lifted.models);
  lifted = null;
  dirty = true;
}

// The carried thing's blocks and objects as a model of their own, built where "area" says it is.
async function buildCarried(h, area) {
  const piece = area.variants[area.chosen], blocks = [], clear = [];
  let origin = [0, 0, 0];
  if (!piece.empty) {                          // its blocks, as a little map of their own
    const py = piece.size[1], { width, depth, at } = layoutOf(area, piece);
    const size = [width, py, depth], [sx, sy, sz] = tile.size;
    origin = [area.pos[0], area.pos[1] - piece.lift, area.pos[2]];
    const ids = new Uint16Array(width * py * depth), data = new Uint8Array((ids.length + 1) >> 1);
    for (let y = 0; y < py; y++) for (let z = 0; z < depth; z++) for (let x = 0; x < width; x++) {
      const i = (y * depth + z) * width + x, from = at(x, y, z);
      const value = (piece.data[from >> 1] >> (from & 1 ? 0 : 4)) & 15;
      ids[i] = piece.ids[from];
      data[i >> 1] |= i & 1 ? value : value << 4;
      // a shop of the tile's own is part of the tile: take out what stands above its ground
      const [tx, ty, tz] = [origin[0] + x, origin[1] + y, origin[2] + z];
      if (!tile.copies[h.key] && ids[i] && y >= piece.lift && tx >= 0 && ty >= 0 && tz >= 0 && tx < sx && ty < sy && tz < sz) {
        clear.push((ty * sz + tz) * sx + tx);
      }
    }
    const fill = filler(size, ids, data, tile.lookup);
    for (let z0 = 0; z0 < depth; z0 += CHUNK) for (let x0 = 0; x0 < width; x0 += CHUNK) {
      const solid = new Builder(), liquid = new Builder();
      fill(solid, liquid, x0, z0);
      for (const [builder, blend] of [[solid, false], [liquid, true]]) if (builder.quads) blocks.push({ ...builder.upload(), blend });
    }
  }
  const groups = new Map(), movers = [];
  for (const { model, move } of areaModels(area)) if (!model.effect) await addModel(groups, movers, model, move);
  const models = uploadModels(groups, movers);
  if (lifted !== h) { freeMeshes(blocks); freeMeshes(models); return; }      // put down again already
  freeMeshes(h.blocks);
  freeMeshes(h.models);
  Object.assign(h, { blocks, models, clear, origin, from: area.pos.slice() });
  dirty = true;
}

// Start carrying the picked thing, once it has moved ("still": even if it hasn't, to turn it where it is).
function pickUp(still = false) {
  if (lifted || loading || !ghost || (!still && ghost.join() === placeOf(picked).join())) return;
  const area = allAreas().find(area => area.key === picked);
  if (!area?.variants[area.chosen]) return;    // regions and doors have nothing to carry
  const h = lifted = { key: picked, from: placeOf(picked).slice(), to: ghost, of: tile.copies[picked]?.of,
                       thing: tile.movable[picked], origin: [0, 0, 0], out: false, blocks: [], models: [],
                       base: null, clear: [], turning: 0, dropping: false };
  h.ready = liftOut(h, area);
}

async function liftOut(h, area) {
  try {
    await buildCarried(h, area);
    if (lifted !== h) return;
    if (tile.copies[h.key]) {                  // something added: ask what is there without it
      const copies = { ...tile.copies };
      delete copies[h.key];
      const reply = await request('/api/preview', { group: tile.group, id: tile.id, moves: tile.moved, copies, edited: tile.edited });
      if (reply.problem) return;
      const base = { ids: new Uint16Array((await inflate(reply.ids)).buffer), data: await inflate(reply.data) };
      if (lifted !== h) return;
      h.base = base;
    }
    if (lifted !== h || loading) return;
    h.out = true;
    await rebuild();
  } catch (error) {
    status(`Could not pick it up: ${error.message}`, undefined, true);
  }
}

// A quarter turn of the piece in hand. Only its own model is built again; the turn is saved when it is put down.
function turnCarried() {
  if (!ghost) aim(placeOf(picked));
  pickUp(true);
  const h = lifted;
  if (!h) return;
  clearTimeout(nudgeTimer);
  h.turning++;                                  // several presses take their turns one after another
  h.ready = h.ready.then(() => turnOnce(h))
    .catch(error => status(`Could not turn it: ${error.message}`, undefined, true))
    .finally(() => {
      h.turning--;
      if (h.turning || carrying || lifted !== h || h.dropping) return;
      clearTimeout(nudgeTimer);
      nudgeTimer = setTimeout(commitGhost, 450);       // no mouse holding it: put it down, as after a nudge
    });
}

async function turnOnce(h) {
  const [base, now = 0] = h.of.split('#');
  const quarters = (+now + 1) % 4, of = quarters ? `${base}#${quarters}` : base;
  await loadPiece(of);
  if (lifted !== h || h.dropping) return;
  const [w, py, d] = h.thing.size;
  const shift = [Math.trunc((w - d) / 2), 0, Math.trunc((d - w) / 2)];       // about its middle
  h.of = of;
  h.thing = { ...h.thing, size: [d, py, w], turn: quarters };
  if (carrying) carrying.from = carrying.from.map((v, i) => v + shift[i]);
  aim(ghost.map((v, i) => v + shift[i]));
  await buildCarried(h, { ...tile.pieces[of], chosen: 0, pos: h.to.slice(), size: [d, 1, w] });
  if (lifted === h) showPicked();
}

// Put back where it was, with nothing changed.
async function putDown() {
  if (!lifted) return;
  const out = lifted.out;
  letGo();
  if (out) await rebuild();
}

// Make these the tile's moves and additions; "add" asks for one more of something too, and "turn" for a quarter
// turn of an added piece. False if it can't be done.
async function commit({ moved, copies, edited = tile.edited }, remember = true, add = null, turn = null, face = null) {
  if (loading) return false;
  loading = true;
  const carried = lifted;
  if (carried) { carried.out = false; carried.dropping = true; }            // the new map has it in again
  let done = false;
  try {
    await saving;
    const near = [camera.target[0], camera.target[2]];           // where a new piece should turn up
    const reply = await request('/api/edit', { group: tile.group, id: tile.id, moves: moved, copies, add, near, turn, face, edited });
    if (reply.problem) { status(say(reply.problem), undefined, true); return false; }
    if (remember) { past.push(stepped(changes())); future = []; }
    tile.moved = reply.moved;
    tile.copies = reply.copies;
    tile.edited = reply.edited;
    tile.movable = reply.movable;
    if (reply.added) picked = reply.added;
    if (picked && !tile.movable[picked]) picked = null;
    tile.baseIds = new Uint16Array((await inflate(reply.ids)).buffer);
    tile.baseData = await inflate(reply.data);
    tile.regions = reply.regions;
    tile.doors = reply.doors;
    for (const area of tile.prefabs) area.pos = tile.regions[area.region].pos;
    for (const copy of Object.values(tile.copies)) if (copy.of.startsWith('piece:')) await loadPiece(copy.of);
    applyPrefabs();
    await buildMesh();
    await buildModels();
    buildOutlines();
    status('Saved.');
    done = true;
    return true;
  } catch (error) {
    status(`Could not save the change: ${error.message}`, undefined, true);
    return false;
  } finally {
    if (carried && lifted === carried) {
      if (!done) { applyPrefabs(); await buildMesh(); await buildModels(); }      // it goes back where it was
      letGo();
    }
    ghost = null;
    loading = false;
    showPicked();
  }
}
function commitGhost() {
  clearTimeout(nudgeTimer);
  if (!ghost || !picked) return;
  if (loading || lifted?.turning) { nudgeTimer = setTimeout(commitGhost, 100); return; }   // after the drawing or turning
  const to = ghost, moved = { ...tile.moved }, copies = { ...tile.copies };
  const turned = lifted?.key === picked && lifted.of !== tile.copies[picked]?.of;
  if (!turned && to.join() === placeOf(picked).join()) { ghost = null; putDown(); showPicked(); return; }
  const step = to.map((v, i) => v - placeOf(picked)[i]), along = pos => pos.map((v, i) => v + step[i]);
  for (const rider of ridersOf(picked)) {                      // what stands on it goes too
    if (copies[rider]) copies[rider] = { ...copies[rider], pos: along(copies[rider].pos) };
    else moved[rider] = along(placeOf(rider));
  }
  for (const key of together(picked)) {
    if (copies[key]) copies[key] = { ...copies[key], pos: to };
    else moved[key] = to;
  }
  if (turned) copies[picked] = { of: lifted.of, pos: to };
  return commit({ moved, copies }, true, null, null, turned ? picked : null);
}
// The window is about to close (app.py): save what was just typed or nudged, and wait for what is on its way.
async function leaving() {
  document.activeElement?.blur?.();
  while (ghost && !carrying && (loading || lifted?.turning)) await new Promise(done => setTimeout(done, 50));
  if (ghost && !carrying) await commitGhost();
  await saving;
  await regionSaves;
}
// show the thing where it is going, kept inside the map
function aim(to) {
  const thing = thingOf(picked);
  // positions are whole blocks; an object's box need not be
  const shift = shiftOf(picked);
  ghost = to.map((v, i) => Math.min(Math.floor(tile.size[i] - thing.size[i] - thing.offset[i] - shift[i]),
                                    Math.max(Math.ceil(-thing.offset[i] - shift[i]), v)));
  [$('atX').value, $('atY').value, $('atZ').value] = ghost;
  if (lifted?.key === picked) lifted.to = ghost;
  mark();
}

// The chosen mobs and chests of the open map, exactly as given: "Reset this location" and its undo.
async function putChosen({ spots = {}, kinds = {} }) {
  const ask = { group: tile.group, id: tile.id };
  for (const n of new Set([...Object.keys(tile.spots || {}), ...Object.keys(spots)])) {
    const spot = spots[n];
    const here = await request('/api/here', { ...ask, region: +n, key: `spot:${n}`, choice: spot ? { mob: spot.mob, count: spot.count || 1 } : null });
    if (tile.regions[n]) tile.regions[n].name = spot ? spot.mob : here.spot?.game || '';
  }
  for (const key of new Set([...Object.keys(tile.chestKinds || {}), ...Object.keys(kinds)])) {
    await request('/api/chest', { ...ask, key, kind: kinds[key]?.kind || null });
  }
  tile.spots = { ...spots };
  tile.chestKinds = { ...kinds };
  buildOutlines();
}
const chosenNow = () => ({ spots: tile.spots || {}, kinds: tile.chestKinds || {} });

async function undo() {
  if (!past.length || loading) return;
  if (past.at(-1).cells) { const change = past.pop(); future.push(stepped(change)); return applyCells(change, true); }
  const step = past[past.length - 1], now = { ...changes(), ...(step.chosen && { chosen: chosenNow() }) };
  if (step.chosen) await putChosen(step.chosen);
  if (await commit(step, false)) { past.pop(); future.push(stepped(now)); if (step.chosen) await redrawModels(); showPicked(); }
}
async function redo() {
  if (!future.length || loading) return;
  if (future.at(-1).cells) { const change = future.pop(); past.push(stepped(change)); return applyCells(change, false); }
  const step = future[future.length - 1], now = { ...changes(), ...(step.chosen && { chosen: chosenNow() }) };
  if (step.chosen) await putChosen(step.chosen);
  if (await commit(step, false)) { future.pop(); past.push(stepped(now)); if (step.chosen) await redrawModels(); showPicked(); }
}

// The objects of the open tile read again, without moving the camera or losing undo.
async function redrawModels() {
  const at = tile;
  const reply = await getJson(`/api/tile?group=${encodeURIComponent(at.group)}&id=${encodeURIComponent(at.id)}`);
  for (const list of [reply.models, reply.dayModels || [], reply.nightModels || [], ...Object.values(reply.mobModels)]) await unpackModels(list);
  for (const [key, a] of Object.entries(reply.animations)) {
    if (!at.animations[key]) at.animations[key] = { ...a, matrices: new Float32Array((await inflate(a.matrices)).buffer) };
  }
  if (tile !== at) return;                     // another map was opened meanwhile
  Object.assign(at.particles, reply.particles);
  for (const name of ['models', 'dayModels', 'nightModels', 'chests', 'mobSpots', 'mobModels']) at[name] = reply[name];
  await buildModels();
  buildOutlines();
  dirty = true;
}

// Everything changed in the tile that is open goes back to how the game has it. Undo brings it back.
$('resetPlace').onclick = async () => {
  $('resetPlace').blur();
  if (!tile || loading) return;
  const count = [tile.moved, tile.copies, tile.edited, tile.spots, tile.chestKinds].reduce((n, set) => n + Object.keys(set || {}).length, 0);
  if (!count) return status(`${tile.id} has no changes to reset`);
  if (!confirm(`Are you sure?\n\nThis puts ${tile.id} back to its unmodified state: every block placed or broken, `
             + `and everything moved, copied or removed there.`)) return;
  try {
    await saving;
    const { backup } = await request('/api/backup');          // first, so it can't be lost with the page
    ghost = null;
    picked = null;
    const chosen = chosenNow();
    await putChosen({});
    if (await commit({ moved: {}, copies: {}, edited: {} })) {
      past.at(-1).chosen = chosen;
      await redrawModels();
      showPicked();
      status(`${tile.id} is back to default · Ctrl+Z undoes it · a copy of your project is in ${backup}`);
    }
  } catch (error) {
    status(`Not reset: ${error.message}`, undefined, true);
  }
};

// carrying the picked thing with the mouse, level with where it stands
function onLevel(e, height) {
  const r = canvas.getBoundingClientRect(), { eye, dir } = ray(e.clientX - r.left, e.clientY - r.top);
  const t = (height - eye[1]) / dir[1];
  return t > 0 ? [eye[0] + dir[0] * t, eye[2] + dir[2] * t] : null;
}
canvas.addEventListener('pointerdown', e => {
  if (!editing || !picked || e.button !== 0 || e.shiftKey || looking || loading) return;
  const r = canvas.getBoundingClientRect(), line = ray(e.clientX - r.left, e.clientY - r.top);
  const from = ghost || placeOf(picked);
  if (entered(line, boxOf(picked, from)) === null) return;           // elsewhere: the camera has the mouse
  const grip = onLevel(e, from[1]);
  if (!grip) return;
  clearTimeout(nudgeTimer);
  carrying = { from, grip };
  canvas.setPointerCapture(e.pointerId);
  e.preventDefault();
});
canvas.addEventListener('pointermove', e => {
  if (!carrying) return;
  const at = onLevel(e, carrying.from[1]);
  if (!at) return;
  const [x, y, z] = carrying.from;
  trailDrag([at[0], y, at[1]]);
  aim([x + Math.round(at[0] - carrying.grip[0]), y, z + Math.round(at[1] - carrying.grip[1])]);
  pickUp();
});
canvas.addEventListener('pointerup', () => {
  if (!carrying) return;
  carrying = null;
  trailDrag(null);
  commitGhost();
});

addEventListener('keydown', e => {
  if ($('keys').open || $('settings').open || flying || !editing || !tile || e.target.matches('input, select, textarea')) return;
  const redoes = pressed(e, 'redo') || (binds.redo === 'Ctrl+KeyY' && chordOf(e) === 'Ctrl+Shift+KeyZ');
  if (redoes || pressed(e, 'undo')) {
    if (redoes) redo(); else undo();
    return e.preventDefault();
  }
  if (pressed(e, 'letGo')) return select(null);
  if (pressed(e, 'remove') || chordOf(e) === 'Backspace') { e.preventDefault(); if (!e.repeat) removePicked(); return; }
  if (pressed(e, 'turn')) { e.preventDefault(); if (!e.repeat) turnPicked(); return; }
  // nudges go the way they point on screen, along whichever map direction is closest
  const s = Math.sin(camera.yaw), c = Math.cos(camera.yaw);
  const ahead = Math.abs(s) > Math.abs(c) ? [-Math.sign(s), 0, 0] : [0, 0, -Math.sign(c)];
  const right = [-ahead[2], 0, ahead[0]];
  const way = [['nudgeUp', ahead], ['nudgeDown', ahead.map(v => -v)], ['nudgeRight', right], ['nudgeLeft', right.map(v => -v)],
               ['raise', [0, 1, 0]], ['lower', [0, -1, 0]]].find(([id]) => pressed(e, id))?.[1];
  if (!way || !picked) return;
  e.preventDefault();
  aim((ghost || placeOf(picked)).map((v, i) => v + way[i]));
  pickUp();
  clearTimeout(nudgeTimer);
  nudgeTimer = setTimeout(commitGhost, 450);                // a few presses in a row make one move
});

// Field of view: the normal view and Prefab mode each keep their own (Build mode's is in its menu).
const fovs = { view: 40, prefab: 40 };
try { Object.assign(fovs, JSON.parse(localStorage.getItem('fov')) || {}); } catch { /* keep the usual ones */ }
function applyFov() {
  const kind = editing ? 'prefab' : 'view';
  $('fov').value = fovs[kind];
  $('fovValue').textContent = `${fovs[kind]}°`;
  $('fovMode').textContent = editing ? '(Prefab mode)' : '(normal view)';
  if (!building) FOV = fovs[kind] * Math.PI / 180;
  dirty = true;
}
$('fov').oninput = () => {
  fovs[editing ? 'prefab' : 'view'] = +$('fov').value;
  localStorage.setItem('fov', JSON.stringify(fovs));
  applyFov();
};

$('editMode').onclick = () => {
  if (!editing && !tile) return;
  if (editing) select(null);
  editing = $('editMode').classList.toggle('on');
  $('editMode').setAttribute('aria-pressed', editing);
  $('editMode').blur();
  $('editPanel').hidden = !editing;
  applyFov();
  describe(null);
  showHelp();
  if (editing) showPicked();
  dirty = true;
};
for (const id of ['atX', 'atY', 'atZ']) $(id).onchange = () => {
  const to = ['atX', 'atY', 'atZ'].map(k => Math.round(+$(k).value));
  if (picked) { aim(to); commitGhost(); }
};
$('undo').onclick = undo;
$('redo').onclick = redo;
$('putBack').onclick = () => {
  const moved = { ...tile.moved };
  const step = tile.movable[picked].pos.map((v, i) => v - placeOf(picked)[i]);
  for (const rider of ridersOf(picked)) moved[rider] = placeOf(rider).map((v, i) => v + step[i]);     // what stands on it goes too
  for (const key of together(picked)) delete moved[key];
  commit({ moved, copies: tile.copies });
};
$('copy').onclick = () => {
  if (ghost) commitGhost();
  if (picked && !loading) commit(changes(), true, picked);
  $('copy').blur();
};
async function turnPicked() {
  if (picked && (carrying || (lifted && !lifted.dropping))) {        // in the hand: turn it there
    if (tile.copies[picked] && tile.movable[picked].kind === 'piece') turnCarried();
    return;
  }
  if (ghost && loading) { setTimeout(turnPicked, 100); return; }
  if (ghost) await commitGhost();                    // a move just made goes in first, then the turn
  if (!loading && picked && tile.movable[picked].kind === 'piece') commit(changes(), true, null, picked);
}
$('turn').onclick = turnPicked;
// the list of pieces from other maps: fetched once for each tile, the first time it is searched
let catalogue = null, catalogueFor = null;
async function findPieces() {
  if (!tile) return;
  const of = `${tile.group}/${tile.id}`;
  if (catalogueFor !== of) {
    catalogueFor = of;
    catalogue = null;
    $('pieceCount').textContent = 'Loading pieces…';
    try {
      const reply = await getJson(`/api/pieces?group=${encodeURIComponent(tile.group)}&id=${encodeURIComponent(tile.id)}`);
      if (catalogueFor === of) catalogue = reply.pieces;
    } catch (error) { catalogueFor = null; $('pieceCount').textContent = error.message; return; }
  }
  if (!catalogue) return;
  const words = $('pieceSearch').value.toLowerCase().split(/\s+/).filter(Boolean);
  const found = catalogue.filter(p => words.every(w => `${p.id} ${p.group}`.toLowerCase().includes(w)));
  $('pieceCount').textContent = `${found.length} of ${catalogue.length} pieces${found.length > 40 ? ', first 40 shown' : ''}`;
  $('pieceList').replaceChildren(...found.slice(0, 40).map(p => {
    const button = document.createElement('button'), size = document.createElement('small');
    size.textContent = `${p.group} · ${p.size.join('×')}${p.repainted ? ' · looks different here' : ''}`;
    button.append(p.id, size);
    button.onclick = () => { button.blur(); if (ghost) commitGhost(); if (!loading) commit(changes(), true, p.key); };
    return button;
  }));
}
$('pieceSearch').oninput = findPieces;
$('pieceSearch').onfocus = findPieces;
function removePicked() {                       // only what has been added: the map's own shops and doors stay
  if (!picked || loading) return;
  if (!tile.copies[picked] && ['object', 'prop'].includes(tile.movable[picked].kind)) {        // undo brings it back
    const moved = { ...tile.moved, [picked]: [] };
    for (const rider of ridersOf(picked)) moved[rider] = [];
    clearTimeout(nudgeTimer);
    carrying = null;
    ghost = null;
    picked = null;
    note('');
    commit({ moved, copies: tile.copies });
    return;
  }
  if (!tile.copies[picked]) return note('That belongs to the map. Only objects and pieces you added can be removed.', true);
  clearTimeout(nudgeTimer);
  carrying = null;
  const copies = { ...tile.copies };
  for (const rider of ridersOf(picked)) delete copies[rider];
  delete copies[picked];
  note('');
  commit({ moved: tile.moved, copies });
}
$('removeCopy').onclick = removePicked;
function note(text, bad) {
  $('buildNote').textContent = text;
  $('buildNote').className = bad ? 'bad' : '';
}
const HELPER = 'RewardFix (a small .dll) was added so the map can give a reward. "Uninstall mod" removes it.';
$('build').onclick = async () => {
  const own = tile?.group.startsWith('my_') ? tile.group : undefined;   // a new map goes where Creeper Woods is
  note('Building…');
  try {
    await saving;
    const reply = await request('/api/build', { own });
    if (reply.problem) note(say(reply.problem), true);
    else if (reply.installed && own) note(['Done. Your map now replaces Creeper Woods. Restart the game to play it.',
      reply.dll && HELPER, ...(reply.notes || [])].filter(Boolean).join('\n'));
    else if (reply.installed) note(['Done. Your mod is in the game. Restart the game to see it.', ...(reply.notes || [])].join('\n'));
    else note(`Built, but the game folder wasn't found. Copy this file into Paks\\~mods: ${reply.built}`);
  } catch (error) { note(error.message, true); }
};
// The guide, at one of its headings (#gates, #maps…) or from the top.
function openGuide(at = '') {
  held.clear();
  $('guidePage').src = `/guide?${Date.now()}${at && `#${at}`}`;       // loaded afresh, so the section flashes each time
  $('guideBox').showModal();
}
$('openGuide').onclick = () => openGuide();
$('guideClose').onclick = () => $('guideBox').close();
$('newMap').onclick = () => {
  held.clear();
  $('newMapName').value = $('newMapNote').textContent = '';
  $('newMapSize').value = '48,32,48';
  $('newMapCustom').hidden = true;
  $('newMapBox').showModal();
  $('newMapName').focus();
};
$('newMapCancel').onclick = () => $('newMapBox').close();
$('newMapSize').onchange = () => { $('newMapCustom').hidden = $('newMapSize').value !== 'custom'; };
$('newMapMake').onclick = async event => {
  event.preventDefault();                       // stays open until the map is made
  try {
    const size = $('newMapSize').value === 'custom' ? [$('newMapX').value, $('newMapY').value, $('newMapZ').value].map(Number)
      : $('newMapSize').value.split(',').map(Number);
    const reply = await request('/api/newmap', { name: $('newMapName').value, size });
    if (reply.problem) return $('newMapNote').textContent = say(reply.problem);
    all = (await getJson('/api/tiles')).tiles;
    $('newMapBox').close();
    $('search').value = '';
    around?.drop();
    around = null;
    $('wholeMap').value = '';
    while (loading) await new Promise(done => setTimeout(done, 200));   // another map is still coming in
    await open(reply.group, reply.id);
  } catch (error) { $('newMapNote').textContent = error.message; }
};
// ---- maps made with the older tools ----
function importNote(text, bad) {
  $('importNote').textContent = text;
  $('importNote').style.color = bad ? '#ff8f8f' : '';
}
let importing = false;
async function showImports() {
  const { imports } = await getJson('/api/imports');
  const title = document.createElement('div');
  title.textContent = imports.length ? 'Imported maps' : '';
  $('importList').replaceChildren(title, ...imports.map(one => {
    const row = document.createElement('div'), name = document.createElement('span'), out = document.createElement('button');
    const play = document.createElement('button');
    play.type = 'button';
    play.textContent = 'Put in the game';
    play.title = 'Adds it to Custom Realms, with your changes.';
    play.onclick = () => playImport(one);
    row.style.cssText = 'display:flex;gap:8px;align-items:center;margin-top:4px';
    name.style.cssText = 'flex:1;overflow-wrap:anywhere';
    name.textContent = `${one.levels.join(', ') || one.label} (from ${one.from})`;
    out.type = 'button';
    out.textContent = 'Remove';
    out.title = 'Removes it from the Designer. Your download is kept.';
    out.onclick = () => dropImport(one);
    row.append(name, play, out);
    return row;
  }));
  $('importOther').hidden = !imports.length;
}
// The lists again, after a map came in or went.
async function mapsChanged() {
  all = (await getJson('/api/tiles')).tiles;
  await listMissions();
  await showImports();
  showList();
}
async function whileImporting(work) {
  if (importing) return;
  importing = $('importGo').disabled = true;
  try {
    await saving;
    while (loading) await new Promise(done => setTimeout(done, 200));       // another map is still coming in
    await work();
  } catch (error) { importNote(error.message, true); }
  importing = $('importGo').disabled = false;
}
// What to tell about an imported map that is in the game now.
function inTheGame(reply) {
  const names = reply.maps.map(one => one.name).join(', ');
  return [`Done. In the game: ${names}.`,
    'Start the game with the Dungeons Mod Manager, then choose Custom Realms on the mission map.',
    reply.keptId ? 'If a map sends you back to camp, turn on Compatibility mode under Import a map and put it in again.' : '',
    reply.dll ? HELPER : '',
    ...(reply.notes || [])].filter(Boolean).join('\n');
}
const playImport = one => whileImporting(async () => {
  importNote('Building…');
  const reply = await request('/api/playimport', { label: one.label, keepId: !$('importNoId').checked });
  if (reply.problem) return importNote(say(reply.problem), true);
  importNote(inTheGame(reply));
});
const dropImport = one => whileImporting(async () => {
  importNote('Removing…');
  const reply = await request('/api/unimport', { label: one.label });
  if (reply.problem) return importNote(say(reply.problem), true);
  await mapsChanged();
  importNote(`Removed ${one.levels.join(', ') || one.label}. Your changes are kept in case you import it again.`);
  if (!tile) return;
  const still = all.find(t => t.group === tile.group && t.id === tile.id) || all.find(t => t.id === 'lobby001') || all[0];
  if (still) await openAlone(still.group, still.id);        // the pictures of what is open are asked for again
});
$('importMap').onclick = () => {
  held.clear();
  importNote('');
  $('importFile').value = '';
  $('importBox').showModal();
  showImports().catch(error => importNote(error.message, true));
};
$('importClose').onclick = () => $('importBox').close();
$('importGo').onclick = () => whileImporting(async () => {
  const file = $('importFile').files[0];
  if (!file) return importNote('Choose a .pak or .zip file first.', true);
  importNote(`Reading ${file.name}…`);
  const sent = await fetch(`/api/import?name=${encodeURIComponent(file.name)}`,
    { method: 'POST', headers: { 'Content-Type': 'application/octet-stream' }, body: file })
    .catch(() => { throw new Error(GONE); });
  const reply = await sent.json();
  if (reply.error || reply.problem) return importNote(say(reply.error || reply.problem), true);
  await mapsChanged();
  const levels = reply.made.flatMap(one => one.levels), labels = new Set(reply.made.map(one => one.label));
  const kept = reply.made.reduce((sum, one) => sum + one.kept, 0), mine = all.filter(t => labels.has(t.imported));
  importNote([`Done. Imported ${levels.join(', ')}. Search the list for "imported" to find it again.`,
    kept && `${kept} files were skipped because the game already has them. It may look slightly different here.`,
    ...reply.problems.map(problem => `Skipped: ${say(problem)}`)].filter(Boolean).join('\n'));
  await openWholeMap(levels[0]);
  if (!around && mine.length) await openAlone(mine[0].group, mine[0].id);     // it could not be laid out
});
// ---- maps out of Minecraft worlds and building files ----
let mcWorlds = [], mcKitPack = '';
const mcNumbers = ['mcX1', 'mcZ1', 'mcX2', 'mcZ2'];
function mcNote(text, bad) {
  $('mcNote').textContent = text;
  $('mcNote').style.color = bad ? '#ff8f8f' : '';
}
const mcChosen = () => mcWorlds[Number($('mcWorld').value)];       // none while a file is chosen
function mcOptions(select, pairs) {
  $(select).replaceChildren(...pairs.map(([value, text, off]) => {
    const option = new Option(text, value);
    option.disabled = !!off;
    return option;
  }));
}
function mcCount() {
  const [x1, z1, x2, z2] = mcNumbers.map(id => $(id).value === '' ? NaN : Number($(id).value));
  const wide = Math.abs(x2 - x1) + 1, deep = Math.abs(z2 - z1) + 1;
  $('mcCount').textContent = wide > 0 && deep > 0 ? `${wide} × ${deep} blocks${Math.max(wide, deep) > 400 ? ' (the limit is 400)' : ''}.` : '';
}
// The numbers for the chosen part of the world.
function mcFill() {
  const world = mcChosen(), spot = $('mcSpot').value;
  if (!world) return;
  $('mcSize').disabled = !['player', 'spawn'].includes(spot);
  if (spot.startsWith('area')) {
    const area = world.areas[Number(spot.slice(4))];
    [area.from[0], area.from[2], area.to[0], area.to[2]].forEach((v, i) => { $(mcNumbers[i]).value = v; });
    $('mcLow').value = area.from[1];
    $('mcHigh').value = area.to[1];
  } else if (spot !== 'own') {
    const [x, y, z] = spot === 'player' ? world.player : world.spawn, half = Number($('mcSize').value) / 2;
    [x - half, z - half, x + half - 1, z + half - 1].forEach((v, i) => { $(mcNumbers[i]).value = v; });
    const under = $('mcPlace').value === 'nether';                   // its roof would hide everything
    $('mcLow').value = '';
    $('mcHigh').value = under ? y + 12 : '';
  }
  mcCount();
}
function mcParts() {
  const world = mcChosen(), here = $('mcPlace').value;
  if (!world) return;
  mcOptions('mcSpot', [...world.areas.map((area, i) => [`area${i}`, `Mod Kit area: ${area.name}`]),
    ...(world.player && world.player[3] === here ? [['player', 'Around your player']] : []),
    ...(here === 'overworld' ? [['spawn', 'Around the spawn point']] : []), ['own', 'Custom']]);
  mcFill();
}
function mcPack() {
  if (mcKitPack) $('mcPack').value = $('mcKit').checked ? mcKitPack : $('mcPack').options[0].value;
}
function mcPick() {
  const kind = $('mcWorld').value, world = mcChosen();
  $('mcFolderRow').hidden = kind !== 'folder';
  $('mcFileRow').hidden = kind !== 'file';
  $('mcArea').hidden = !world;
  mcNote('');
  if (!world) return;
  mcOptions('mcPlace', world.places.map(place => [place, { overworld: 'Overworld', nether: 'The Nether', end: 'The End' }[place]]));
  if (world.player && world.places.includes(world.player[3])) $('mcPlace').value = world.player[3];
  $('mcPlaceRow').hidden = world.places.length < 2;
  $('mcName').value = world.name.slice(0, 40);
  $('mcKit').checked = !!world.areas.length;
  mcPack();
  mcParts();
}
// A world as the lists show it. Copies of one share its name, so those are told apart by their folders.
const mcLabel = world => {
  const folder = world.folder.split(/[\\/]/).pop(), same = mcWorlds.filter(other => other.name === world.name && other.owner === world.owner);
  return `${same.length > 1 && folder !== world.name ? `${world.name}, folder "${folder}"` : world.name} (${world.version}${world.owner === 'Minecraft' ? '' : `, ${world.owner}`})`
    + (world.problem ? `: ${world.problem}` : '');
};
let mcListed = null;                              // the worlds this window's list was made from
function mcList(chosen) {
  mcListed = mcWorlds;
  mcOptions('mcWorld', [['', 'Choose…'], ['file', 'Building file (.schem, .schematic, .litematic, .nbt)'], ['folder', 'World in another folder…'],
    ...mcWorlds.map((world, i) => [i, mcLabel(world), world.problem])]);
  $('mcWorld').value = chosen;
}
// The worlds on this PC, looked for once. world.js shows them too.
async function findWorlds() {
  if (mcWorlds.length) return;
  const found = await getJson('/api/minecraft');
  mcWorlds = found.worlds;
  mcKitPack = found.kitPack;
  mcOptions('mcPack', found.packs.map((pack, i) => [pack, pack + (i ? '' : ' (closest to Minecraft)')]));
}
// Puts the world in a folder first in the list. Gives what is wrong with it, if anything.
async function findWorld(folder) {
  const { worlds } = await getJson(`/api/minecraft?folder=${encodeURIComponent(folder)}`);
  if (!worlds.length) return 'That isn\'t a Minecraft world. Choose the folder with level.dat in it.';
  if (worlds[0].problem) return say(worlds[0].problem);
  mcWorlds = [worlds[0], ...mcWorlds.filter(world => world.folder !== worlds[0].folder)];
}
$('fromMinecraft').onclick = async () => {
  held.clear();
  $('mcBox').showModal();
  if (mcWorlds.length && mcListed === mcWorlds) return;     // what was chosen before is still there
  mcNote('Looking for worlds…');
  try {
    await findWorlds();
    mcList('');
    mcPick();
    if (!mcWorlds.length) mcNote('No worlds found. Choose a building file or another folder.');
  } catch (error) { mcNote(error.message, true); }
};
$('mcClose').onclick = () => $('mcBox').close();
$('mcWorld').onchange = mcPick;
$('mcPlace').onchange = mcParts;
$('mcSpot').onchange = $('mcSize').onchange = mcFill;
$('mcKit').onchange = mcPack;
for (const id of mcNumbers) $(id).oninput = () => { $('mcSpot').value = 'own'; $('mcSize').disabled = true; mcCount(); };
$('mcFile').onchange = () => {
  const file = $('mcFile').files[0];
  if (file) $('mcName').value = file.name.replace(/\.[^.]*$/, '').slice(0, 40);
};
$('mcFolder').onchange = async () => {
  try {
    const problem = await findWorld($('mcFolder').value);
    if (problem) return mcNote(problem, true);
    mcList('0');
    mcPick();
  } catch (error) { mcNote(error.message, true); }
};
$('mcGo').onclick = async () => {
  const world = mcChosen(), file = $('mcWorld').value === 'file' && $('mcFile').files[0];
  if (!world && !file) return mcNote('Choose a world or a file first.', true);
  const about = { name: $('mcName').value, kit: $('mcKit').checked, pack: $('mcPack').value };
  mcNote('Reading the blocks…');
  $('mcGo').disabled = true;
  try {
    let reply;
    if (world) {
      const [x1, z1, x2, z2] = mcNumbers.map(id => $(id).value);
      reply = await request('/api/minecraft', { ...about, world: world.folder, place: $('mcPlace').value, from: [x1, z1], to: [x2, z2],
        low: $('mcLow').value, high: $('mcHigh').value });
    } else {
      const sent = await fetch(`/api/minecraftfile?${new URLSearchParams({ file: file.name, name: about.name, pack: about.pack, kit: about.kit ? 1 : 0 })}`,
        { method: 'POST', headers: { 'Content-Type': 'application/octet-stream' }, body: file }).catch(() => { throw new Error(GONE); });
      reply = await sent.json();
      if (reply.error) throw new Error(reply.error);
    }
    if (reply.problem) return mcNote(say(reply.problem), true);
    mcNote('Opening it…');
    all = (await getJson('/api/tiles')).tiles;
    $('search').value = '';
    around?.drop();
    around = null;
    $('wholeMap').value = '';
    while (loading) await new Promise(done => setTimeout(done, 200));       // another map is still coming in
    await open(reply.group, reply.id);
    const part = how => reply.changed.filter(one => one.how === how);
    const words = (list, tell, most) => list.slice(0, most).map(tell).join(', ') + (list.length > most ? ` and ${list.length - most} more kinds` : '');
    mcNote([`Done. "${about.name}" is open: ${reply.size.join(' × ')} blocks.`,
      `About ${reply.reach}% of it can be reached from the start. If that is too little, move the Player start region.`,
      ...reply.notes,
      part('like').length && `Swapped for the closest match: ${words(part('like'), one => `${one.name} → ${one.to}`, 8)}.`,
      part('unknown').length && `Unknown, best guess: ${words(part('unknown'), one => `${one.name} → ${one.to}`, 6)}.`,
      part('out').length && `Left out: ${words(part('out'), one => one.name, 8)}.`,
      'Mobs, items and chest contents are not included. Press "Build as its own map" to play it.'].filter(Boolean).join('\n'));
  } catch (error) { mcNote(error.message, true); } finally { $('mcGo').disabled = false; }
};
$('buildOwn').onclick = async () => {
  if (!tile) return note('Open a map first.', true);
  note('Building…');
  try {
    await saving;
    const reply = await request('/api/buildown', { group: tile.group, id: tile.id, mission: around?.mission });
    if (reply.problem) return note(say(reply.problem), true);
    if (reply.maps) return note(inTheGame(reply));
    note(['Done. Your map is in the game. Restart the game, then choose Custom Realms on the mission map.',
      reply.shared && 'Objects you moved also move in the original map.', reply.dll && HELPER, ...(reply.notes || [])]
      .filter(Boolean).join('\n'));
  } catch (error) { note(error.message, true); }
};
$('unbuild').onclick = async () => {
  try {
    const reply = await request('/api/unbuild');
    if (reply.problem) note(say(reply.problem), true);
    else note(reply.removed ? 'Removed from the game. Your work here is kept.' : 'There is nothing of yours in the game.');
  } catch (error) { note(error.message, true); }
};

// ---- picking: what is under the mouse -----------------------------------
function ray(px, py) {                  // the line of sight through a point of the canvas
  const { eye, back, right, up } = basis();
  const h = Math.tan(FOV / 2), aspect = canvas.clientWidth / canvas.clientHeight;
  const u = (px / canvas.clientWidth * 2 - 1) * h * aspect, v = (1 - py / canvas.clientHeight * 2) * h;
  return { eye, dir: unit([0, 1, 2].map(i => -back[i] + right[i] * u + up[i] * v)) };
}
// The boxes of the block at (x, y, z) that a line of sight can catch on, inside its own space.
function aimBoxes(x, y, z) {
  const [sx, , sz] = tile.size;
  const valueAt = i => (tile.data[Math.floor(i / 2)] >> (i & 1 ? 0 : 4)) & 15;
  const infoAt = i => tile.ids[i] ? tile.lookup.get(tile.ids[i] * 16 + valueAt(i)) : null;
  const i = (y * sz + z) * sx + x, p = infoAt(i);
  if (!p || p.shape === 'none') return [];
  if (p.shape === 'cross' || p.shape === 'fire') return [[px(2), 0, px(2), px(14), px(13), px(14)]];
  const joins = ['fence', 'wall', 'pane'].includes(p.shape) ? SIDES.map(([dx, dz]) => {
    if (x + dx < 0 || z + dz < 0 || x + dx >= sx || z + dz >= sz) return false;
    const q = infoAt((y * sz + z + dz) * sx + x + dx);
    return !!q && (['cube', 'log', 'path'].includes(q.shape) || (p.shape === 'pane' ? q.shape === 'pane' : ['fence', 'wall', 'gate'].includes(q.shape)));
  }) : null;
  const value = valueAt(i), facing = p.shape === 'door' && value & 8 && y > 0 ? valueAt(i - sx * sz) & 7 : value;
  return shapeBoxes(p.shape, facing, p.shape === 'stairs' ? stairCornerAt(x, y, z, value) : joins);
}

// Where the line from "eye" first enters a box standing in "cell": how far along, and by which side.
function strike(eye, dir, box, cell) {
  let near = -Infinity, far = Infinity, face = [0, 1, 0];
  for (let k = 0; k < 3; k++) {
    const low = cell[k] + box[k], high = cell[k] + box[k + 3];
    if (!dir[k]) { if (eye[k] < low || eye[k] > high) return null; continue; }
    const [a, b] = [(low - eye[k]) / dir[k], (high - eye[k]) / dir[k]].sort((m, n) => m - n);
    if (a > near) { near = a; face = [0, 0, 0]; face[k] = dir[k] > 0 ? -1 : 1; }
    far = Math.min(far, b);
  }
  return near <= far && far >= 0 ? { along: Math.max(0, near), face } : null;
}

// The first block the line through a point of the view meets. "skip" names blocks to look straight through.
// "wide" also meets the blocks of the other tiles in a whole map; such a hit has no index, only its cell.
function pick(px, py, reach = Infinity, skip = null, wide = false) {
  const [sx, sy, sz] = tile.size;
  const { eye, dir } = ray(px, py);
  const cell = eye.map(Math.floor);
  const step = dir.map(d => d > 0 ? 1 : -1);
  const delta = dir.map(d => Math.abs(1 / d));
  const side = dir.map((d, i) => (d > 0 ? cell[i] + 1 - eye[i] : eye[i] - cell[i]) * delta[i]);
  const cut = +$('cut').value;
  let along = 0;                                    // how far along the line this cell starts
  for (let n = 0; n < 4000 && along <= reach; n++) {
    const [x, y, z] = cell;
    const open = x >= 0 && y >= 0 && z >= 0 && x < sx && y < sy && z < sz;
    const i = open ? (y * sz + z) * sx + x : -1;
    let boxes = null;
    if (y < cut) {
      if (open && tile.ids[i]) boxes = skip?.(i) ? null : aimBoxes(x, y, z);
      else if (wide) boxes = around?.aim([x, y, z], !!skip);
    }
    const met = boxes?.map(box => strike(eye, dir, box, cell)).filter(Boolean).sort((a, b) => a.along - b.along)[0];
    if (met && met.along <= reach) {
      return { x, y, z, i: open && tile.ids[i] ? i : -1, face: met.face, point: eye.map((v, k) => v + dir[k] * met.along), boxes };
    }
    const axis = side[0] < side[1] ? (side[0] < side[2] ? 0 : 2) : (side[1] < side[2] ? 1 : 2);
    along = side[axis];
    cell[axis] += step[axis];
    side[axis] += delta[axis];
  }
  return null;
}
function describe(hit) {
  const box = $('info');
  if (!hit) { box.style.display = 'none'; return; }
  const { x, y, z, i } = hit;
  const value = (tile.data[Math.floor(i / 2)] >> (i & 1 ? 0 : 4)) & 15, at = tile.world ? tile.world.where([x, y, z]) : [x, y, z];
  const p = tile.lookup.get(tile.ids[i] * 16 + value);
  const inside = tile.regions.filter(r => [x, y, z].every((v, k) =>
    (k === 1 || v >= r.pos[k]) && (k === 1 || v < r.pos[k] + r.size[k])));
  box.textContent = [
    `${p.label ? `${p.label} (${p.name})` : p.name || 'unknown block'}${p.textured ? '' : ' (no texture, flat colour)'}`,
    `number ${p.id}, variant ${p.data}`,
    `position x ${at[0]}, height ${at[1]}, z ${at[2]}`,
    inside.length ? `over region: ${inside.map(r => r.name || r.tags || r.type).join(', ')}` : '',
    tile.owner.has(i) ? `from prefab: ${tile.owner.get(i)}` : '',
  ].filter(Boolean).join('\n');
  box.style.display = 'block';
}

// ---- key bindings -------------------------------------------------------
// [name, what the menu calls it, default key, true for a key that is held down (one key, no Ctrl or Shift with it)]
const ACTIONS = {
  Everywhere: [['build', 'Build mode on / off', 'KeyB'], ['undo', 'Undo', 'Ctrl+KeyZ'], ['redo', 'Redo', 'Ctrl+KeyY'],
           ['forward', 'Forward', 'KeyW', true], ['back', 'Back', 'KeyS', true], ['left', 'Left', 'KeyA', true],
           ['right', 'Right', 'KeyD', true],
           ['region', 'Make a region where you look (your own maps)', 'KeyV']],
  Camera: [['down', 'Down', 'KeyQ', true], ['up', 'Up', 'KeyE', true],
           ['fast', 'Faster', 'ShiftLeft', true], ['fly', 'Fly mode (Blender-like)', 'Shift+Backquote']],
  'Build mode': [['jump', 'Jump, fly up (twice: fly)', 'Space', true], ['sneak', 'Sneak, fly down', 'ShiftLeft', true],
                 ['sprint', 'Sprint (or forward twice)', 'ControlLeft', true], ['inventory', 'Inventory', 'KeyE'],
                 ['rotate', 'Turn the block in hand', 'KeyR'], ['fill', 'Fill from the last block', 'KeyG'],
                 ['slower', 'Slower', 'BracketLeft'], ['faster', 'Quicker', 'BracketRight'],
                 ['corner1', 'Select: first corner', 'KeyZ'], ['corner2', 'Select: second corner', 'KeyX'],
                 ['deselect', 'Select: clear selection', 'KeyC'], ['taller', 'Select: raise the top', 'PageUp'],
                 ['shorter', 'Select: lower the top', 'PageDown'], ['copy', 'Copy selection', 'Ctrl+KeyC'],
                 ['cut', 'Cut selection', 'Ctrl+KeyX'], ['paste', 'Paste', 'Ctrl+KeyV'],
                 ['clear', 'Delete selection', 'Delete'], ['savePrefab', 'Save selection as a Block Group', 'Ctrl+Shift+KeyS']],
  'Prefab mode': [['turn', 'Turn a piece', 'KeyR'], ['letGo', 'Let go', 'Escape'], ['nudgeUp', 'Nudge up the screen', 'ArrowUp'],
            ['nudgeDown', 'Nudge down the screen', 'ArrowDown'], ['nudgeLeft', 'Nudge left', 'ArrowLeft'],
            ['nudgeRight', 'Nudge right', 'ArrowRight'], ['raise', 'Raise', 'PageUp'], ['lower', 'Lower', 'PageDown'],
            ['remove', 'Remove an added piece (or Backspace)', 'Delete']],
};
const ALL_ACTIONS = Object.values(ACTIONS).flat();
const binds = Object.fromEntries(ALL_ACTIONS.map(([id, , key]) => [id, key]));
try {
  const saved = JSON.parse(localStorage.getItem('keys')) || {};
  // F was the sprint key before Ctrl could be; keys saved back then still say so
  if (saved.sprint === 'KeyF' && !localStorage.getItem('ctrlSprint')) delete saved.sprint;
  localStorage.setItem('ctrlSprint', 'yes');
  if (saved.savePrefab === 'Ctrl+KeyS') delete saved.savePrefab;       // Ctrl+S is "back" while Ctrl sprints
  for (const id in binds) if (typeof saved[id] === 'string') binds[id] = saved[id];
} catch { /* nothing usable was saved */ }

const codeOf = e => e.code.replace(/^(Shift|Control|Alt|Meta)Right$/, '$1Left');      // either side will do
// With Ctrl a letter goes by what is printed on the key, which on a German or French keyboard is not where it is on a US
// one. Not the keys to walk with while Ctrl sprints: on a French keyboard Ctrl+Z is then "forward".
const chordCode = e => {
  const code = codeOf(e);
  if (!(e.ctrlKey || e.metaKey) || !/^[a-z]$/i.test(e.key)) return code;
  if (building && binds.sprint === 'ControlLeft' && ['forward', 'back', 'left', 'right'].some(id => binds[id] === code)) return code;
  return `Key${e.key.toUpperCase()}`;
};
const chordOf = e => (e.ctrlKey || e.metaKey ? 'Ctrl+' : '') + (e.altKey ? 'Alt+' : '') + (e.shiftKey ? 'Shift+' : '') + chordCode(e);
// Shift also means "faster", so a key bound on its own still works with Shift held.
// The same goes for Ctrl while it is held to sprint.
const pressed = (e, id) => chordOf(e) === binds[id] || (!binds[id].includes('+') && (chordOf(e) === `Shift+${binds[id]}`
  || (building && binds.sprint === 'ControlLeft' && chordOf(e) === `Ctrl+${binds[id]}`)));

const KEY_NAMES = { Backquote: '~', ShiftLeft: 'Shift', ControlLeft: 'Ctrl', AltLeft: 'Alt', Escape: 'Esc', ArrowUp: '↑',
  ArrowDown: '↓', ArrowLeft: '←', ArrowRight: '→', PageUp: 'PgUp', PageDown: 'PgDn', Minus: '-', Equal: '=',
  BracketLeft: '[', BracketRight: ']', Semicolon: ';', Quote: "'", Comma: ',', Period: '.', Slash: '/', Backslash: '\\' };
const keyName = bind => bind
  ? bind.split('+').map(part => KEY_NAMES[part] || part.replace(/^(Key|Digit)/, '').replace(/^Numpad/, 'Num ')).join(' + ')
  : 'none';

let waiting = null;                                   // the action whose new key is being asked for
function showKeys() {
  const rows = [];
  for (const [group, actions] of Object.entries(ACTIONS)) {
    rows.push(Object.assign(document.createElement('h4'), { textContent: group }));
    for (const [id, label] of actions) {
      const row = document.createElement('div');
      const button = Object.assign(document.createElement('button'), {
        textContent: waiting === id ? 'Press a key…' : keyName(binds[id]), className: waiting === id ? 'on' : '' });
      button.onclick = () => { waiting = id; showKeys(); };
      row.append(label, button);
      rows.push(row);
    }
  }
  $('keyList').replaceChildren(...rows);
}
function saveKeys() {
  localStorage.setItem('keys', JSON.stringify(binds));
  showKeys();
  showHelp();
}
addEventListener('keydown', e => {
  if (!waiting || !$('keys').open) return;
  e.preventDefault();
  e.stopPropagation();
  if (e.code !== 'Escape') {
    const holds = ALL_ACTIONS.find(a => a[0] === waiting)[3], code = codeOf(e);
    if (holds ? /^(Control|Alt|Meta)Left$/.test(code) && !(waiting === 'sprint' && code === 'ControlLeft')
              : /^(Shift|Control|Alt|Meta)Left$/.test(code)) return;
    const bind = holds ? code : chordOf(e);
    const where = id => Object.keys(ACTIONS).find(group => ACTIONS[group].some(a => a[0] === id));
    const clash = (a, b) => a === b || a === 'Everywhere' || b === 'Everywhere' || [a, b].sort().join() === 'Camera,Prefab mode';
    for (const id in binds) if (binds[id] === bind && clash(where(id), where(waiting))) binds[id] = '';   // one key, one thing
    binds[waiting] = bind;
  }
  waiting = null;
  saveKeys();
}, true);
$('keybinds').onclick = () => { waiting = null; held.clear(); showKeys(); $('keys').showModal(); };
$('keys').onclose = () => { waiting = null; $('keybinds').blur(); };
$('keysClose').onclick = () => $('keys').close();
$('keysReset').onclick = () => {
  waiting = null;
  for (const [id, , key] of ALL_ACTIONS) binds[id] = key;
  saveKeys();
};

// ---- controls -----------------------------------------------------------
// Two ways to move the same camera:
//   blender  the view turns around a pivot point; drag to turn, slide and zoom
//   game     first person: hold the right mouse button to look, fly with WASD and Q / E
let mode = localStorage.getItem('controls') === 'game' ? 'game' : 'blender';
let toggleLook = localStorage.getItem('toggleLook') === 'yes';   // game mode: click instead of hold
function showHelp() {
  const k = id => keyName(binds[id]);
  const walk = `${k('forward')} ${k('left')} ${k('back')} ${k('right')}`;
  const click = editing ? 'Click: pick a thing' : `Click a block: what is it · ${k('build')}: build mode`;
  let line;
  if (flying) {
    line = `Flying · Mouse: look · ${walk}: move · ${k('down')} / ${k('up')}: down / up · ${k('fast')}: faster · Wheel: speed · Click or Enter: stay here · Right-click or Esc: go back`;
  } else if (mode === 'game') {
    line = `${toggleLook ? 'Right-click: start or stop looking around' : 'Hold right mouse: look around'} · ${walk}: move · ${k('down')} / ${k('up')}: down / up · ${k('fast')}: faster · Wheel: fly speed · ${click}`;
  } else {
    line = `Drag or middle-drag: turn · Right-drag or Shift+middle-drag: slide · Wheel: zoom · ${walk} / ${k('down')} ${k('up')}: move · ${k('fly')}: fly · ${click}`;
  }
  if (editing && !flying) {
    line += ` · Drag the picked thing or use ${k('nudgeUp')} ${k('nudgeLeft')} ${k('nudgeDown')} ${k('nudgeRight')}: move · ${k('raise')} / ${k('lower')}: height · ${k('turn')}: turn a piece · ${k('remove')} / Backspace: remove an added one · ${k('undo')} / ${k('redo')}: undo, redo · ${k('letGo')}: let go`;
  }
  $('help').textContent = line;
  $('turn').title = `Quarter turn (${k('turn')}). Turns every copy of the piece`;
}
let flySpeed = 16;                       // game mode, blocks a second
const MAX_PITCH = 1.5607;
const clampPitch = p => Math.min(MAX_PITCH, Math.max(-MAX_PITCH, p));

function pickAt(e) {
  if (!tile) return;
  const r = canvas.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top;
  if (typeof chooseAt === 'function' && chooseAt(x, y)) return;       // regions.js: a region of your own map was chosen
  if (typeof markClicked === 'function' && markClicked(x, y)) return;         // marks.js: an entrance or exit of a whole world
  if (editing) { select(pickThing(x, y)); describe(null); }
  else describe(pick(x, y));
}

function setMode(next) {
  if (next === 'blender' && mode === 'game' && tile) pivotOnCentre();
  stopLooking();
  drag = click = null;
  mode = next;
  localStorage.setItem('controls', mode);
  for (const name of ['blender', 'game']) $(`mode-${name}`).className = name === mode ? 'on' : '';
  showHelp();
  $('toggleRow').hidden = mode !== 'game';
  dirty = true;
}

// Coming out of game mode, turn around whatever is in the middle of the screen, without moving the eye.
function pivotOnCentre() {
  const { eye, back } = basis();
  const hit = pick(canvas.clientWidth / 2, canvas.clientHeight / 2);
  const away = hit ? -dot(sub([hit.x + 0.5, hit.y + 0.5, hit.z + 0.5], eye), back) : 20;
  camera.distance = Math.min(900, Math.max(6, away));
  camera.target = eye.map((v, i) => v - back[i] * camera.distance);
}

// -- blender mode
let drag = null;
canvas.addEventListener('pointerdown', e => {
  if (mode !== 'blender') return;
  const pan = e.button === 2 || e.shiftKey;          // left or middle turns; right, or Shift, slides
  drag = { x: e.clientX, y: e.clientY, moved: 0, pan };
  canvas.setPointerCapture(e.pointerId);
});
canvas.addEventListener('pointermove', e => {
  if (!drag) return;
  const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
  drag.x = e.clientX; drag.y = e.clientY; drag.moved += Math.abs(dx) + Math.abs(dy);
  if (carrying) return;                              // the mouse has a thing: the view stays put
  if (drag.pan) {
    const { right, up } = basis(), k = camera.distance * 2 * Math.tan(FOV / 2) / canvas.clientHeight;
    camera.target = camera.target.map((v, i) => v - right[i] * dx * k + up[i] * dy * k);
  } else {
    camera.yaw -= dx * 0.008;
    camera.pitch = clampPitch(camera.pitch + dy * 0.008);
  }
  dirty = true;
});
canvas.addEventListener('pointerup', e => {
  if (drag && drag.moved < 5) pickAt(e);
  drag = null;
});

// -- game mode
let looking = false, click = null;
function lookBy(dx, dy) {                              // turn the head: the eye stays where it is
  const { eye } = basis();
  camera.yaw -= dx * 0.003;
  camera.pitch = clampPitch(camera.pitch + dy * 0.003);
  const { back } = basis();
  camera.target = eye.map((v, i) => v - back[i] * camera.distance);
  dirty = true;
}
function stopLooking() {
  looking = false;
  if (document.pointerLockElement === canvas) document.exitPointerLock();
}
canvas.addEventListener('mousedown', e => {
  if (e.button === 1) e.preventDefault();              // no browser auto-scroll on middle click
  document.activeElement?.blur();                      // so movement keys go to the camera
  if (mode !== 'game') return;
  if (e.button === 2 && toggleLook && looking) {
    stopLooking();
  } else if (e.button === 2) {
    looking = true;
    // If the browser refuses the lock, looking still works while the button is held.
    canvas.requestPointerLock()?.catch?.(() => {});
  } else if (e.button === 0 && !looking) {
    click = { x: e.clientX, y: e.clientY };
  }
});
addEventListener('mouseup', e => {
  if (mode !== 'game') return;
  if (e.button === 2 && !toggleLook) stopLooking();
  if (e.button === 0 && click) {
    if (Math.abs(e.clientX - click.x) + Math.abs(e.clientY - click.y) < 5) pickAt(e);
    click = null;
  }
});
addEventListener('mousemove', e => {
  // Some browsers report one huge jump as the lock starts; ignore it.
  if ((looking || flying) && Math.abs(e.movementX) < 300 && Math.abs(e.movementY) < 300) lookBy(e.movementX, e.movementY);
});
document.addEventListener('pointerlockchange', () => {
  const locked = document.pointerLockElement === canvas;
  if (locked && flying) flying.locked = true;
  else if (locked && !looking && !building) document.exitPointerLock();             // released before the lock arrived
  else if (!locked && flying?.locked) endFly(false);                   // Esc: the browser takes the key itself
  if (!locked && toggleLook) looking = false;                          // Esc ends a toggled look too
});

// -- fly mode, as Blender's walk navigation: look with the mouse and fly, then stay there or snap back
let flying = null;                  // the view to go back to, and whether the mouse has been captured
function startFly() {
  if (flying || mode !== 'blender' || !tile || carrying || drag) return;
  const { yaw, pitch, distance, target } = camera;
  flying = { view: { yaw, pitch, distance, target: target.slice() }, locked: false };
  canvas.requestPointerLock()?.catch?.(() => {});       // if refused, moving the mouse still looks around
  showHelp();
}
function endFly(stay) {
  if (!flying) return;
  const { view } = flying;
  flying = null;
  if (document.pointerLockElement === canvas) document.exitPointerLock();
  if (!stay) Object.assign(camera, view);
  else pivotOnCentre();                                  // turn around whatever is now in front
  showHelp();
  dirty = true;
}
addEventListener('keydown', e => {
  if ($('keys').open || $('settings').open || e.target.matches('input:not([type=checkbox]):not([type=range]), select, textarea')) return;
  if (!flying) {
    if (building || mode !== 'blender' || e.repeat || !pressed(e, 'fly')) return;
    startFly();
  } else if (e.code === 'Enter' || e.code === 'NumpadEnter' || (!e.repeat && pressed(e, 'fly'))) endFly(true);
  else if (e.code === 'Escape') endFly(false);
  else return;
  e.preventDefault();
  e.stopPropagation();
}, true);
addEventListener('pointerdown', e => {                  // a click while flying only ends it
  if (!flying) return;
  e.preventDefault();
  e.stopPropagation();
  if (e.button !== 1) endFly(e.button === 0);
}, true);
$('toggleLook').checked = toggleLook;
for (const id of ['fps', 'resolution']) {          // performance settings are kept for next time
  const saved = localStorage.getItem(id);
  if (saved !== null && [...$(id).options].some(o => o.value === saved)) $(id).value = saved;
  $(id).onchange = () => { localStorage.setItem(id, $(id).value); dirty = true; };
}
$('toggleLook').onchange = () => {
  toggleLook = $('toggleLook').checked;
  localStorage.setItem('toggleLook', toggleLook ? 'yes' : 'no');
  stopLooking();
  showHelp();
};

// -- both modes
canvas.addEventListener('contextmenu', e => e.preventDefault());
canvas.addEventListener('wheel', e => {
  e.preventDefault();
  if (mode === 'game' || flying) {
    flySpeed = Math.min(200, Math.max(2, flySpeed * Math.exp(-e.deltaY * 0.002)));
    status(`Fly speed: ${Math.round(flySpeed)} blocks a second`);
    return;
  }
  camera.distance = Math.min(tile?.world ? 3000 : 900, Math.max(6, camera.distance * Math.exp(e.deltaY * 0.001)));
  dirty = true;
}, { passive: false });

const held = new Set();
addEventListener('keydown', e => {
  if ($('keys').open || $('settings').open || e.ctrlKey || e.metaKey || e.altKey
      || e.target.matches('input:not([type]), input[type=text], input[type=search], select, textarea')) return;
  held.add(codeOf(e));
});
addEventListener('keyup', e => held.delete(codeOf(e)));
addEventListener('blur', () => { held.clear(); stopLooking(); endFly(false); });

let lastStep = 0;
function step(now) {
  requestAnimationFrame(step);
  if (!frameDue(now)) return;                      // the time passed is made up at the next frame
  const seconds = Math.min(0.1, (now - lastStep) / 1000);
  lastStep = now;
  if ($('animate').checked) {
    clock += seconds;
    dirty = true;                                  // every frame, so nothing looks choppy
  }
  if (tile && !loading) animateModels(seconds);
  if (building) return buildStep(seconds);
  const axis = (plus, minus) => (held.has(binds[plus]) ? 1 : 0) - (held.has(binds[minus]) ? 1 : 0);
  const ahead = axis('forward', 'back'), side = axis('right', 'left'), rise = axis('up', 'down');
  if (!ahead && !side && !rise) return;
  // Game and fly modes go where you look; blender mode slides level. Down and up are always straight.
  const { back, right } = basis();
  const freely = mode === 'game' || flying;
  const forward = freely ? back.map(v => -v) : [-Math.sin(camera.yaw), 0, -Math.cos(camera.yaw)];
  const fast = held.has(binds.fast) ? 3 : 1;
  const far = (freely ? flySpeed : camera.distance) * fast * seconds;
  camera.target = camera.target.map((v, i) => v + (forward[i] * ahead + right[i] * side + (i === 1 ? rise : 0)) * far);
  dirty = true;
}
requestAnimationFrame(step);
for (const name of ['blender', 'game']) $(`mode-${name}`).onclick = () => setMode(name);
$('top').onclick = () => { Object.assign(camera, { yaw: 0, pitch: 1.5607 }); dirty = true; };
$('showMobs').onchange = () => { if (tile) buildModels(); };
for (const id of ['showRegions', 'showDoors', 'showLabels', 'showEffects', 'animate', 'lit', 'postEffects']) $(id).onchange = () => { dirty = true; };
let doorsPlayed = null;                          // the tile whose doors and chests have been told to open
$('openDoors').onclick = () => {                  // each click plays them open once from shut
  doorsPlayed = tile;
  for (const mesh of modelMeshes) if (mesh.mover) mesh.mover.progress = 0;
  $('openDoors').blur();                           // so the space bar can't press it again by accident
  dirty = true;
};
// The list of maps can be hidden to give the view the whole window (L, or the button).
function setListShown(on) {
  document.body.classList.toggle('nolist', !on);
  $('listToggle').textContent = on ? '◀ Maps' : '▶ Maps';
  try { localStorage.setItem('hideList', on ? '' : 'yes'); } catch { /* not kept */ }
  dirty = true;
}
$('listToggle').onclick = () => { setListShown(document.body.classList.contains('nolist')); $('listToggle').blur(); };
try { if (localStorage.getItem('hideList')) setListShown(false); } catch { /* shown */ }
addEventListener('keydown', e => {
  if (e.code !== 'KeyL' || e.ctrlKey || e.metaKey || e.altKey || e.repeat || building || flying
      || e.target.matches('input, select, textarea') || document.querySelector('dialog[open]')) return;
  setListShown(document.body.classList.contains('nolist'));
});
// In the window of its own, full screen is the window's job: the setting is only for a browser tab.
const hideFullRow = () => { $('fullRow').hidden = true; };
if (window.pywebview) hideFullRow(); else addEventListener('pywebviewready', hideFullRow);
// The settings menu. What is ticked in it, and the two lighting boxes beside it, is kept for next time.
const KEPT_TICKS = ['showModels', 'showRegions', 'showMobs', 'showDoors', 'showLabels', 'showEffects', 'animate',
                    'postEffects', 'lit', 'night'];
for (const id of KEPT_TICKS) {
  const saved = localStorage.getItem(id);
  if (saved !== null && !$(id).disabled) $(id).checked = saved === 'yes';
  $(id).addEventListener('change', () => {              // night also ticks the lighting, so all are written
    for (const one of KEPT_TICKS) localStorage.setItem(one, $(one).checked ? 'yes' : 'no');
  });
}
$('openSettings').onclick = () => { held.clear(); $('settings').showModal(); };
$('settings').onclose = () => $('openSettings').blur();
$('settingsClose').onclick = () => $('settings').close();

// switching to night brings in its objects and takes away the day's; how they are lit is a separate matter
async function relight() {
  if (tile && !loading) {
    loading = true;
    try { await buildModels(); } finally { loading = false; }
  }
  if (tile) lampsStale = shadow.stale = dirty = true;
}
$('night').onchange = () => { if ($('night').checked) $('lit').checked = true; relight(); };
$('showModels').onchange = () => { shadow.stale = true; dirty = true; };
$('cut').oninput = () => { $('cutValue').textContent = $('cut').value; shadow.stale = true; dirty = true; };

// ---- tiles --------------------------------------------------------------
let all = [], loading = false;
function showList() {
  const words = $('search').value.toLowerCase().split(/\s+/).filter(Boolean);
  // with a whole map open and nothing searched for, the list is its tiles, in order
  const listed = around && !words.length ? around.list : all;
  const found = listed.filter(t => words.every(w => `${t.group} ${t.id} ${t.name || ''} ${t.imported ? 'imported' : ''}`.toLowerCase().includes(w)));
  $('list').replaceChildren(...found.slice(0, 400).map(t => {
    const button = document.createElement('button');
    const note = document.createElement('small');
    note.textContent = ` ${t.group}`;
    if (t.name) note.textContent = ' my map';
    if (t.imported) note.textContent = ` ${t.group}, imported`;
    button.append(t.name || t.id, note);
    button.className = tile && tile.id === t.id && tile.group === t.group ? 'on' : '';
    button.onclick = () => openAlone(t.group, t.id);
    return button;
  }));
}

async function open(group, id) {
  if (loading) return;
  loading = true;
  try {
    status(`Opening ${id}…`, 0);
    const reply = await getJson(`/api/tile?group=${encodeURIComponent(group)}&id=${encodeURIComponent(id)}`);
    const idBytes = await inflate(reply.ids);
    const next = { ...reply, baseIds: new Uint16Array(idBytes.buffer), baseData: await inflate(reply.data) };
    next.lookup = new Map(next.palette.map(p => [p.id * 16 + p.data, p]));
    await unpackModels(next.models);
    await unpackModels(next.dayModels || []);
    await unpackModels(next.nightModels || []);
    for (const list of Object.values(next.mobModels || {})) await unpackModels(list);
    for (const a of Object.values(next.animations)) a.matrices = new Float32Array((await inflate(a.matrices)).buffer);
    for (const area of Object.values(next.pieces)) await unpackPiece(area);
    for (const area of next.prefabs) {
      area.chosen = 0;
      for (const v of area.variants) {
        await unpackModels(v.models);
        await unpackModels(v.dayModels || []);
        await unpackModels(v.nightModels || []);
        v.ids = new Uint16Array((await inflate(v.ids)).buffer);
        v.data = await inflate(v.data);
      }
    }
    status(`Loading textures (${next.pack})…`, 0.1);
    next.stock = await getJson(`/api/blocks?group=${encodeURIComponent(group)}&id=${encodeURIComponent(id)}`)
      .then(listed => listed.blocks || []).catch(() => []);      // without the list they load as they are placed
    if (around && !around.has(next)) { around.drop(); around = null; }   // a tile from somewhere else
    if (around) await around.prepare(next);                              // adds its blocks' kinds, before their pictures load
    await loadTextures(next.palette, next.stock);
    if (building) leaveBuild();
    $('wholeMap').value = around?.mission || '';
    closeWorld();
    tile = next;
    letGo();
    picked = ghost = carrying = null;
    past = []; future = []; givenUp.clear(); unknownBlocks.clear();
    catalogueFor = null;
    $('pieceList').replaceChildren();
    $('pieceCount').textContent = $('pieceSearch').value = '';
    clearTimeout(nudgeTimer);
    note('');
    applyPrefabs();
    await buildMesh();
    await buildModels();
    buildOutlines();
    buildPrefabPanel();
    if (next.problems.length) console.warn(next.problems.join('\n'));
    const [sx, sy, sz] = tile.size;
    const start = tile.regions.find(r => r.name === 'playerstart');
    camera.target = start ? start.pos.map((v, i) => v + start.size[i] / 2) : [sx / 2, sy / 2, sz / 2];
    camera.distance = start ? 60 : Math.max(sx, sz) * 1.4;
    $('cut').max = sy;                          // the ceiling first, or the value is held to the last tile's
    $('cut').value = sy;
    $('cutValue').textContent = sy;
    $('info').style.display = 'none';
    showList();
    showPicked();
    dirty = true;
    const unknown = [...new Set(tile.palette.filter(p => !p.textured && p.shape !== 'none').map(p => p.id))];
    status(`${id} · ${sx} × ${sy} × ${sz} blocks` + (next.mobs?.length ? ` · Mobs: ${next.mobs.join(', ')}` : '') +
           (unknown.length ? ` · No texture for blocks ${unknown.join(', ')}` : ''));
  } catch (error) {
    status(`Could not open ${id}: ${error.message}`, undefined, true);
    console.error(error);
  } finally {
    loading = false;
  }
}

(async () => {
  if (!gl) return status('This browser can\'t show the 3D view. Use a recent Chrome, Edge or Firefox.', undefined, true);
  if (document.readyState !== 'complete') await new Promise(done => addEventListener('load', done));   // the other scripts
  status('Loading maps…', 0);
  const reply = await getJson('/api/tiles');
  all = reply.tiles;
  $('search').oninput = showList;
  showList();
  setMode(mode);
  applyFov();
  draw();
  listMissions().catch(console.error);
  status(`${all.length} maps. Choose one on the left.` + (reply.problems.length ? ` (${reply.problems.length} files could not be read)` : ''));
  if (reply.problems.length) console.warn(reply.problems.join('\n'));
  const wanted = new URLSearchParams(location.search).get('tile') || 'lobby001';
  const first = all.find(t => t.id === wanted);
  if (first) await open(first.group, first.id);
  if (reply.damaged) status(`Your saved changes could not be read, so the game's maps look untouched. The damaged file is kept in Projects as "${reply.damaged}".`, undefined, true);
})();
