/**
 * Procedural dot-matrix scenery extension for Lakeside (136x152 center, 5px cells).
 * Matches lakeside.py palette, 4x4 Bayer dithering, 5x5 dot kernel, seasons, and particles.
 */
(function () {
  "use strict";

  const BASE_W = 136;
  const BASE_H = 152;
  const CELL_SIZE = 5;
  const HORIZON_Y = 77;
  const SHORE_Y = 113;
  const SEASON_LEN = 8.52;
  const NUM_SEASONS = 4;
  const YEAR_LEN = SEASON_LEN * NUM_SEASONS;

  const PALETTE_HEX = [
    "#0a0908", "#16120e", "#241b13", "#36271b", "#4b3626", "#644834", "#826148", "#a88362", "#cbb08c",
    "#121e0c", "#1b2e11", "#264016", "#35581b", "#487021", "#5c8826",
    "#72a22c", "#8ab838", "#a4d046", "#c0e45c", "#d8f07e", "#ecf8bc",
    "#1d3428", "#2a483a", "#3b5c4e", "#517464", "#6d8e7e", "#8cad9b", "#afcbb8",
    "#112e33", "#184247", "#215a5e", "#2d7476", "#3d8f8e", "#54aba7", "#74c7c0", "#a2dfd5",
    "#3d140a", "#5f1e0e", "#872c12", "#b33f15", "#d95b1a", "#f07c24", "#f8a138", "#fbc654", "#fde488",
    "#584b1a", "#7c6b24", "#a48e2e", "#cab23c", "#e6d256",
    "#9c8872", "#b99e82", "#d6b898", "#8896a2",
    "#1c2432", "#2c3749", "#3f4d63", "#56667e", "#71829b", "#8ea0b8", "#aebfd4",
    "#cbd8e6", "#e4f1ff", "#f2f7fb", "#ffffff",
    "#60b832", "#8ee04c", "#c6f27c", "#f4c6d8", "#fff0f5", "#fbf4df", "#fafae6",
  ];

  const BAYER_4X4 = [
    0 / 16, 8 / 16, 2 / 16, 10 / 16,
    12 / 16, 4 / 16, 14 / 16, 6 / 16,
    3 / 16, 11 / 16, 1 / 16, 9 / 16,
    15 / 16, 7 / 16, 13 / 16, 5 / 16,
  ];

  const COL_SKY_TOP = [[0.55, 0.70, 0.64], [0.58, 0.60, 0.62], [0.70, 0.76, 0.84], [0.58, 0.75, 0.78]];
  const COL_SKY_MID = [[0.70, 0.80, 0.71], [0.78, 0.66, 0.54], [0.78, 0.83, 0.90], [0.74, 0.85, 0.82]];
  const COL_HILL = [[0.40, 0.52, 0.47], [0.48, 0.44, 0.36], [0.52, 0.58, 0.67], [0.44, 0.56, 0.54]];
  const COL_FAR_TREE = [[0.16, 0.28, 0.21], [0.24, 0.24, 0.14], [0.22, 0.28, 0.36], [0.20, 0.34, 0.24]];
  const COL_WATER_FAR = [[0.24, 0.50, 0.49], [0.26, 0.44, 0.43], [0.25, 0.32, 0.42], [0.25, 0.52, 0.52]];
  const COL_WATER_NEAR = [[0.12, 0.37, 0.39], [0.14, 0.33, 0.35], [0.16, 0.22, 0.31], [0.14, 0.40, 0.43]];
  const COL_GRASS_SUN = [[0.65, 0.86, 0.27], [0.84, 0.75, 0.30], [0.72, 0.78, 0.82], [0.62, 0.90, 0.34]];
  const COL_GRASS_SHADE = [[0.13, 0.26, 0.10], [0.24, 0.22, 0.09], [0.32, 0.38, 0.46], [0.16, 0.34, 0.14]];
  const COL_LEAF_DARK = [[0.11, 0.24, 0.07], [0.32, 0.10, 0.04], [0.28, 0.26, 0.24], [0.15, 0.34, 0.10]];
  const COL_LEAF_MID = [[0.36, 0.58, 0.15], [0.78, 0.28, 0.08], [0.45, 0.44, 0.42], [0.44, 0.72, 0.20]];
  const COL_LEAF_BRIGHT = [[0.74, 0.90, 0.34], [0.98, 0.66, 0.20], [0.72, 0.74, 0.76], [0.80, 0.96, 0.46]];
  const COL_BEAM = [[0.16, 0.18, 0.12], [0.21, 0.16, 0.10], [0.03, 0.04, 0.06], [0.16, 0.19, 0.15]];
  const COL_SUN_TINT = [[0.86, 0.98, 0.86], [0.98, 0.86, 0.68], [0.72, 0.78, 0.88], [0.90, 0.98, 0.92]];

  const NOISE_B64 = {
    foliage: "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",
    bark: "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",
    dapple: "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",
    water: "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",
  };

  function decodeNoise64(b64) {
    let bytes;
    if (typeof atob === "function") {
      const bin = atob(b64);
      bytes = new Uint8Array(bin.length);
      for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    } else {
      bytes = Uint8Array.from(Buffer.from(b64, "base64"));
    }
    const out = new Float32Array(bytes.length);
    for (let i = 0; i < bytes.length; i++) out[i] = bytes[i] / 255.0;
    return out;
  }

  const NOISE_FOLIAGE = decodeNoise64(NOISE_B64.foliage);
  const NOISE_BARK = decodeNoise64(NOISE_B64.bark);
  const NOISE_DAPPLE = decodeNoise64(NOISE_B64.dapple);
  const NOISE_WATER = decodeNoise64(NOISE_B64.water);

  function clamp(v, lo, hi) {
    return v < lo ? lo : v > hi ? hi : v;
  }

  function smoothstep(x) {
    const t = clamp(x, 0.0, 1.0);
    return t * t * (3.0 - 2.0 * t);
  }

  function posMod(v, m) {
    const r = v % m;
    return r < 0 ? r + m : r;
  }

  function sampleBilinear(grid, x, y) {
    const fx = posMod(x, 64.0);
    const fy = posMod(y, 64.0);
    const x0 = Math.floor(fx) & 63;
    const y0 = Math.floor(fy) & 63;
    const x1 = (x0 + 1) & 63;
    const y1 = (y0 + 1) & 63;
    const tx = smoothstep(fx - Math.floor(fx));
    const ty = smoothstep(fy - Math.floor(fy));
    const row0 = y0 * 64;
    const row1 = y1 * 64;
    const v00 = grid[row0 + x0];
    const v10 = grid[row0 + x1];
    const v01 = grid[row1 + x0];
    const v11 = grid[row1 + x1];
    const top = v00 * (1.0 - tx) + v10 * tx;
    const bot = v01 * (1.0 - tx) + v11 * tx;
    return top * (1.0 - ty) + bot * ty;
  }

  function fbm(grid, x, y, octaves) {
    let val = 0.0;
    let amp = 0.5;
    let freq = 1.0;
    let norm = 0.0;
    for (let i = 0; i < octaves; i++) {
      val += amp * sampleBilinear(grid, x * freq, y * freq);
      norm += amp;
      amp *= 0.5;
      freq *= 2.0;
    }
    return val / norm;
  }

  function blendSeason(w, table, out) {
    out[0] = w[0] * table[0][0] + w[1] * table[1][0] + w[2] * table[2][0] + w[3] * table[3][0];
    out[1] = w[0] * table[0][1] + w[1] * table[1][1] + w[2] * table[2][1] + w[3] * table[3][1];
    out[2] = w[0] * table[0][2] + w[1] * table[1][2] + w[2] * table[2][2] + w[3] * table[3][2];
    return out;
  }

  function seasonState(tSec) {
    const phase = posMod(tSec, YEAR_LEN) / SEASON_LEN;
    const k = Math.floor(phase) % NUM_SEASONS;
    const u = phase - Math.floor(phase);
    const m = smoothstep((u - 0.45) / 0.55);
    const w = [0, 0, 0, 0];
    w[k] = 1.0 - m;
    w[(k + 1) % NUM_SEASONS] = m;
    return { w, phase };
  }

  function cyclicWindow(phase, start, peakIn, peakOut, end) {
    let best = 0.0;
    for (let s = -4; s <= 4; s += 4) {
      const p = phase + s;
      if (p >= start && p <= end) {
        const rise = smoothstep((p - start) / Math.max(1e-4, peakIn - start));
        const fall = 1.0 - smoothstep((p - peakOut) / Math.max(1e-4, end - peakOut));
        const val = rise * fall;
        if (val > best) best = val;
      }
    }
    return best;
  }

  // Build Palette & 32x32x32 LUT + 5x5 dot kernels once
  const PALETTE_F32 = new Float32Array(PALETTE_HEX.length * 3);
  const PALETTE_U8 = new Uint8Array(PALETTE_HEX.length * 3);
  const PALETTE_LUM_IDX = new Uint8Array(PALETTE_HEX.length);
  const DOT_LEVELS = 32;
  for (let i = 0; i < PALETTE_HEX.length; i++) {
    const h = PALETTE_HEX[i].slice(1);
    const r = parseInt(h.slice(0, 2), 16);
    const g = parseInt(h.slice(2, 4), 16);
    const b = parseInt(h.slice(4, 6), 16);
    PALETTE_U8[i * 3] = r;
    PALETTE_U8[i * 3 + 1] = g;
    PALETTE_U8[i * 3 + 2] = b;
    const rf = r / 255.0;
    const gf = g / 255.0;
    const bf = b / 255.0;
    PALETTE_F32[i * 3] = rf;
    PALETTE_F32[i * 3 + 1] = gf;
    PALETTE_F32[i * 3 + 2] = bf;
    const lum = 0.30 * rf + 0.59 * gf + 0.11 * bf;
    PALETTE_LUM_IDX[i] = clamp(Math.round(lum * (DOT_LEVELS - 1)), 0, DOT_LEVELS - 1);
  }

  const LUT_LEVELS = 32;
  const LUT = new Uint8Array(LUT_LEVELS * LUT_LEVELS * LUT_LEVELS);
  (function buildLut() {
    const nPal = PALETTE_HEX.length;
    let ptr = 0;
    for (let ir = 0; ir < LUT_LEVELS; ir++) {
      const r = ir / (LUT_LEVELS - 1);
      for (let ig = 0; ig < LUT_LEVELS; ig++) {
        const g = ig / (LUT_LEVELS - 1);
        for (let ib = 0; ib < LUT_LEVELS; ib++) {
          const b = ib / (LUT_LEVELS - 1);
          let bestIdx = 0;
          let bestDist = 1e9;
          for (let p = 0; p < nPal; p++) {
            const dr = r - PALETTE_F32[p * 3];
            const dg = g - PALETTE_F32[p * 3 + 1];
            const db = b - PALETTE_F32[p * 3 + 2];
            const d = 0.30 * dr * dr + 0.59 * dg * dg + 0.11 * db * db;
            if (d < bestDist) {
              bestDist = d;
              bestIdx = p;
            }
          }
          LUT[ptr++] = bestIdx;
        }
      }
    }
  })();

  // Precompute 32x5x5 circular dot kernel weights [0..256]
  const DOT_LUT_Q = new Uint16Array(DOT_LEVELS * 25);
  (function buildDotKernels() {
    const center = (CELL_SIZE - 1) * 0.5;
    for (let l = 0; l < DOT_LEVELS; l++) {
      const lum = l / (DOT_LEVELS - 1);
      const rad = 1.68 + 0.54 * lum;
      for (let dy = 0; dy < CELL_SIZE; dy++) {
        for (let dx = 0; dx < CELL_SIZE; dx++) {
          const dist = Math.hypot(dx - center, dy - center);
          const disc = 1.0 - smoothstep((dist - (rad - 0.65)) / 1.15);
          const core = Math.exp(-0.55 * dist * dist);
          const w = 0.04 + 0.96 * (0.90 * disc + 0.10 * core);
          DOT_LUT_Q[l * 25 + dy * 5 + dx] = clamp(Math.round(w * 256.0), 0, 256);
        }
      }
    }
  })();

  // Precompute packed ABGR dot patterns for each palette entry (little-endian Uint32)
  const PALETTE_DOT_U32 = new Uint32Array(PALETTE_HEX.length * 25);
  for (let p = 0; p < PALETTE_HEX.length; p++) {
    const r0 = PALETTE_U8[p * 3];
    const g0 = PALETTE_U8[p * 3 + 1];
    const b0 = PALETTE_U8[p * 3 + 2];
    const lumIdx = PALETTE_LUM_IDX[p];
    for (let k = 0; k < 25; k++) {
      const w = DOT_LUT_Q[lumIdx * 25 + k];
      const rr = (r0 * w) >> 8;
      const gg = (g0 * w) >> 8;
      const bb = (b0 * w) >> 8;
      PALETTE_DOT_U32[p * 25 + k] = (255 << 24) | (bb << 16) | (gg << 8) | rr;
    }
  }

  function makeMulberry32(seed) {
    let a = seed >>> 0;
    return function () {
      a = (a + 0x6d2b79f5) | 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296.0;
    };
  }

  function boxBlur3(src, w, h, dst) {
    // Separable radius=1 (3x3) box blur on RGB float buffer
    const tmp = new Float32Array(w * h * 3);
    for (let y = 0; y < h; y++) {
      const row = y * w;
      for (let x = 0; x < w; x++) {
        const xm = x > 0 ? x - 1 : 0;
        const xp = x < w - 1 ? x + 1 : w - 1;
        const i0 = (row + xm) * 3;
        const i1 = (row + x) * 3;
        const i2 = (row + xp) * 3;
        const o = (row + x) * 3;
        tmp[o] = (src[i0] + src[i1] + src[i2]) / 3.0;
        tmp[o + 1] = (src[i0 + 1] + src[i1 + 1] + src[i2 + 1]) / 3.0;
        tmp[o + 2] = (src[i0 + 2] + src[i1 + 2] + src[i2 + 2]) / 3.0;
      }
    }
    for (let y = 0; y < h; y++) {
      const ym = (y > 0 ? y - 1 : 0) * w;
      const y1 = y * w;
      const yp = (y < h - 1 ? y + 1 : h - 1) * w;
      for (let x = 0; x < w; x++) {
        const i0 = (ym + x) * 3;
        const i1 = (y1 + x) * 3;
        const i2 = (yp + x) * 3;
        const o = (y1 + x) * 3;
        dst[o] = (tmp[i0] + tmp[i1] + tmp[i2]) / 3.0;
        dst[o + 1] = (tmp[i0 + 1] + tmp[i1 + 1] + tmp[i2 + 1]) / 3.0;
        dst[o + 2] = (tmp[i0 + 2] + tmp[i1 + 2] + tmp[i2 + 2]) / 3.0;
      }
    }
  }

  class ExtendedDotMatrixScene {
    constructor(xMin, xMax, yMin, yMax) {
      this.xMin = xMin;
      this.xMax = xMax;
      this.yMin = yMin;
      this.yMax = yMax;
      this.gridW = xMax - xMin;
      this.gridH = yMax - yMin;
      this.nCells = this.gridW * this.gridH;
      this.pixW = this.gridW * CELL_SIZE;
      this.pixH = this.gridH * CELL_SIZE;

      this._buildGeometry();
      this._buildParticles();

      this.rgb = new Float32Array(this.nCells * 3);
      this.idxBuf = new Uint8Array(this.nCells);
      this.halfW = Math.max(1, Math.floor(this.gridW / 2));
      this.halfH = Math.max(1, Math.floor(this.gridH / 2));
      this.halfBuf = new Float32Array(this.halfW * this.halfH * 3);
      this.hazeBuf = new Float32Array(this.halfW * this.halfH * 3);
      this.bloomBuf1 = new Float32Array(this.halfW * this.halfH * 3);
      this.bloomBuf2 = new Float32Array(this.halfW * this.halfH * 3);
      this.shineBuf = new Float32Array(this.halfW * this.halfH * 3);
    }

    _insideCenterSkipped(wx, wy) {
      // Leave a 1-cell painted collar behind the center video edges (x=0, x=135, y=0, y=151)
      return wx >= 1 && wx <= BASE_W - 2 && wy >= 1 && wy <= BASE_H - 2;
    }

    _buildGeometry() {
      const n = this.nCells;
      this.skyV = new Float32Array(n);
      this.zenithDark = new Float32Array(n);
      this.farHill = new Uint8Array(n);
      this.hillMistK = new Float32Array(n);
      this.horizonGlow = new Float32Array(n);
      this.farTreeline = new Uint8Array(n);
      this.farSnowCap = new Uint8Array(n);
      this.shoreShrub = new Uint8Array(n);

      this.isWater = new Uint8Array(n);
      this.waterDepth = new Float32Array(n);
      this.reflSrcY = new Int16Array(n);
      this.reflK = new Float32Array(n);
      this.sunCore = new Float32Array(n);

      this.isGrass = new Uint8Array(n);
      this.grassBaseLit = new Float32Array(n);
      this.grassBlades = new Float32Array(n);
      this.grassEdgeMask = new Uint8Array(n);
      this.meltNoise = new Float32Array(n);
      this.litterMask = new Uint8Array(n);
      this.litterCol = new Float32Array(n * 3);
      this.beams = new Float32Array(n);

      this.isWood = new Uint8Array(n);
      this.isTwigs = new Uint8Array(n);
      this.bareTendril = new Uint8Array(n);
      this.woodShade = new Float32Array(n);
      this.foliageBase = new Float32Array(n);
      this.foliageOrder = new Float32Array(n);
      this.leafLuma = new Float32Array(n);
      this.bayer = new Float32Array(n);

      const litterPal = [
        [0.94, 0.48, 0.14],
        [0.78, 0.26, 0.08],
        [0.98, 0.70, 0.22],
        [0.64, 0.30, 0.10],
      ];
      const rngLit = makeMulberry32(515);

      // Precompute 1D arrays per column x
      const hillTopCol = new Float32Array(this.gridW);
      const treeHCol = new Float32Array(this.gridW);
      const strandWaveCol = new Float32Array(this.gridW);
      const strandMaskCol = new Uint8Array(this.gridW);
      const shrubTopCol = new Float32Array(this.gridW);

      for (let gx = 0; gx < this.gridW; gx++) {
        const wx = this.xMin + gx;
        const domeY = 20.0 + 0.020 * ((wx - 74.0) * (wx - 74.0));

        // Asymmetric rolling hills on extended left & right horizons (0 at x=0 and x=135)
        const lFade = smoothstep((-wx - 5.0) / 28.0);
        const lWave = 0.62 + 0.38 * Math.sin(wx * 0.055 - 0.55) + 0.22 * Math.cos(wx * 0.11 + 1.1);
        const lNoise = fbm(NOISE_FOLIAGE, wx * 0.08, 12.0, 2) - 0.5;
        const lRidge = 78.0 - lFade * (19.0 * lWave + 5.0 * lNoise);

        const rFade = smoothstep((wx - 146.0) / 34.0);
        const rWave = 0.60 + 0.40 * Math.sin((wx - 140.0) * 0.052 + 0.3) + 0.20 * Math.cos(wx * 0.095 - 0.9);
        const rNoise = fbm(NOISE_FOLIAGE, wx * 0.08, 22.0, 2) - 0.5;
        const rRidge = 78.0 - rFade * (21.0 * rWave + 5.0 * rNoise);

        hillTopCol[gx] = Math.min(domeY, Math.min(lRidge, rRidge));
        treeHCol[gx] =
          4.8 +
          2.6 * sampleBilinear(NOISE_FOLIAGE, wx * 0.45, 3.0) +
          1.3 * Math.sin(wx * 0.22);

        const sw = sampleBilinear(NOISE_FOLIAGE, wx * 0.78, 7.0);
        strandWaveCol[gx] = sw;
        strandMaskCol[gx] =
          Math.sin(wx * 1.55 + sw * 4.5) > 0.32 || Math.cos(wx * 1.05 - sw * 3.0) > 0.62 ? 1 : 0;

        // Modest distant grove silhouettes way out on wide panoramas
        const shL = Math.exp(-(((wx + 68.0) / 8.5) ** 2)) * (9.0 + 3.0 * sw);
        const shR = Math.exp(-(((wx - 202.0) / 10.5) ** 2)) * (11.0 + 3.5 * sw);
        shrubTopCol[gx] = HORIZON_Y - Math.max(shL, shR);
      }

      for (let gy = 0; gy < this.gridH; gy++) {
        const wy = this.yMin + gy;
        const byMod = posMod(wy, 4);
        const skyV = clamp(wy / HORIZON_Y, 0.0, 1.0);
        const zDark = wy < 0 ? smoothstep(-wy / 44.0) * 0.12 : 0.0;
        const mistK = smoothstep((wy - 34.0) / 42.0);
        const reflY = clamp(HORIZON_Y - 1 - Math.round((wy - HORIZON_Y) * 1.15), 0, HORIZON_Y - 1);
        const reflK = 0.55 * (1.0 - smoothstep((wy - HORIZON_Y) / 14.0));
        const wDepth = clamp((wy - HORIZON_Y) / (SHORE_Y - HORIZON_Y), 0.0, 1.0);

        for (let gx = 0; gx < this.gridW; gx++) {
          const wx = this.xMin + gx;
          const idx = gy * this.gridW + gx;
          const bxMod = posMod(wx, 4);
          this.bayer[idx] = BAYER_4X4[byMod * 4 + bxMod];

          this.skyV[idx] = skyV;
          this.zenithDark[idx] = zDark;
          this.hillMistK[idx] = mistK;

          const glowD = Math.hypot((wx - 68.0) / 40.0, (wy - 48.0) / 30.0);
          this.horizonGlow[idx] = Math.max(0.0, 1.0 - glowD) ** 2;

          if (wy >= hillTopCol[gx] && wy < HORIZON_Y) {
            this.farHill[idx] = 1;
          }
          const th = treeHCol[gx];
          if (wy >= HORIZON_Y - th && wy < HORIZON_Y) {
            this.farTreeline[idx] = 1;
            if (wy <= HORIZON_Y - th + 1.8) this.farSnowCap[idx] = 1;
          }
          if (wy >= shrubTopCol[gx] && wy < HORIZON_Y && shrubTopCol[gx] < HORIZON_Y - 1.5) {
            this.shoreShrub[idx] = 1;
          }

          // Shoreline & cove curve (exact at x in [-24..168], gently curves far out)
          const cove =
            -4.5 * smoothstep((-wx - 24.0) / 55.0) - 5.5 * smoothstep((wx - 168.0) / 55.0);
          const shoreEdge =
            SHORE_Y +
            cove +
            1.3 * Math.sin(wx * 0.22) +
            1.2 * (sampleBilinear(NOISE_FOLIAGE, wx * 0.4, wy * 0.4) - 0.5);

          if (wy >= HORIZON_Y && wy < shoreEdge) {
            this.isWater[idx] = 1;
            this.waterDepth[idx] = wDepth;
            this.reflSrcY[idx] = reflY;
            this.reflK[idx] = reflK;
            const sdx = (wx - (41.0 + 4.0 * wDepth)) / (12.0 + 9.0 * wDepth);
            const sdy = (wy - 94.0) / 13.0;
            this.sunCore[idx] = Math.exp(-(sdx * sdx + sdy * sdy) * 1.7);
          }

          if (wy >= shoreEdge) {
            this.isGrass[idx] = 1;
            const sDist = wy - shoreEdge;
            if (sDist < 2.0) this.grassEdgeMask[idx] = 1;

            const dapple = fbm(NOISE_DAPPLE, wx * 0.14, wy * 0.26, 3);
            const diag = (wx - 46.0) / 38.0 + (wy - 128.0) / 18.0;
            // Smooth continuous canopy shadow matching lakeside.py across x=0 and x=135 with zero step jump
            const shadowL = Math.exp(-(((wx - 78.0) / 38.0) ** 2 + ((wy - 134.0) / 12.5) ** 2));
            const shadowR = 0.72 * Math.exp(-(((wx - 142.0) / 26.0) ** 2 + ((wy - 130.0) / 11.0) ** 2));
            const canopyShadow = Math.max(shadowL, shadowR);
            const diagFade = 1.0 - 0.55 * smoothstep((wx - 142.0) / 36.0) - 0.55 * smoothstep((-wx - 10.0) / 36.0);
            const shadeBias = 0.14 + 0.62 * canopyShadow + 0.24 * smoothstep(diag * 0.55) * Math.max(0.35, diagFade);
            this.grassBaseLit[idx] = smoothstep((dapple - shadeBias + 0.24) / 0.16);
            this.grassBlades[idx] = 0.86 + 0.24 * fbm(NOISE_FOLIAGE, wx * 0.7, wy * 0.25, 2);

            // Reeds / sedge accents along distant far left & far right banks
            const reedZone =
              (wx >= -52 && wx <= -38 && Math.sin(wx * 1.8) > 0.25) ||
              (wx >= 184 && wx <= 198 && Math.cos(wx * 1.7) > 0.25);
            if (reedZone && sDist < 1.8) {
              this.grassEdgeMask[idx] = 1;
              this.grassBaseLit[idx] *= 0.35;
            }

            this.meltNoise[idx] = fbm(NOISE_FOLIAGE, wx * 0.16, wy * 0.22, 2);
            const litNoise = sampleBilinear(NOISE_DAPPLE, wx * 0.9, wy * 0.9);
            const litDens = 0.08 + 0.18 * smoothstep((wy - SHORE_Y - 2.0) / 26.0);
            const lCol = litterPal[Math.floor(rngLit() * litterPal.length)];
            if (sDist > 1.8 && litNoise < litDens) {
              this.litterMask[idx] = 1;
              this.litterCol[idx * 3] = lCol[0];
              this.litterCol[idx * 3 + 1] = lCol[1];
              this.litterCol[idx * 3 + 2] = lCol[2];
            }
          }

          // Volumetric sunbeams matching lakeside.py
          const ang = Math.atan2(wy - 8.0, wx - 46.0);
          const ray1 = 0.5 + 0.5 * Math.sin(ang * 15.0 + 0.7);
          const ray2 = 0.5 + 0.5 * Math.sin(ang * 23.0 - 0.3);
          this.beams[idx] =
            smoothstep((ray1 * 0.65 + ray2 * 0.35 - 0.44) / 0.34) *
            smoothstep((wy - 16.0) / 18.0) *
            (1.0 - smoothstep((wy - 86.0) / 28.0)) *
            smoothstep((wx - 40.0) / 22.0) *
            (1.0 - smoothstep((wx - 96.0) / 24.0));

          // --- Extended Trunk, Forked Boughs, Both-Side Limbs & Curved Willow Foliage ---
          const flare = 14.5 * smoothstep((wy - 92.0) / 30.0);
          const heightTaper = 3.6 * smoothstep((78.0 - wy) / 76.0);
          const barkEdge = 2.1 * (fbm(NOISE_BARK, wx * 0.22, wy * 0.12, 2) - 0.5);
          const trunkLeft = 117.5 - flare * 0.36 + heightTaper + barkEdge;
          const trunkRight = 135.4 + flare * 0.38 - heightTaper * 0.45 + barkEdge;
          const trunkBot = 119.0 + 2.0 * Math.sin(wx * 0.4) + barkEdge;
          const forkShoulder = 32.0 + 6.5 * clamp((wx - 126.0) / 8.0, 0.0, 1.0);
          const isTrunk = wx >= trunkLeft && wx <= trunkRight && wy <= trunkBot && wy >= forkShoulder;

          // Center branch extension + upper crown bough + balanced left & right arching limbs
          const uMainL = clamp((118.0 - wx) / 118.0, 0.0, 1.0);
          const byMain =
            wx >= 0
              ? 52.0 - 30.0 * Math.sin(uMainL * 1.38) - 2.0 * uMainL
              : 20.54 + 0.28 * -wx;
          const brMain =
            wx >= 0
              ? 4.2 * (1.0 - 0.72 * uMainL)
              : Math.max(0.0, 1.18 * (1.0 - -wx / 16.0));
          const leftBranch = wx >= -14.0 && wx <= 126.0 && Math.abs(wy - byMain) <= brMain;

          const boughRCx = 128.0 + 0.12 * Math.max(0.0, 36.0 - wy) + 1.4 * Math.sin(wy * 0.11);
          const boughRHw = 3.2 * (1.0 - 0.48 * clamp((36.0 - wy) / 36.0, 0.0, 1.0));
          const crownBoughR = wy <= 37.0 && Math.abs(wx - boughRCx) <= boughRHw;

          const by2L = 36.0 - 28.0 * smoothstep((123.0 - wx) / 78.0) + 1.4 * Math.sin(wx * 0.09);
          const br2L = 2.8 * (1.0 - 0.60 * clamp((123.0 - wx) / 120.0, 0.0, 1.0));
          const upperBranchL = wx >= 28.0 && wx <= 126.0 && Math.abs(wy - by2L) <= br2L;

          const byDroopL = 16.0 + 18.0 * smoothstep((36.0 - wx) / 34.0) + 1.1 * Math.sin(wx * 0.15);
          const leftDroop = wx >= -14.0 && wx <= 38.0 && Math.abs(wy - byDroopL) <= (wx >= 0 ? 1.0 : Math.max(0.0, 1.0 * (1.0 - -wx / 16.0)));

          // Rich right-side limbs matching left canopy fullness (x=128..184)
          const byR1 = 44.0 - 11.0 * smoothstep((wx - 129.0) / 22.0) + 0.28 * Math.max(0, wx - 144.0) + 0.9 * Math.sin(wx * 0.14);
          const brR1 = 2.4 * (1.0 - 0.68 * clamp((wx - 129.0) / 50.0, 0.0, 1.0));
          const rightLimb1 = wx >= 129.0 && wx <= 179.0 && Math.abs(wy - byR1) <= brR1;

          const byR2 = 22.0 - 11.0 * smoothstep((wx - 128.0) / 24.0) + 0.24 * Math.max(0, wx - 148.0) + 0.9 * Math.sin(wx * 0.11);
          const brR2 = 2.0 * (1.0 - 0.68 * clamp((wx - 128.0) / 48.0, 0.0, 1.0));
          const rightLimb2 = wx >= 128.0 && wx <= 176.0 && Math.abs(wy - byR2) <= brR2;

          const byR3 = 14.0 - 10.0 * smoothstep((wx - 130.0) / 26.0) + 0.16 * Math.max(0, wx - 148.0);
          const brR3 = 1.4 * (1.0 - 0.65 * clamp((wx - 130.0) / 38.0, 0.0, 1.0));
          const rightLimb3 = wx >= 130.0 && wx <= 166.0 && Math.abs(wy - byR3) <= brR3;

          const isWood = isTrunk || leftBranch || crownBoughR || upperBranchL || leftDroop || rightLimb1 || rightLimb2 || rightLimb3;
          if (isWood) {
            this.isWood[idx] = 1;
            const bark = fbm(NOISE_BARK, wx * 0.55, wy * 0.14, 3);
            const barkLight = smoothstep((122.0 - wx) / 10.0) * 0.38;
            this.woodShade[idx] = clamp(bark * 0.65 + barkLight, 0.0, 1.0);
          }

          // Twigs near extended limbs on both sides
          const twigWave = fbm(NOISE_BARK, wx * 0.62, wy * 0.48, 2);
          const nearRightLimb =
            (wx >= 128.0 && wx <= 182.0 && Math.abs(wy - byR1) <= brR1 + 6.0) ||
            (wx >= 128.0 && wx <= 178.0 && Math.abs(wy - byR2) <= brR2 + 5.5) ||
            (wx >= 130.0 && wx <= 168.0 && Math.abs(wy - byR3) <= brR3 + 4.5);
          const nearLeftLimb =
            (wx >= -18.0 && wx <= 126.0 && Math.abs(wy - byMain) <= brMain + 6.5) ||
            (wx >= -16.0 && wx <= 40.0 && Math.abs(wy - byDroopL) <= 5.0);
          if ((nearRightLimb || nearLeftLimb) && wy >= -12 && twigWave > 0.65 && !isWood) {
            this.isTwigs[idx] = 1;
          }

          // Willow Canopy & Curved Hanging Vines on BOTH sides of the tree
          const canopyNoise = fbm(NOISE_FOLIAGE, wx * 0.15, wy * 0.15, 3);
          const fineLeaf = fbm(NOISE_DAPPLE, wx * 0.48, wy * 0.30, 2);
          const airNoise = fbm(NOISE_FOLIAGE, wx * 0.09 + 4.2, wy * 0.11 + 1.7, 3);
          let inCanopy = false;
          let vineMask = false;
          let bareTendril = false;

          if (wx < 0.5) {
            const leftFade = smoothstep(-wx / 29.0);
            const capLim = 57.0 * (1.0 - 0.84 * leftFade) - 18.0 * smoothstep((-wx - 17.0) / 14.0);
            const topArch = wy >= -34.0 + 22.0 * leftFade;
            const nearLeftBranch = Math.abs(wy - byMain) <= brMain + 10.5 || Math.abs(wy - byDroopL) <= 8.0;
            const airKeepL = nearLeftBranch ? airNoise > 0.24 : airNoise > 0.44;
            inCanopy = wx >= -34.0 && topArch && wy <= capLim + 9.0 * canopyNoise && airKeepL;

            const vStart = 24.0 + 4.0 * Math.sin(wx * 0.14) - 4.0 * leftFade;
            const dropL = Math.max(0.0, wy - vStart);
            const swayL = -2.8 * smoothstep(dropL / 28.0) + 1.4 * Math.sin(dropL * 0.15 + wx * 0.21);
            const curvyX = wx - swayL;
            const sw = sampleBilinear(NOISE_FOLIAGE, curvyX * 0.78, wy * 0.04 + 7.0);
            const sc = Math.sin(curvyX * 1.45 + sw * 4.5) > 0.38 || Math.cos(curvyX * 0.98 - sw * 3.0) > 0.66;
            const lenVar = 0.62 + 0.38 * Math.sin(curvyX * 0.43 + sw * 3.1);
            const vLen = (24.0 + 44.0 * sw) * lenVar * Math.max(0.0, 1.0 - -wx / 26.0);
            const inVine = sc && wy >= vStart && wy <= vStart + vLen && wx >= -26.0;
            vineMask = inVine && fineLeaf > 0.34;
            bareTendril =
              Math.sin(curvyX * 1.32 + sw * 4.8) > 0.76 &&
              wy >= vStart &&
              wy <= vStart + vLen * 0.88 &&
              wx >= -26.0;
          } else if (wx >= 122.0) {
            // Right side of trunk (x=122..186) matches lakeside.py right_drape cleanly and fans outward with lush leaves
            const rightDrapeIn = 24.0 * smoothstep((wx - 122.0) / 14.0);
            const rFade = smoothstep((wx - 144.0) / 40.0);
            const capLimR = (28.0 + rightDrapeIn + 10.0 * canopyNoise) * (1.0 - 0.85 * rFade) - 16.0 * smoothstep((wx - 168.0) / 16.0);
            const topArchR = wy >= -34.0 + 22.0 * rFade;
            const nearRightBranch =
              Math.abs(wy - byR1) <= brR1 + 10.5 ||
              Math.abs(wy - byR2) <= brR2 + 9.5 ||
              Math.abs(wy - byR3) <= brR3 + 8.0 ||
              Math.abs(wx - boughRCx) <= 11.0;
            const airKeepR = nearRightBranch ? airNoise > 0.24 : airNoise > 0.44;
            inCanopy = wx <= 186.0 && topArchR && wy <= capLimR && airKeepR;

            const vStartR = 26.0 + 0.16 * Math.max(0, wx - 126.0);
            const dropR = Math.max(0.0, wy - vStartR);
            const swayR = 2.4 * smoothstep(dropR / 24.0) + 1.1 * Math.sin(dropR * 0.17 - wx * 0.24);
            const curvyX = wx - swayR;
            const sw = sampleBilinear(NOISE_FOLIAGE, curvyX * 0.78, wy * 0.04 + 7.0);
            const sc = Math.sin(curvyX * 1.45 + sw * 4.5) > 0.38 || Math.cos(curvyX * 0.98 - sw * 3.0) > 0.66;
            const lenVar = 0.62 + 0.38 * Math.sin(curvyX * 0.43 + sw * 3.1);
            const rEnv = Math.max(0.0, 1.0 - Math.max(0, wx - 144.0) / 38.0);
            const vLenR = (18.0 + 30.0 * sw) * lenVar * rEnv;
            const inVineR = sc && wy >= vStartR && wy <= vStartR + vLenR && wx >= 126.0 && wx <= 180.0;
            vineMask = inVineR && fineLeaf > 0.34;
            bareTendril =
              Math.sin(curvyX * 1.32 + sw * 4.8) > 0.76 &&
              wy >= vStartR &&
              wy <= vStartR + vLenR * 0.88 &&
              wx >= 126.0 &&
              wx <= 178.0;
          } else {
            // Center fallback geometry (x in [0..122)) rendered when video buffers or portrait top (y < 0)
            const hole1 = Math.hypot((wx - 27.0) / 8.5, (wy - 16.0) / 7.5);
            const hole2 = Math.hypot((wx - 14.0) / 6.5, (wy - 25.0) / 5.5);
            const inSkyHole = hole1 < 0.85 + 0.25 * canopyNoise || hole2 < 0.80 + 0.22 * canopyNoise;
            const leftFactor = Math.max(0.0, 1.0 - wx / 50.0);
            const capLimC = wx < 52.0 ? Math.max(byMain + 4.5, 26.0 + 31.0 * (leftFactor ** 1.08)) : byMain + 5.0;
            const archClear = wx >= 50.0 && wx <= 116.0 && wy >= byMain + 1.5;
            const crownTop = wy < 1.0 ? -34.0 + 0.0028 * ((wx - 72.0) ** 2) - 8.0 * canopyNoise : -100.0;
            const nearCenterWood =
              Math.abs(wy - byMain) <= brMain + 11.0 ||
              Math.abs(wy - by2L) <= br2L + 10.5 ||
              Math.abs(wy - byDroopL) <= 8.0;
            const airKeepC = nearCenterWood ? airNoise > 0.24 : airNoise > 0.44;
            inCanopy = wy >= crownTop && wy <= capLimC + 9.0 * canopyNoise && !inSkyHole && !archClear && airKeepC;

            const vStartC = wx < 50.0 ? 24.0 + 4.0 * Math.sin(wx * 0.14) : byMain + 1.0;
            const dropC = Math.max(0.0, wy - vStartC);
            const swayC = wx < 54.0 ? -2.8 * smoothstep(dropC / 28.0) + 1.4 * Math.sin(dropC * 0.15 + wx * 0.21) : 1.6 * smoothstep(dropC / 20.0) + 0.9 * Math.sin(dropC * 0.19 - wx * 0.28);
            const curvyX = wx - swayC;
            const sw = sampleBilinear(NOISE_FOLIAGE, curvyX * 0.78, wy * 0.04 + 7.0);
            const sc = Math.sin(curvyX * 1.45 + sw * 4.5) > 0.38 || Math.cos(curvyX * 0.98 - sw * 3.0) > 0.66;
            const lenVar = 0.62 + 0.38 * Math.sin(curvyX * 0.43 + sw * 3.1);
            const vLenC = wx < 50.0 ? (24.0 + 44.0 * sw * Math.max(0.0, 1.0 - wx / 56.0)) * lenVar : (9.0 + 16.0 * sw) * lenVar;
            const swingClear = wx >= 58.0 && wx <= 104.0 && wy > vStartC + 12.0;
            vineMask = sc && wy >= vStartC && wy <= vStartC + vLenC && !swingClear && fineLeaf > 0.34;
            bareTendril = Math.sin(curvyX * 1.32 + sw * 4.8) > 0.76 && wy >= vStartC && wy <= vStartC + vLenC * 0.88 && !swingClear;
          }

          if (bareTendril) this.bareTendril[idx] = 1;
          const baseDens = inCanopy ? clamp(canopyNoise * 0.72 + fineLeaf * 0.35 + 0.08, 0.0, 1.0) : 0.0;
          this.foliageBase[idx] = vineMask ? Math.max(baseDens, 0.85) : baseDens;
          this.foliageOrder[idx] = sampleBilinear(NOISE_DAPPLE, wx * 0.55, wy * 0.55);

          const leafLight = fbm(NOISE_DAPPLE, wx * 0.25, wy * 0.25, 2);
          const sunSide =
            smoothstep((65.0 - wx) / 48.0) * 0.45 + smoothstep((45.0 - wy) / 35.0) * 0.25;
          this.leafLuma[idx] = clamp(leafLight * 0.55 + fineLeaf * 0.28 + sunSide - 0.08, 0.0, 1.0);
        }
      }
    }

    _buildParticles() {
      const rng = makeMulberry32(777);

      // Extended lake sparkles (exclude interior center box)
      const waterIndices = [];
      for (let i = 0; i < this.nCells; i++) {
        if (!this.isWater[i]) continue;
        const gy = Math.floor(i / this.gridW);
        const gx = i - gy * this.gridW;
        const wx = this.xMin + gx;
        const wy = this.yMin + gy;
        if (this._insideCenterSkipped(wx, wy)) continue;
        waterIndices.push(i);
      }
      const spTarget = Math.min(waterIndices.length, Math.max(80, Math.round(waterIndices.length * 0.11)));
      this.spIndices = new Int32Array(spTarget);
      this.spPhase = new Float32Array(spTarget);
      this.spFreq = new Float32Array(spTarget);
      this.spThresh = new Float32Array(spTarget);
      for (let k = 0; k < spTarget; k++) {
        const pick = waterIndices[Math.floor(rng() * waterIndices.length)];
        this.spIndices[k] = pick;
        this.spPhase[k] = rng() * Math.PI * 2.0;
        this.spFreq[k] = 2.2 + rng() * 4.2;
        this.spThresh[k] = 0.14 + rng() * 0.58;
      }

      // Falling leaves across extended width
      const areaScale = Math.max(1.0, (this.gridW * this.gridH) / (BASE_W * BASE_H));
      const nLeaves = Math.round(70 * areaScale);
      this.nLeaves = nLeaves;
      this.leafX0 = new Float32Array(nLeaves);
      this.leafY0 = new Float32Array(nLeaves);
      this.leafY1 = new Float32Array(nLeaves);
      this.leafSpeed = new Float32Array(nLeaves);
      this.leafPhase = new Float32Array(nLeaves);
      this.leafAmp = new Float32Array(nLeaves);
      this.leafFreq = new Float32Array(nLeaves);
      this.leafDrift = new Float32Array(nLeaves);
      this.leafSlot = new Float32Array(nLeaves);
      this.leafColIdx = new Uint8Array(nLeaves);
      this.autumnCols = [
        [0.95, 0.50, 0.14],
        [0.86, 0.34, 0.10],
        [0.98, 0.74, 0.24],
        [0.72, 0.20, 0.08],
      ];
      for (let i = 0; i < nLeaves; i++) {
        // Place predominantly in extended willow / shoreline areas
        this.leafX0[i] = this.xMin + rng() * this.gridW;
        this.leafY0[i] = this.yMin + 4.0 + rng() * 38.0;
        this.leafY1[i] = this.yMin + this.gridH * (0.76 + rng() * 0.22);
        this.leafSpeed[i] = 14.0 + rng() * 9.0;
        this.leafPhase[i] = rng() * Math.PI * 2.0;
        this.leafAmp[i] = 2.5 + rng() * 4.0;
        this.leafFreq[i] = 1.8 + rng() * 1.8;
        this.leafDrift[i] = -7.0 + rng() * 8.5;
        this.leafSlot[i] = rng();
        this.leafColIdx[i] = Math.floor(rng() * 4);
      }

      // Snowflakes across extended viewport
      const nFlakes = Math.round(120 * areaScale);
      this.nFlakes = nFlakes;
      this.snowX0 = new Float32Array(nFlakes);
      this.snowY0 = new Float32Array(nFlakes);
      this.snowSpeed = new Float32Array(nFlakes);
      this.snowPhase = new Float32Array(nFlakes);
      this.snowAmp = new Float32Array(nFlakes);
      this.snowSlot = new Float32Array(nFlakes);
      for (let i = 0; i < nFlakes; i++) {
        this.snowX0[i] = rng() * this.gridW;
        this.snowY0[i] = rng() * this.gridH;
        this.snowSpeed[i] = 15.0 + rng() * 12.0;
        this.snowPhase[i] = rng() * Math.PI * 2.0;
        this.snowAmp[i] = 1.5 + rng() * 2.7;
        this.snowSlot[i] = rng();
      }
    }

    renderToImageData(tSec, mainData, hazeData, bloomData, skipCenter = true) {
      const { w, phase } = seasonState(tSec);
      const leafage =
        phase < 1.05
          ? 1.0
          : phase < 2.05
          ? 1.0 - smoothstep((phase - 1.05) / 0.95)
          : phase < 3.05
          ? 0.0
          : smoothstep((phase - 3.05) / 0.85);

      const fallAmt = cyclicWindow(phase, 0.95, 1.35, 1.80, 2.15);
      const litterAmt = cyclicWindow(phase, 1.15, 1.65, 2.05, 2.40);
      const snowFall = cyclicWindow(phase, 1.90, 2.25, 2.75, 3.05);
      const snowGround = cyclicWindow(phase, 1.95, 2.30, 2.80, 3.30);
      const sunStrength = 1.0 - 0.85 * w[2];

      const skyTop = blendSeason(w, COL_SKY_TOP, [0, 0, 0]);
      const skyMid = blendSeason(w, COL_SKY_MID, [0, 0, 0]);
      const hillCol = blendSeason(w, COL_HILL, [0, 0, 0]);
      const farCol = blendSeason(w, COL_FAR_TREE, [0, 0, 0]);
      const waterFar = blendSeason(w, COL_WATER_FAR, [0, 0, 0]);
      const waterNear = blendSeason(w, COL_WATER_NEAR, [0, 0, 0]);
      const grassSun = blendSeason(w, COL_GRASS_SUN, [0, 0, 0]);
      const grassShade = blendSeason(w, COL_GRASS_SHADE, [0, 0, 0]);
      const leafDark = blendSeason(w, COL_LEAF_DARK, [0, 0, 0]);
      const leafMid = blendSeason(w, COL_LEAF_MID, [0, 0, 0]);
      const leafBright = blendSeason(w, COL_LEAF_BRIGHT, [0, 0, 0]);
      const beamCol = blendSeason(w, COL_BEAM, [0, 0, 0]);
      const sunTint = blendSeason(w, COL_SUN_TINT, [0, 0, 0]);

      const gw = this.gridW;
      const gh = this.gridH;
      const rgb = this.rgb;

      // 1. Render Sky, Hills, Horizon Glow, Far Treeline, Distant Shrubs (needed for water reflections too)
      const reflTopRow = -this.yMin;
      const reflBotRow = HORIZON_Y - this.yMin;
      const skyRowEnd = Math.min(gh, Math.max(0, reflBotRow));

      for (let gy = 0; gy < gh; gy++) {
        const wy = this.yMin + gy;
        for (let gx = 0; gx < gw; gx++) {
          const wx = this.xMin + gx;
          // Skip interior area hidden behind <video> EXCEPT rows [0..76] if any vertical reflection needs them
          const skipPixel = skipCenter && this._insideCenterSkipped(wx, wy) && (wy < 0 || wy >= HORIZON_Y);
          if (skipPixel) continue;

          const i = gy * gw + gx;
          const o = i * 3;

          // Sky + zenith gradient
          const sv = this.skyV[i];
          const zd = this.zenithDark[i];
          let r = (skyTop[0] * (1.0 - sv) + skyMid[0] * sv) * (1.0 - zd);
          let g = (skyTop[1] * (1.0 - sv) + skyMid[1] * sv) * (1.0 - zd);
          let b = (skyTop[2] * (1.0 - sv) + skyMid[2] * sv) * (1.0 - zd);

          if (this.farHill[i]) {
            const mk = 0.44 * this.hillMistK[i];
            r = hillCol[0] * (1.0 - mk) + skyMid[0] * mk;
            g = hillCol[1] * (1.0 - mk) + skyMid[1] * mk;
            b = hillCol[2] * (1.0 - mk) + skyMid[2] * mk;
          }

          const hg = this.horizonGlow[i] * sunStrength;
          r += hg * 0.09;
          g += hg * 0.11;
          b += hg * 0.08;

          if (this.farTreeline[i]) {
            r = farCol[0];
            g = farCol[1];
            b = farCol[2];
            if (snowGround > 0.05 && this.farSnowCap[i]) {
              const sk = 0.88 * snowGround;
              r = r * (1.0 - sk) + 0.92 * sk;
              g = g * (1.0 - sk) + 0.96 * sk;
              b = b * (1.0 - sk) + 1.00 * sk;
            }
          }

          if (this.shoreShrub[i]) {
            const shK = 0.28;
            r = (leafMid[0] * shK + farCol[0] * (1.0 - shK)) * 0.82 + skyMid[0] * 0.18;
            g = (leafMid[1] * shK + farCol[1] * (1.0 - shK)) * 0.82 + skyMid[1] * 0.18;
            b = (leafMid[2] * shK + farCol[2] * (1.0 - shK)) * 0.82 + skyMid[2] * 0.18;
            if (snowGround > 0.1 && wy < HORIZON_Y - 5) {
              const sk = 0.65 * snowGround;
              r = r * (1.0 - sk) + 0.92 * sk;
              g = g * (1.0 - sk) + 0.96 * sk;
              b = b * (1.0 - sk) + 1.00 * sk;
            }
          }

          rgb[o] = r;
          rgb[o + 1] = g;
          rgb[o + 2] = b;
        }
      }

      // 2. Water reflections + Ripples + Foreground Grass + Snow + Trees (with gentle wind sway)
      const swayShift = Math.round(1.1 * Math.sin(tSec * 1.15));
      for (let gy = 0; gy < gh; gy++) {
        const wy = this.yMin + gy;
        const wobble = Math.round(1.3 * Math.sin(wy * 0.85 + tSec * 2.1));
        const swayDepth = clamp((wy - 14.0) / 56.0, 0.0, 1.0);
        const gxShift = swayDepth > 0.32 ? swayShift : 0;

        for (let gx = 0; gx < gw; gx++) {
          const wx = this.xMin + gx;
          if (skipCenter && this._insideCenterSkipped(wx, wy)) continue;

          const i = gy * gw + gx;
          const o = i * 3;
          let r = rgb[o];
          let g = rgb[o + 1];
          let b = rgb[o + 2];

          if (this.isWater[i]) {
            const wd = this.waterDepth[i];
            let wr = waterFar[0] * (1.0 - wd) + waterNear[0] * wd;
            let wg = waterFar[1] * (1.0 - wd) + waterNear[1] * wd;
            let wb = waterFar[2] * (1.0 - wd) + waterNear[2] * wd;

            const rGy = clamp(this.reflSrcY[i] - this.yMin, 0, Math.max(0, skyRowEnd - 1));
            const rGx = clamp(gx + wobble, 0, gw - 1);
            const ri = (rGy * gw + rGx) * 3;
            const rk = this.reflK[i];
            wr = wr * (1.0 - rk) + rgb[ri] * 0.85 * rk;
            wg = wg * (1.0 - rk) + rgb[ri + 1] * 0.85 * rk;
            wb = wb * (1.0 - rk) + rgb[ri + 2] * 0.85 * rk;

            const r1 = sampleBilinear(NOISE_WATER, wx * 0.24 + tSec * 0.35, wy * 1.45);
            const r2 = sampleBilinear(NOISE_WATER, wx * 0.42 - tSec * 0.25, wy * 2.1 + 5.0);
            const rip = 0.65 * r1 + 0.35 * r2;
            const ripMul = 0.84 + 0.30 * rip;
            wr *= ripMul;
            wg *= ripMul;
            wb *= ripMul;

            const glint = (smoothstep((rip - 0.40) / 0.34) * 0.58 + 0.36) * this.sunCore[i] * sunStrength;
            r = Math.min(1.0, wr + glint * sunTint[0]);
            g = Math.min(1.0, wg + glint * sunTint[1]);
            b = Math.min(1.0, wb + glint * sunTint[2]);
          } else if (this.isGrass[i]) {
            const lg = this.grassBaseLit[i];
            const gb = this.grassBlades[i] * (this.grassEdgeMask[i] ? 0.68 : 1.0);
            let gr = (grassSun[0] * lg + grassShade[0] * (1.0 - lg)) * gb;
            let gg = (grassSun[1] * lg + grassShade[1] * (1.0 - lg)) * gb;
            let gbl = (grassSun[2] * lg + grassShade[2] * (1.0 - lg)) * gb;

            if (litterAmt > 0.02 && this.litterMask[i]) {
              const lk = litterAmt * 0.85;
              gr = gr * (1.0 - lk) + this.litterCol[o] * lk;
              gg = gg * (1.0 - lk) + this.litterCol[o + 1] * lk;
              gbl = gbl * (1.0 - lk) + this.litterCol[o + 2] * lk;
            }
            if (snowGround > 0.02) {
              const sm = smoothstep((snowGround - (1.0 - this.meltNoise[i]) * 0.45) / 0.28);
              const sSh = clamp(1.0 - 0.20 * (1.0 - lg), 0.0, 1.0);
              const sr = 0.62 * (1.0 - sSh) + 0.96 * sSh;
              const sg = 0.71 * (1.0 - sSh) + 0.98 * sSh;
              const sb = 0.83 * (1.0 - sSh) + 1.00 * sSh;
              gr = gr * (1.0 - sm) + sr * sm;
              gg = gg * (1.0 - sm) + sg * sm;
              gbl = gbl * (1.0 - sm) + sb * sm;
            }
            r = clamp(gr, 0.0, 1.0);
            g = clamp(gg, 0.0, 1.0);
            b = clamp(gbl, 0.0, 1.0);
          }

          // Beams
          const bm = this.beams[i];
          if (bm > 0.001) {
            r = Math.min(1.0, r + bm * beamCol[0]);
            g = Math.min(1.0, g + bm * beamCol[1]);
            b = Math.min(1.0, b + bm * beamCol[2]);
          }

          // Wood & Twigs
          const fSrcGx = clamp(gx - gxShift, 0, gw - 1);
          const fi = gy * gw + fSrcGx;
          if (this.isWood[i]) {
            const ws = this.woodShade[i];
            r = 0.14 * (1.0 - ws) + 0.34 * ws;
            g = 0.09 * (1.0 - ws) + 0.24 * ws;
            b = 0.06 * (1.0 - ws) + 0.16 * ws;
          } else if (leafage < 0.75) {
            const tVis = 1.0 - leafage;
            if (this.isTwigs[i]) {
              const k = 0.75 * tVis;
              r = r * (1.0 - k) + 0.18 * k;
              g = g * (1.0 - k) + 0.13 * k;
              b = b * (1.0 - k) + 0.09 * k;
            } else if (this.bareTendril[fi]) {
              const k = 0.70 * tVis;
              r = r * (1.0 - k) + 0.36 * k;
              g = g * (1.0 - k) + 0.34 * k;
              b = b * (1.0 - k) + 0.24 * k;
            }
          }

          // Canopy foliage with matching wind sway + sunlit shimmer
          if (leafage > 0.02 && this.foliageBase[fi] > 0.0) {
            if (this.foliageOrder[i] < 0.15 + 0.85 * leafage) {
              const fa = this.foliageBase[fi] * (0.35 + 0.65 * leafage);
              if (fa > 0.18) {
                let a = smoothstep((fa - 0.18) / 0.32);
                if (this.isWood[i]) a *= 0.62;
                const windShimmer = 0.06 * sunStrength * Math.sin(tSec * 1.55 + wy * 0.10 + wx * 0.07);
                const ll = clamp(this.leafLuma[i] + windShimmer, 0.0, 1.0);
                const t1 = smoothstep(ll / 0.52);
                const t2 = smoothstep((ll - 0.48) / 0.44);
                let lr = leafDark[0] * (1.0 - t1) + leafMid[0] * t1;
                let lg = leafDark[1] * (1.0 - t1) + leafMid[1] * t1;
                let lb = leafDark[2] * (1.0 - t1) + leafMid[2] * t1;
                lr = lr * (1.0 - t2) + leafBright[0] * t2;
                lg = lg * (1.0 - t2) + leafBright[1] * t2;
                lb = lb * (1.0 - t2) + leafBright[2] * t2;
                r = r * (1.0 - a) + lr * a;
                g = g * (1.0 - a) + lg * a;
                b = b * (1.0 - a) + lb * a;
              }
            }
          }

          // Upper-left canopy sun burst glow continuity across x=0 and y=0 seams
          if (wx < 56 && wy < 50) {
            const b1 = Math.exp(-(((wx - 27.0) / 9.5) ** 2 + ((wy - 16.0) / 8.0) ** 2));
            const b2 = Math.exp(-(((wx - 14.0) / 7.0) ** 2 + ((wy - 25.0) / 6.0) ** 2));
            const bk = (b1 * 0.32 + b2 * 0.24) * sunStrength;
            if (bk > 0.002) {
              r += bk * (skyMid[0] * 0.85 + 0.15);
              g += bk * (skyMid[1] * 0.85 + 0.15);
              b += bk * (skyMid[2] * 0.85 + 0.10);
            }
          }

          rgb[o] = clamp(r, 0.0, 1.0);
          rgb[o + 1] = clamp(g, 0.0, 1.0);
          rgb[o + 2] = clamp(b, 0.0, 1.0);
        }
      }

      // 3. Water sparkles
      const spStrength = 0.94 * (0.14 + 0.86 * sunStrength);
      if (spStrength > 0.04) {
        for (let k = 0; k < this.spIndices.length; k++) {
          const wave = Math.sin(tSec * this.spFreq[k] + this.spPhase[k]);
          const cutoff = this.spThresh[k] + (1.0 - spStrength) * 0.90;
          if (wave > cutoff) {
            const idx = this.spIndices[k];
            const intens = clamp((wave - cutoff) / 0.35, 0.0, 1.0) * spStrength * 0.90;
            const o = idx * 3;
            rgb[o] = Math.min(1.0, rgb[o] + intens * sunTint[0]);
            rgb[o + 1] = Math.min(1.0, rgb[o + 1] + intens * sunTint[1]);
            rgb[o + 2] = Math.min(1.0, rgb[o + 2] + intens * sunTint[2]);
          }
        }
      }

      // 4. Falling leaves or Snowflakes
      if (snowFall > 0.25) {
        for (let k = 0; k < this.nFlakes; k++) {
          if (this.snowSlot[k] >= snowFall) continue;
          const gy = Math.floor(posMod(this.snowY0[k] + tSec * this.snowSpeed[k], gh));
          const gx = Math.floor(
            posMod(
              this.snowX0[k] + this.snowAmp[k] * Math.sin(tSec * 1.6 + this.snowPhase[k]) - tSec * 2.5,
              gw
            )
          );
          const wx = this.xMin + gx;
          const wy = this.yMin + gy;
          if (skipCenter && this._insideCenterSkipped(wx, wy)) continue;
          const o = (gy * gw + gx) * 3;
          rgb[o] = rgb[o] * 0.18 + 0.95 * 0.82;
          rgb[o + 1] = rgb[o + 1] * 0.18 + 0.98 * 0.82;
          rgb[o + 2] = rgb[o + 2] * 0.18 + 1.00 * 0.82;
        }
      } else {
        const rate = Math.max(0.08, fallAmt);
        const wSpring = w[3];
        for (let k = 0; k < this.nLeaves; k++) {
          if (this.leafSlot[k] >= rate) continue;
          const dur = (this.leafY1[k] - this.leafY0[k]) / this.leafSpeed[k];
          const cycle = dur + 1.4;
          const lt = posMod(tSec + this.leafSlot[k] * 9.7, cycle);
          if (lt >= dur) continue;
          const prog = lt / dur;
          const wy = Math.round(this.leafY0[k] + (this.leafY1[k] - this.leafY0[k]) * prog);
          const sway = this.leafAmp[k] * Math.sin(lt * this.leafFreq[k] + this.leafPhase[k]);
          const wx = Math.round(this.leafX0[k] + sway + this.leafDrift[k] * prog);
          if (wx < this.xMin || wx >= this.xMax || wy < this.yMin || wy >= this.yMax) continue;
          if (skipCenter && this._insideCenterSkipped(wx, wy)) continue;
          const gx = wx - this.xMin;
          const gy = wy - this.yMin;
          const o = (gy * gw + gx) * 3;
          const lc = this.autumnCols[this.leafColIdx[k]];
          if (wSpring > 0.3) {
            rgb[o] = lc[0] * (1.0 - wSpring) + 0.58 * wSpring;
            rgb[o + 1] = lc[1] * (1.0 - wSpring) + 0.86 * wSpring;
            rgb[o + 2] = lc[2] * (1.0 - wSpring) + 0.28 * wSpring;
          } else {
            rgb[o] = lc[0];
            rgb[o + 1] = lc[1];
            rgb[o + 2] = lc[2];
          }
        }
      }

      // 5. Bayer dither -> Palette LUT -> Stamp 5x5 dot kernels into ImageData Uint32 view
      const out32 = new Uint32Array(mainData.data.buffer);
      const idxBuf = this.idxBuf;
      const pixW = this.pixW;

      for (let gy = 0; gy < gh; gy++) {
        const wy = this.yMin + gy;
        const basePy = gy * CELL_SIZE;
        for (let gx = 0; gx < gw; gx++) {
          const wx = this.xMin + gx;
          if (skipCenter && this._insideCenterSkipped(wx, wy)) continue;

          const i = gy * gw + gx;
          const o = i * 3;
          const d = (this.bayer[i] - 0.5) * 0.062;
          const dr = clamp(rgb[o] + d, 0.0, 1.0);
          const dg = clamp(rgb[o + 1] + d, 0.0, 1.0);
          const db = clamp(rgb[o + 2] + d, 0.0, 1.0);

          const qr = clamp(Math.round(dr * 31.0), 0, 31);
          const qg = clamp(Math.round(dg * 31.0), 0, 31);
          const qb = clamp(Math.round(db * 31.0), 0, 31);
          const pIdx = LUT[(qr << 10) | (qg << 5) | qb];
          idxBuf[i] = pIdx;

          const dotBase = pIdx * 25;
          const basePx = gx * CELL_SIZE;
          for (let dy = 0; dy < 5; dy++) {
            const rowOff = (basePy + dy) * pixW + basePx;
            const kOff = dotBase + dy * 5;
            out32[rowOff] = PALETTE_DOT_U32[kOff];
            out32[rowOff + 1] = PALETTE_DOT_U32[kOff + 1];
            out32[rowOff + 2] = PALETTE_DOT_U32[kOff + 2];
            out32[rowOff + 3] = PALETTE_DOT_U32[kOff + 3];
            out32[rowOff + 4] = PALETTE_DOT_U32[kOff + 4];
          }
        }
      }

      // 6. Optional half-res soft haze & bloom matching DotMatrixRenderer
      if (hazeData && bloomData) {
        const hw = this.halfW;
        const hh = this.halfH;
        const halfBuf = this.halfBuf;
        const shineBuf = this.shineBuf;
        for (let hy = 0; hy < hh; hy++) {
          const gy = hy * 2;
          for (let hx = 0; hx < hw; hx++) {
            const gx = hx * 2;
            const i00 = idxBuf[gy * gw + gx] * 3;
            const i01 = idxBuf[gy * gw + gx + 1] * 3;
            const i10 = idxBuf[(gy + 1) * gw + gx] * 3;
            const i11 = idxBuf[(gy + 1) * gw + gx + 1] * 3;
            const ho = (hy * hw + hx) * 3;
            const pr = 0.25 * (PALETTE_F32[i00] + PALETTE_F32[i01] + PALETTE_F32[i10] + PALETTE_F32[i11]);
            const pg = 0.25 * (PALETTE_F32[i00 + 1] + PALETTE_F32[i01 + 1] + PALETTE_F32[i10 + 1] + PALETTE_F32[i11 + 1]);
            const pb = 0.25 * (PALETTE_F32[i00 + 2] + PALETTE_F32[i01 + 2] + PALETTE_F32[i10 + 2] + PALETTE_F32[i11 + 2]);
            halfBuf[ho] = pr;
            halfBuf[ho + 1] = pg;
            halfBuf[ho + 2] = pb;
            shineBuf[ho] = Math.max(0.0, pr - 0.74) * 1.65;
            shineBuf[ho + 1] = Math.max(0.0, pg - 0.74) * 1.65;
            shineBuf[ho + 2] = Math.max(0.0, pb - 0.74) * 1.65;
          }
        }

        boxBlur3(halfBuf, hw, hh, this.hazeBuf);
        boxBlur3(shineBuf, hw, hh, this.bloomBuf1);
        boxBlur3(this.bloomBuf1, hw, hh, this.bloomBuf2);

        const hOut = hazeData.data;
        const bOut = bloomData.data;
        const nH = hw * hh;
        for (let k = 0; k < nH; k++) {
          const ko = k * 3;
          const po = k * 4;
          hOut[po] = clamp(Math.round(this.hazeBuf[ko] * 255.0), 0, 255);
          hOut[po + 1] = clamp(Math.round(this.hazeBuf[ko + 1] * 255.0), 0, 255);
          hOut[po + 2] = clamp(Math.round(this.hazeBuf[ko + 2] * 255.0), 0, 255);
          hOut[po + 3] = 255;

          const br = this.bloomBuf1[ko] * 0.50 + this.bloomBuf2[ko] * 0.42;
          const bg = this.bloomBuf1[ko + 1] * 0.50 + this.bloomBuf2[ko + 1] * 0.42;
          const bb = this.bloomBuf1[ko + 2] * 0.50 + this.bloomBuf2[ko + 2] * 0.42;
          bOut[po] = clamp(Math.round(br * 255.0), 0, 255);
          bOut[po + 1] = clamp(Math.round(bg * 255.0), 0, 255);
          bOut[po + 2] = clamp(Math.round(bb * 255.0), 0, 255);
          bOut[po + 3] = 255;
        }
      }
    }
  }

  function computeLayout(vw, vh) {
    const centerAspect = (BASE_W * CELL_SIZE) / (BASE_H * CELL_SIZE);
    const vpAspect = vw / Math.max(1, vh);
    let scale, leftCols, rightCols, topRows, bottomRows;
    if (vpAspect >= centerAspect) {
      scale = vh / (BASE_H * CELL_SIZE);
      const cellPx = CELL_SIZE * scale;
      const sidePx = Math.max(0, (vw - BASE_W * cellPx) * 0.5);
      leftCols = Math.ceil(sidePx / cellPx) + 1;
      rightCols = leftCols;
      topRows = 0;
      bottomRows = 0;
    } else {
      scale = vw / (BASE_W * CELL_SIZE);
      const cellPx = CELL_SIZE * scale;
      const vertPx = Math.max(0, (vh - BASE_H * cellPx) * 0.5);
      leftCols = 0;
      rightCols = 0;
      topRows = Math.ceil(vertPx / cellPx) + 1;
      bottomRows = topRows;
    }
    return {
      scale,
      xMin: -leftCols,
      xMax: BASE_W + rightCols,
      yMin: -topRows,
      yMax: BASE_H + bottomRows,
      centerW: BASE_W * CELL_SIZE * scale,
      centerH: BASE_H * CELL_SIZE * scale,
      canvasW: (BASE_W + leftCols + rightCols) * CELL_SIZE * scale,
      canvasH: (BASE_H + topRows + bottomRows) * CELL_SIZE * scale,
    };
  }

  const exported = { ExtendedDotMatrixScene, computeLayout, BASE_W, BASE_H, CELL_SIZE };
  if (typeof module !== "undefined" && module.exports) {
    module.exports = exported;
  } else {
    window.LakesideExtended = exported;
  }
})();
