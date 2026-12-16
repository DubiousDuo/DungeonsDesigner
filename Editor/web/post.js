'use strict';
// Post-processing for the lit view. The scene is drawn off screen as amounts of light; then ambient
// occlusion, bloom, vignette and the game's colour grading (grade.js) turn it into the picture.
// A stand-in for Unreal's passes, using each level's own strengths where the game files give them.
const BLOOM_TINTS = [0.3465, 0.138, 0.1176, 0.066, 0.066, 0.061];       // engine defaults, small to wide
const BLOOM_STRENGTH = 0.8, OCCLUSION_STRENGTH = 2.2;                   // fitted by eye

function createPost(gl, program) {
  if (!gl.getExtension('EXT_color_buffer_float')) return null;
  const FULL = `out vec2 vUv;
    void main() { vec2 p = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2); vUv = p; gl_Position = vec4(p * 2.0 - 1.0, 0, 1); }`;
  const VIEW = `uniform vec2 lens; uniform float near; uniform highp sampler2D depthMap;
    float distanceAt(float d) { return 6000.0 * near / (3000.0 + near - (d * 2.0 - 1.0) * (3000.0 - near)); }  // far 3000
    // the middle of the pixel under uv: a depth and a position taken from different places don't agree
    vec2 snap(vec2 uv) { vec2 size = vec2(textureSize(depthMap, 0)); return (floor(uv * size) + 0.5) / size; }
    vec3 viewAt(vec2 uv) { uv = snap(uv); float z = distanceAt(textureLod(depthMap, uv, 0.0).r); return vec3((uv * 2.0 - 1.0) * lens * z, -z); }`;
  const occlude = program(FULL, `in vec2 vUv; ${VIEW} out vec4 color;
    void main() {
      vec2 px = 1.0 / vec2(textureSize(depthMap, 0));
      vec2 here = snap(vUv);
      vec3 p = viewAt(here);
      vec3 l = p - viewAt(here - vec2(px.x, 0)), r = viewAt(here + vec2(px.x, 0)) - p;
      vec3 d = p - viewAt(here - vec2(0, px.y)), u = viewAt(here + vec2(0, px.y)) - p;
      float slack = 0.03 - p.z * lens.y * px.y * 3.0;          // a pixel and a half of the surface, at this distance
      vec3 n = normalize(cross(abs(l.z) < abs(r.z) ? l : r, abs(d.z) < abs(u.z) ? d : u));
      float turn = 6.2832 * fract(52.9829 * fract(dot(gl_FragCoord.xy, vec2(0.06711, 0.00584))));
      vec3 side = normalize(cross(n, abs(n.y) < 0.9 ? vec3(0, 1, 0) : vec3(1, 0, 0))), other = cross(n, side);
      float hidden = 0.0;
      for (int i = 0; i < 16; i++) {
        float k = (float(i) + 0.5) / 16.0, angle = turn + float(i) * 2.39996;
        float out_ = sqrt(k), rise = sqrt(1.0 - k);
        vec3 q = p + (side * cos(angle) * out_ + other * sin(angle) * out_ + n * rise) * (0.25 + 0.85 * k);
        vec2 at = q.xy / (-q.z * lens) * 0.5 + 0.5;
        vec3 seen = viewAt(at);
        float front = seen.z - q.z;
        hidden += step(0.06, front) * step(slack, dot(seen - p, n)) * (1.0 - smoothstep(0.8, 1.6, front));
      }
      color = vec4(1.0 - hidden / 16.0);
    }`);
  const soften = program(FULL, `in vec2 vUv; ${VIEW} uniform sampler2D source; out vec4 color;
    void main() {
      vec2 px = 1.0 / vec2(textureSize(source, 0));
      float z = distanceAt(textureLod(depthMap, vUv, 0.0).r), sum = 0.0, all = 0.0;
      for (int i = -2; i < 2; i++) for (int j = -2; j < 2; j++) {
        vec2 at = vUv + (vec2(i, j) + 0.5) * px;
        float w = 1.0 / (1.0 + 8.0 * abs(distanceAt(textureLod(depthMap, at, 0.0).r) - z));
        sum += w * textureLod(source, at, 0.0).r; all += w;
      }
      color = vec4(sum / all);
    }`);
  // half size at each step; the first keeps only what is bright enough to bleed
  const shrink = program(FULL, `in vec2 vUv; uniform sampler2D source; uniform float threshold; uniform int first; out vec4 color;
    void main() {
      vec2 px = 1.0 / vec2(textureSize(source, 0));
      vec3 c = vec3(0);
      for (int i = 0; i < 4; i++) c += texture(source, vUv + (vec2(i & 1, i >> 1) * 2.0 - 1.0) * px).rgb;
      c *= 0.25;
      if (first == 1) c = min(c, vec3(24.0)) * clamp((dot(c, vec3(0.3, 0.59, 0.11)) - threshold) * 0.1, 0.0, 1.0);
      color = vec4(c, 1);
    }`);
  const widen = program(FULL, `in vec2 vUv; uniform sampler2D source, level; uniform float tint; out vec4 color;
    void main() {
      vec2 px = 1.0 / vec2(textureSize(source, 0));
      vec3 c = vec3(0);
      for (int i = -1; i <= 1; i++) for (int j = -1; j <= 1; j++)
        c += texture(source, vUv + vec2(i, j) * px).rgb * float((2 - abs(i)) * (2 - abs(j))) / 16.0;
      color = vec4(c + texture(level, vUv).rgb * tint, 1);
    }`);
  const compose = program(FULL, `in vec2 vUv; uniform sampler2D scene, shade, glare; uniform highp sampler2D depthMap;
    uniform highp sampler3D table; uniform float occlusion, bloom, vignette, exposure, floorLight, rangeLight; out vec4 color;
    void main() {
      vec3 c = texture(scene, vUv).rgb;
      if (occlusion > 0.0) { float open = texture(shade, vUv).r; c *= mix(1.0, open * open, occlusion); }
      c += texture(glare, vUv).rgb * bloom;
      vec2 size = vec2(textureSize(scene, 0));
      vec2 p = (vUv * 2.0 - 1.0) * size / length(size) * vignette;
      c *= exposure / ((1.0 + dot(p, p)) * (1.0 + dot(p, p)));
      vec3 t = clamp(log2((c + floorLight) / floorLight) / rangeLight, 0.0, 1.0);
      float n = float(textureSize(table, 0).x);
      color = vec4(texture(table, t * (n - 1.0) / n + 0.5 / n).rgb, 1);
      gl_FragDepth = texture(depthMap, vUv).r;                      // so outlines still hide behind walls
    }`);
  const uniforms = (p, ints = {}, floats = {}) => {
    gl.useProgram(p);
    for (const [name, value] of Object.entries(ints)) gl.uniform1i(gl.getUniformLocation(p, name), value);
    for (const [name, value] of Object.entries(floats)) gl.uniform1f(gl.getUniformLocation(p, name), value);
  };
  const empty = gl.createVertexArray();
  const SCENE = 4, DEPTH = 5, WORK = 6, TABLE_UNIT = 7, GLARE = 8;

  const texture = (unit, format, width, height, filter = gl.LINEAR) => {
    const t = gl.createTexture();
    gl.activeTexture(gl.TEXTURE0 + unit);
    gl.bindTexture(gl.TEXTURE_2D, t);
    gl.texStorage2D(gl.TEXTURE_2D, 1, format, width, height);
    for (const [key, value] of [[gl.TEXTURE_MIN_FILTER, filter], [gl.TEXTURE_MAG_FILTER, filter],
                                [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]])
      gl.texParameteri(gl.TEXTURE_2D, key, value);
    return t;
  };
  const target = (format, width, height, unit = WORK) => {
    const map = texture(unit, format, width, height), frame = gl.createFramebuffer();
    gl.bindFramebuffer(gl.FRAMEBUFFER, frame);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, map, 0);
    return { frame, map, width, height };
  };

  let made = null;                  // everything that depends on the size of the view
  function allocate(width, height) {
    if (made) {
      for (const t of made.targets) { gl.deleteFramebuffer(t.frame); gl.deleteTexture(t.map); }
      made.buffers.forEach(b => gl.deleteRenderbuffer(b));
      gl.deleteFramebuffer(made.drawn); gl.deleteFramebuffer(made.solid.frame);
      gl.deleteTexture(made.solid.map); gl.deleteTexture(made.solid.depth);
    }
    const samples = Math.min(4, gl.getParameter(gl.MAX_SAMPLES));
    const drawn = gl.createFramebuffer();
    gl.bindFramebuffer(gl.FRAMEBUFFER, drawn);
    const buffers = [[gl.RGBA16F, gl.COLOR_ATTACHMENT0], [gl.DEPTH_COMPONENT24, gl.DEPTH_ATTACHMENT]].map(([format, at]) => {
      const buffer = gl.createRenderbuffer();
      gl.bindRenderbuffer(gl.RENDERBUFFER, buffer);
      gl.renderbufferStorageMultisample(gl.RENDERBUFFER, samples, format, width, height);
      gl.framebufferRenderbuffer(gl.FRAMEBUFFER, at, gl.RENDERBUFFER, buffer);
      return buffer;
    });
    const solid = target(gl.RGBA16F, width, height, SCENE);
    solid.depth = texture(DEPTH, gl.DEPTH_COMPONENT24, width, height, gl.NEAREST);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.TEXTURE_2D, solid.depth, 0);
    const half = [Math.max(1, width >> 1), Math.max(1, height >> 1)];
    const occluded = target(gl.R8, ...half), softened = target(gl.R8, ...half);
    const sizes = BLOOM_TINTS.map((_, i) => [Math.max(1, width >> (i + 1)), Math.max(1, height >> (i + 1))]);
    const down = sizes.map(s => target(gl.RGBA16F, ...s)), up = sizes.map(s => target(gl.RGBA16F, ...s));
    made = { width, height, drawn, buffers, solid, occluded, softened, down, up, targets: [occluded, softened, ...down, ...up] };
  }

  const table = gl.createTexture();
  let tableFor = null;
  function useTable(settings) {
    const key = JSON.stringify(settings);
    gl.activeTexture(gl.TEXTURE0 + TABLE_UNIT);
    gl.bindTexture(gl.TEXTURE_3D, table);
    if (key === tableFor) return;
    tableFor = key;
    gl.texImage3D(gl.TEXTURE_3D, 0, gl.RGBA8, TABLE.size, TABLE.size, TABLE.size, 0, gl.RGBA, gl.UNSIGNED_BYTE, gradeTable(settings));
    for (const [name, value] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR],
                                 [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE],
                                 [gl.TEXTURE_WRAP_R, gl.CLAMP_TO_EDGE]])
      gl.texParameteri(gl.TEXTURE_3D, name, value);
  }

  const bind = (unit, map) => { gl.activeTexture(gl.TEXTURE0 + unit); gl.bindTexture(gl.TEXTURE_2D, map); };
  const pass = (into) => { gl.bindFramebuffer(gl.FRAMEBUFFER, into.frame); gl.viewport(0, 0, into.width, into.height); };
  const fill = () => gl.drawArrays(gl.TRIANGLES, 0, 3);

  return {
    units: { scene: SCENE, depth: DEPTH },
    begin(width, height) {          // everything drawn from here goes off screen
      if (!made || made.width !== width || made.height !== height) allocate(width, height);
      gl.bindFramebuffer(gl.FRAMEBUFFER, made.drawn);
      gl.viewport(0, 0, width, height);
    },
    resolve() {                     // copy what is drawn so far into textures (water reflects it)
      const { drawn, solid, width, height } = made;
      gl.bindFramebuffer(gl.READ_FRAMEBUFFER, drawn);
      gl.bindFramebuffer(gl.DRAW_FRAMEBUFFER, solid.frame);
      gl.blitFramebuffer(0, 0, width, height, 0, 0, width, height, gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT, gl.NEAREST);
      gl.bindFramebuffer(gl.FRAMEBUFFER, drawn);
      bind(SCENE, solid.map); bind(DEPTH, solid.depth); gl.activeTexture(gl.TEXTURE0);
    },
    // effects: {on, occlusion, bloom, threshold, vignette, exposure, grade}
    finish(effects, lens, near) {
      this.resolve();
      const { solid, occluded, softened, down, up, width, height } = made;
      gl.bindVertexArray(empty);
      gl.disable(gl.DEPTH_TEST); gl.disable(gl.BLEND);
      const occlusion = effects.on ? Math.min(1, effects.occlusion * OCCLUSION_STRENGTH) : 0;
      const bloom = effects.on ? effects.bloom * BLOOM_STRENGTH : 0;
      if (occlusion) {
        pass(occluded);
        uniforms(occlude, { depthMap: DEPTH });
        gl.uniform2fv(gl.getUniformLocation(occlude, 'lens'), lens);
        gl.uniform1f(gl.getUniformLocation(occlude, 'near'), near);
        fill();
        pass(softened); bind(WORK, occluded.map);
        uniforms(soften, { depthMap: DEPTH, source: WORK });
        gl.uniform2fv(gl.getUniformLocation(soften, 'lens'), lens);
        gl.uniform1f(gl.getUniformLocation(soften, 'near'), near);
        fill();
      }
      if (bloom) {
        for (let i = 0; i < down.length; i++) {
          pass(down[i]); bind(WORK, i ? down[i - 1].map : solid.map);
          uniforms(shrink, { source: WORK, first: i ? 0 : 1 }, { threshold: effects.threshold });
          fill();
        }
        for (let i = down.length - 1; i >= 0; i--) {
          const last = i === down.length - 1;
          pass(up[i]);
          bind(WORK, last ? down[i].map : up[i + 1].map); bind(GLARE, down[i].map);
          uniforms(widen, { source: WORK, level: GLARE }, { tint: last ? 0 : BLOOM_TINTS[i] });
          fill();
        }
      }
      gl.bindFramebuffer(gl.FRAMEBUFFER, null);
      gl.viewport(0, 0, width, height);
      useTable(effects.grade);
      bind(WORK, softened.map); bind(GLARE, up[0].map);
      uniforms(compose, { scene: SCENE, depthMap: DEPTH, shade: WORK, glare: GLARE, table: TABLE_UNIT },
               { occlusion, bloom, vignette: effects.on ? effects.vignette : 0, exposure: effects.exposure,
                 floorLight: TABLE.floor, rangeLight: TABLE.range });
      gl.enable(gl.DEPTH_TEST); gl.depthFunc(gl.ALWAYS);
      fill();
      gl.depthFunc(gl.LESS);
      gl.activeTexture(gl.TEXTURE0);
    },
  };
}
