'use strict';
// The colour side of Unreal 4.22's post-processing: white balance, the level's colour grading and the
// filmic tone curve. Like the engine, the viewer works it all out once into a small 3D table.

const rows = m => v => m.map(r => r[0] * v[0] + r[1] * v[1] + r[2] * v[2]);
const times = (a, b) => a.map(r => [0, 1, 2].map(c => r[0] * b[0][c] + r[1] * b[1][c] + r[2] * b[2][c]));
function inverse([[a, b, c], [d, e, f], [g, h, i]]) {
  const A = e * i - f * h, B = f * g - d * i, C = d * h - e * g, det = a * A + b * B + c * C;
  return [[A, c * h - b * i, b * f - c * e], [B, a * i - c * g, c * d - a * f], [C, b * g - a * h, a * e - b * d]]
    .map(r => r.map(v => v / det));
}
const SRGB_XYZ = [[0.4124564, 0.3575761, 0.1804375], [0.2126729, 0.7151522, 0.072175], [0.0193339, 0.119192, 0.9503041]];
const XYZ_AP1 = [[1.6410233797, -0.3248032942, -0.2364246952], [-0.6636628587, 1.6153315917, 0.0167563477],
                 [0.0117218943, -0.008284442, 0.9883948585]];
const AP1_AP0 = [[0.6954522414, 0.1406786965, 0.1638690622], [0.0447945634, 0.8596711185, 0.0955343182],
                 [-0.0055258826, 0.0040252103, 1.0015006723]];
const D65_D60 = [[1.01303, 0.00610531, -0.014971], [0.00769823, 0.998165, -0.00503203], [-0.00284131, 0.00468516, 0.924507]];
const SRGB_AP1 = times(XYZ_AP1, times(D65_D60, SRGB_XYZ));
const AP1_SRGB = inverse(SRGB_AP1);
const BLUE = [[0.9404372683, -0.0183068787, 0.0778696104], [0.0083786969, 0.8286599939, 0.1629613092],
              [0.0005471261, -0.0008833746, 1.0003362486]];
const BLUE_AP1 = times(inverse(AP1_AP0), times(BLUE, AP1_AP0));
const BLUE_BACK = inverse(BLUE_AP1);
const LUMA = [0.2722287168, 0.6740817658, 0.0536895174];
const luma = c => c[0] * LUMA[0] + c[1] * LUMA[1] + c[2] * LUMA[2];
const mixed = (a, b, t) => a.map((v, i) => v + (b[i] - v) * t);
const smooth = (lo, hi, x) => { const t = Math.min(1, Math.max(0, (x - lo) / (hi - lo))); return t * t * (3 - 2 * t); };

function whiteBalance(temperature, tint) {
  const planck = t => {
    const u = (0.860117757 + 1.54118254e-4 * t + 1.28641212e-7 * t * t) / (1 + 8.42420235e-4 * t + 7.08145163e-7 * t * t);
    const v = (0.317398726 + 4.22806245e-5 * t + 4.20481691e-8 * t * t) / (1 - 2.89741816e-5 * t + 1.61456053e-7 * t * t);
    return [u, v];
  };
  const xy = ([u, v]) => [3 * u / (2 * u - 8 * v + 4), 2 * v / (2 * u - 8 * v + 4)];
  const daylight = t => {
    const k = t * 1.4388 / 1.438;
    const x = k <= 7000 ? 0.244063 + (0.09911e3 + (2.9678e6 - 4.607e9 / k) / k) / k
                        : 0.23704 + (0.24748e3 + (1.9018e6 - 2.0064e9 / k) / k) / k;
    return [x, -3 * x * x + 2.87 * x - 0.275];
  };
  const [u, v] = planck(temperature), t = temperature;
  let du = (-1.13758118e9 - 1.91615621e6 * t - 1.54177 * t * t) / (1.41213984e6 + 1189.62 * t + t * t) ** 2;
  let dv = (1.97471536e9 - 705674 * t - 308.607 * t * t) / (6.19363586e6 - 179.456 * t + t * t) ** 2;
  const length = Math.hypot(du, dv); du /= length; dv /= length;
  const onLocus = xy([u, v]), shifted = xy([u - dv * tint * 0.05, v + du * tint * 0.05]);
  const source = (temperature < 4000 ? onLocus : daylight(temperature)).map((c, i) => c + shifted[i] - onLocus[i]);
  const XYZ = ([x, y]) => [x / y, 1, (1 - x - y) / y];
  const cone = [[0.8951, 0.2664, -0.1614], [-0.7502, 1.7135, 0.0367], [0.0389, -0.0685, 1.0296]];
  const from = rows(cone)(XYZ(source)), to = rows(cone)(XYZ([0.3127, 0.329]));
  const scale = [0, 1, 2].map(r => [0, 1, 2].map(c => r === c ? to[r] / from[r] : 0));
  return times(inverse(SRGB_XYZ), times(times(inverse(cone), times(scale, cone)), SRGB_XYZ));
}

