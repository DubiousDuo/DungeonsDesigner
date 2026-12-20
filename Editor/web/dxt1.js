// A picture as DXT1 blocks, the form the game's loading pictures are stored in. Each 4 by 4 square of pixels becomes
// 8 bytes: two colours and, for each pixel, which of four shades between them it is nearest.
// rgba: the pixels as a canvas gives them (width * height * 4 bytes); width and height are multiples of 4.
function encodeDxt1(rgba, width, height) {
  const out = new Uint8Array(width * height / 2);
  const red = new Int32Array(16), green = new Int32Array(16), blue = new Int32Array(16);
  const shade = (r, g, b) => ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3);
  const expand = c => [((c >> 11) & 31) * 255 / 31, ((c >> 5) & 63) * 255 / 63, (c & 31) * 255 / 31];
  let at = 0;
  for (let by = 0; by < height; by += 4) {
    for (let bx = 0; bx < width; bx += 4) {
      let lowR = 255, lowG = 255, lowB = 255, highR = 0, highG = 0, highB = 0;
      for (let i = 0; i < 16; i++) {
        const o = ((by + (i >> 2)) * width + bx + (i & 3)) * 4;
        red[i] = rgba[o]; green[i] = rgba[o + 1]; blue[i] = rgba[o + 2];
        lowR = Math.min(lowR, red[i]); highR = Math.max(highR, red[i]);
        lowG = Math.min(lowG, green[i]); highG = Math.max(highG, green[i]);
        lowB = Math.min(lowB, blue[i]); highB = Math.max(highB, blue[i]);
      }
      // the colours at the corners of the box the block's pixels fill, drawn a little in so the ends are not extremes
      const inR = (highR - lowR) >> 4, inG = (highG - lowG) >> 4, inB = (highB - lowB) >> 4;
      let c0 = shade(highR - inR, highG - inG, highB - inB), c1 = shade(lowR + inR, lowG + inG, lowB + inB);
      if (c0 < c1) [c0, c1] = [c1, c0];
      let bits = 0;
      if (c0 !== c1) {
        const a = expand(c0), b = expand(c1);
        const palette = [a, b, a.map((v, k) => (2 * v + b[k]) / 3), a.map((v, k) => (v + 2 * b[k]) / 3)];
        for (let i = 0; i < 16; i++) {
          let best = 0, nearest = Infinity;
          for (let k = 0; k < 4; k++) {
            const d = (red[i] - palette[k][0]) ** 2 + (green[i] - palette[k][1]) ** 2 + (blue[i] - palette[k][2]) ** 2;
            if (d < nearest) { nearest = d; best = k; }
          }
          bits |= best << (2 * i);
        }
      }
      out[at] = c0 & 255; out[at + 1] = c0 >> 8; out[at + 2] = c1 & 255; out[at + 3] = c1 >> 8;
      out[at + 4] = bits & 255; out[at + 5] = (bits >> 8) & 255; out[at + 6] = (bits >> 16) & 255; out[at + 7] = (bits >>> 24) & 255;
      at += 8;
    }
  }
  return out;
}
if (typeof module !== 'undefined') module.exports = { encodeDxt1 };