// One of Unreal's four sets of grading wheels, applied to a colour in its working space.
function correct(colour, y, w) {
  return [0, 1, 2].map(i => {
    let c = Math.max(0, y + (colour[i] - y) * w.saturation[i] * w.saturation[3]);
    c = Math.pow(c / 0.18, w.contrast[i] * w.contrast[3]) * 0.18;
    c = Math.pow(c, 1 / (w.gamma[i] * w.gamma[3]));
    return c * w.gain[i] * w.gain[3] + w.offset[i] + w.offset[3];
  });
}

function toneCurve(x, s) {                       // one channel, in the working space
  const toe = 1 + s.blackClip - s.toe, shoulder = 1 + s.whiteClip - s.shoulder;
  const bt = (0.18 + s.blackClip) / toe - 1;
  const toeMatch = s.toe > 0.8 ? (1 - s.toe - 0.18) / s.slope + Math.log10(0.18)
    : Math.log10(0.18) - 0.5 * Math.log((1 + bt) / (1 - bt)) * (toe / s.slope);
  const straightMatch = (1 - s.toe) / s.slope - toeMatch, shoulderMatch = s.shoulder / s.slope - straightMatch;
  const log = Math.log10(Math.max(x, 1e-10)), straight = s.slope * (log + straightMatch);
  const low = log < toeMatch ? -s.blackClip + 2 * toe / (1 + Math.exp(-2 * s.slope / toe * (log - toeMatch))) : straight;
  const high = log > shoulderMatch
    ? 1 + s.whiteClip - 2 * shoulder / (1 + Math.exp(2 * s.slope / shoulder * (log - shoulderMatch))) : straight;
  let t = Math.min(1, Math.max(0, (log - toeMatch) / (shoulderMatch - toeMatch)));
  if (shoulderMatch < toeMatch) t = 1 - t;
  t = (3 - 2 * t) * t * t;
  return low + (high - low) * t;
}

const NEUTRAL_WHEELS = () => ({ saturation: [1, 1, 1, 1], contrast: [1, 1, 1, 1], gamma: [1, 1, 1, 1],
                                gain: [1, 1, 1, 1], offset: [0, 0, 0, 0] });
const FILM = { slope: 0.88, toe: 0.55, shoulder: 0.26, blackClip: 0, whiteClip: 0.04 };       // engine defaults

// Returns a function from scene light (linear, as the lighting works it out) to what is shown (0..1).
function makeGrade(post = {}) {
  const balance = whiteBalance(post.temperature || 6500, post.tint || 0);
  const wheels = name => Object.assign(NEUTRAL_WHEELS(), (post.wheels || {})[name]);
  const all = wheels('all'), shadows = wheels('shadows'), midtones = wheels('midtones'), highlights = wheels('highlights');
  const joined = region => ({
    saturation: all.saturation.map((v, i) => v * region.saturation[i]),
    contrast: all.contrast.map((v, i) => v * region.contrast[i]),
    gamma: all.gamma.map((v, i) => v * region.gamma[i]),
    gain: all.gain.map((v, i) => v * region.gain[i]),
    offset: all.offset.map((v, i) => v + region.offset[i]),
  });
  const regions = [joined(shadows), joined(midtones), joined(highlights)];
  return light => {
    let c = rows(SRGB_AP1)(rows(balance)(light)).map(v => Math.max(0, v));
    const y = luma(c);
    const low = 1 - smooth(0, post.shadowsMax || 0.09, y), high = smooth(post.highlightsMin || 0.5, 1, y);
    const [a, b, d] = regions.map(w => correct(c, y, w));
    c = a.map((v, i) => v * low + b[i] * (1 - low - high) + d[i] * high);
    c = mixed(c, rows(BLUE_AP1)(c), 0.6).map(v => Math.max(0, v));
    c = mixed([luma(c), luma(c), luma(c)], c, 0.96);
    c = c.map(v => toneCurve(v, FILM));
    c = mixed([luma(c), luma(c), luma(c)], c, 0.93).map(v => Math.max(0, v));
    c = mixed(c, rows(BLUE_BACK)(c), 0.6);
    return rows(AP1_SRGB)(c).map(v => {
      const x = Math.min(1, Math.max(0, v));
      return x <= 0.0031308 ? x * 12.92 : 1.055 * Math.pow(x, 1 / 2.4) - 0.055;
    });
  };
}

// The table is spaced by brightness, finer in the dark, up to sixteen times paper white.
const TABLE = { size: 40, floor: 0.002, range: Math.log2(16.002 / 0.002) };
function gradeTable(post) {
  const n = TABLE.size, out = new Uint8Array(n * n * n * 4), grade = makeGrade(post);
  const value = i => TABLE.floor * 2 ** (i / (n - 1) * TABLE.range) - TABLE.floor;
  let at = 0;
  for (let b = 0; b < n; b++) for (let g = 0; g < n; g++) for (let r = 0; r < n; r++) {
    const c = grade([value(r), value(g), value(b)]);
    out[at++] = c[0] * 255 + 0.5; out[at++] = c[1] * 255 + 0.5; out[at++] = c[2] * 255 + 0.5; out[at++] = 255;
  }
  return out;
}

if (typeof module !== 'undefined') module.exports = { makeGrade, gradeTable, TABLE };
