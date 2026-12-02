"""Procedural animated lakeside scene in pygame + numpy."""

from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
from pathlib import Path
import numpy as np
import pygame

# Low-resolution logical grid and display scaling
GRID_W, GRID_H = 136, 152
CELL_SIZE = 5
WIN_W, WIN_H = GRID_W * CELL_SIZE, GRID_H * CELL_SIZE
FPS = 30
AUDIO_FILE = "new_snowman_audio.mpeg"
LYRICS_FILE = "lyrics_timestamps.json"

# Continuous year cycle timing (seconds) scaled to span all 4 seasons across 34.08s
SEASON_LEN = 8.52
NUM_SEASONS = 4
YEAR_LEN = SEASON_LEN * NUM_SEASONS
SEASON_NAMES = ("summer", "autumn", "winter", "spring")

# Key vertical landmarks in logical grid coordinates (0..GRID_H)
HORIZON_Y = 77
SHORE_Y = 113

# Swing parameters
ROPE_XS = (72.0, 94.0)
SEAT_REST_Y = 104.0
SWING_MAX_RAD = 0.066  # ~3.78 degrees
SWING_PERIOD = 5.4

# Coordinate grids (shape: GRID_H x GRID_W)
YY, XX = np.mgrid[0:GRID_H, 0:GRID_W].astype(np.float32)

# 4x4 Bayer ordered dithering matrix normalized to [0, 1)
BAYER_4X4 = (
    np.array(
        [
            [0, 8, 2, 10],
            [12, 4, 14, 6],
            [3, 11, 1, 9],
            [15, 7, 13, 5],
        ],
        dtype=np.float32,
    )
    / 16.0
)

# Curated seasonal palette covering deep bark/shadows, greens, teals, autumn golds/reds, snow, and sky
PALETTE_HEX = [
    # Deep blacks & bark browns
    "#0a0908", "#16120e", "#241b13", "#36271b", "#4b3626", "#644834", "#826148", "#a88362", "#cbb08c",
    # Olive & shadow greens
    "#121e0c", "#1b2e11", "#264016", "#35581b", "#487021", "#5c8826",
    # Vibrant summer / spring foliage & sunlit meadow greens
    "#72a22c", "#8ab838", "#a4d046", "#c0e45c", "#d8f07e", "#ecf8bc",
    # Deep forest & misty horizon greens
    "#1d3428", "#2a483a", "#3b5c4e", "#517464", "#6d8e7e", "#8cad9b", "#afcbb8",
    # Lake teals & cyans
    "#112e33", "#184247", "#215a5e", "#2d7476", "#3d8f8e", "#54aba7", "#74c7c0", "#a2dfd5",
    # Autumn burnt crimson, rust, orange, amber, gold
    "#3d140a", "#5f1e0e", "#872c12", "#b33f15", "#d95b1a", "#f07c24", "#f8a138", "#fbc654", "#fde488",
    # Ochre & golden autumn grass
    "#584b1a", "#7c6b24", "#a48e2e", "#cab23c", "#e6d256",
    # Warm autumn sky peach-blue
    "#9c8872", "#b99e82", "#d6b898", "#8896a2",
    # Winter sky, slate water, misty blue-greys, snow
    "#1c2432", "#2c3749", "#3f4d63", "#56667e", "#71829b", "#8ea0b8", "#aebfd4",
    "#cbd8e6", "#e4f1ff", "#f2f7fb", "#ffffff",
    # Spring fresh tender greens & seasonal lyric pastels (ivory, champagne, blush-white)
    "#60b832", "#8ee04c", "#c6f27c", "#f4c6d8", "#fff0f5", "#fbf4df", "#fafae6",
]


def hex_to_rgb(h: str) -> tuple[float, float, float]:
    h = h.lstrip("#")
    return (int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0)


PALETTE = np.array([hex_to_rgb(c) for c in PALETTE_HEX], dtype=np.float32)


def build_palette_lut(palette: np.ndarray, levels: int = 32) -> np.ndarray:
    """Precompute 3D RGB -> nearest palette index lookup table."""
    axis = np.linspace(0.0, 1.0, levels, dtype=np.float32)
    r, g, b = np.meshgrid(axis, axis, axis, indexing="ij")
    grid = np.stack([r, g, b], axis=-1).reshape(-1, 3)
    weights = np.array([0.30, 0.59, 0.11], dtype=np.float32)
    diff = grid[:, None, :] - palette[None, :, :]
    dist = np.sum(diff * diff * weights[None, None, :], axis=2)
    return np.argmin(dist, axis=1).astype(np.int32).reshape(levels, levels, levels)


def smoothstep(x: np.ndarray | float) -> np.ndarray | float:
    t = np.clip(x, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _capsule_dist(
    px: np.ndarray,
    py: np.ndarray,
    ax: float,
    ay: float,
    bx: float,
    by: float,
) -> np.ndarray:
    """Euclidean distance from 2D grid (px, py) to segment (ax, ay)-(bx, by)."""
    vx = bx - ax
    vy = by - ay
    denom = vx * vx + vy * vy + 1e-6
    t = np.clip(((px - ax) * vx + (py - ay) * vy) / denom, 0.0, 1.0)
    return np.hypot(px - (ax + t * vx), py - (ay + t * vy))


def make_noise_grid(seed: int, h: int = 64, w: int = 64) -> np.ndarray:
    rng = np.random.default_rng(seed)
    return rng.random((h, w), dtype=np.float32)


def sample_bilinear(grid: np.ndarray, x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Tileable bilinear sampling of a 2D noise grid."""
    gh, gw = grid.shape
    fx = np.mod(x, gw)
    fy = np.mod(y, gh)
    x0 = np.floor(fx).astype(np.int32) % gw
    y0 = np.floor(fy).astype(np.int32) % gh
    x1 = (x0 + 1) % gw
    y1 = (y0 + 1) % gh
    tx = smoothstep(fx - x0)
    ty = smoothstep(fy - y0)
    v00 = grid[y0, x0]
    v10 = grid[y0, x1]
    v01 = grid[y1, x0]
    v11 = grid[y1, x1]
    top = v00 * (1.0 - tx) + v10 * tx
    bot = v01 * (1.0 - tx) + v11 * tx
    return top * (1.0 - ty) + bot * ty


def fbm(grid: np.ndarray, x: np.ndarray, y: np.ndarray, octaves: int = 3) -> np.ndarray:
    val = np.zeros_like(x, dtype=np.float32)
    amp = 0.5
    freq = 1.0
    norm = 0.0
    for _ in range(octaves):
        val += amp * sample_bilinear(grid, x * freq, y * freq)
        norm += amp
        amp *= 0.5
        freq *= 2.0
    return val / norm


def box_blur_rgb(img: np.ndarray, radius: int) -> np.ndarray:
    """Fast separable 2D box blur on an (H, W, 3) float32 image."""
    if radius <= 0:
        return img
    k = 2 * radius + 1
    pad_x = np.pad(img, ((0, 0), (radius, radius), (0, 0)), mode="edge")
    csx = np.cumsum(pad_x, axis=1, dtype=np.float32)
    csx = np.pad(csx, ((0, 0), (1, 0), (0, 0)), mode="constant")
    hx = (csx[:, k:, :] - csx[:, :-k, :]) / float(k)
    pad_y = np.pad(hx, ((radius, radius), (0, 0), (0, 0)), mode="edge")
    csy = np.cumsum(pad_y, axis=0, dtype=np.float32)
    csy = np.pad(csy, ((1, 0), (0, 0), (0, 0)), mode="constant")
    return (csy[k:, :, :] - csy[:-k, :, :]) / float(k)


def blend_season(weights: np.ndarray, table: tuple[tuple[float, float, float], ...]) -> np.ndarray:
    """Blend 4 seasonal RGB colors using normalized season weights."""
    arr = np.asarray(table, dtype=np.float32)
    return (weights[:, None] * arr).sum(axis=0)


def season_state(t_sec: float) -> tuple[np.ndarray, str, float]:
    """Return (4-season blend weights, active season name, wrapped cycle phase [0, 4))."""
    phase = (t_sec % YEAR_LEN) / SEASON_LEN
    k = int(phase) % NUM_SEASONS
    u = phase - int(phase)
    # Hold each season's core look for the first 45%, then glide smoothly into the next
    m = float(smoothstep((u - 0.45) / 0.55))
    w = np.zeros(NUM_SEASONS, dtype=np.float32)
    w[k] = 1.0 - m
    w[(k + 1) % NUM_SEASONS] = m
    name = SEASON_NAMES[int(np.argmax(w))]
    return w, name, phase


def cyclic_window(phase: float, start: float, peak_in: float, peak_out: float, end: float) -> float:
    """Smooth bump over cyclic phase [0, 4) supporting wrap-around."""
    best = 0.0
    for shift in (-4.0, 0.0, 4.0):
        p = phase + shift
        if start <= p <= end:
            rise = float(smoothstep((p - start) / max(1e-4, peak_in - start)))
            fall = 1.0 - float(smoothstep((p - peak_out) / max(1e-4, end - peak_out)))
            best = max(best, rise * fall)
    return best


# Seasonal color tables: (summer, autumn, winter, spring)
COL_SKY_TOP = (
    (0.55, 0.70, 0.64),
    (0.58, 0.60, 0.62),
    (0.70, 0.76, 0.84),
    (0.58, 0.75, 0.78),
)
COL_SKY_MID = (
    (0.70, 0.80, 0.71),
    (0.78, 0.66, 0.54),
    (0.78, 0.83, 0.90),
    (0.74, 0.85, 0.82),
)
COL_HILL = (
    (0.40, 0.52, 0.47),
    (0.48, 0.44, 0.36),
    (0.52, 0.58, 0.67),
    (0.44, 0.56, 0.54),
)
COL_FAR_TREE = (
    (0.16, 0.28, 0.21),
    (0.24, 0.24, 0.14),
    (0.22, 0.28, 0.36),
    (0.20, 0.34, 0.24),
)
COL_WATER_FAR = (
    (0.24, 0.50, 0.49),
    (0.26, 0.44, 0.43),
    (0.25, 0.32, 0.42),
    (0.25, 0.52, 0.52),
)
COL_WATER_NEAR = (
    (0.12, 0.37, 0.39),
    (0.14, 0.33, 0.35),
    (0.16, 0.22, 0.31),
    (0.14, 0.40, 0.43),
)
COL_GRASS_SUN = (
    (0.65, 0.86, 0.27),
    (0.84, 0.75, 0.30),
    (0.72, 0.78, 0.82),
    (0.62, 0.90, 0.34),
)
COL_GRASS_SHADE = (
    (0.13, 0.26, 0.10),
    (0.24, 0.22, 0.09),
    (0.32, 0.38, 0.46),
    (0.16, 0.34, 0.14),
)
COL_LEAF_DARK = (
    (0.11, 0.24, 0.07),
    (0.32, 0.10, 0.04),
    (0.28, 0.26, 0.24),
    (0.15, 0.34, 0.10),
)
COL_LEAF_MID = (
    (0.36, 0.58, 0.15),
    (0.78, 0.28, 0.08),
    (0.45, 0.44, 0.42),
    (0.44, 0.72, 0.20),
)
COL_LEAF_BRIGHT = (
    (0.74, 0.90, 0.34),
    (0.98, 0.66, 0.20),
    (0.72, 0.74, 0.76),
    (0.80, 0.96, 0.46),
)
COL_BEAM = (
    (0.16, 0.18, 0.12),
    (0.21, 0.16, 0.10),
    (0.03, 0.04, 0.06),
    (0.16, 0.19, 0.15),
)
COL_SUN_TINT = (
    (0.86, 0.98, 0.86),
    (0.98, 0.86, 0.68),
    (0.72, 0.78, 0.88),
    (0.90, 0.98, 0.92),
)


class DotMatrixRenderer:
    """Quantizes low-res frames to the palette and renders a brightness-modulated dot grid."""

    def __init__(self) -> None:
        self.lut_levels = 32
        self.lut = build_palette_lut(PALETTE, self.lut_levels)
        self.bayer_tile = np.tile(
            BAYER_4X4, (GRID_H // 4 + 1, GRID_W // 4 + 1)
        )[:GRID_H, :GRID_W]

        # Precompute 32 brightness-modulated 5x5 smooth circular disc kernels in uint16 [0..256]
        cy, cx = np.mgrid[0:CELL_SIZE, 0:CELL_SIZE].astype(np.float32)
        center = (CELL_SIZE - 1) * 0.5
        r = np.hypot(cx - center, cy - center)

        self.dot_levels = 32
        lums = np.linspace(0.0, 1.0, self.dot_levels, dtype=np.float32)[:, None, None]
        rad = 1.68 + 0.54 * lums
        disc = 1.0 - smoothstep((r[None, :, :] - (rad - 0.65)) / 1.15)
        core = np.exp(-0.55 * (r[None, :, :] ** 2))
        kernels = 0.04 + 0.96 * (0.90 * disc + 0.10 * core)
        self.dot_lut_q = np.clip(np.round(kernels * 256.0), 0, 256).astype(np.uint16)
        self.palette_u8 = np.clip(np.round(PALETTE * 255.0), 0, 255).astype(np.uint16)

    def quantize_indices(self, rgb: np.ndarray) -> np.ndarray:
        """Ordered-dithered palette quantization returning (GRID_H, GRID_W) palette indices."""
        dithered = np.clip(rgb + (self.bayer_tile - 0.5)[..., None] * 0.062, 0.0, 1.0)
        q = np.clip(np.round(dithered * (self.lut_levels - 1)).astype(np.int32), 0, self.lut_levels - 1)
        return self.lut[q[..., 0], q[..., 1], q[..., 2]]

    def render_to_surface(self, rgb: np.ndarray, target: pygame.Surface) -> None:
        """Quantize low-res RGB, draw brightness-modulated round dots + soft haze & bloom."""
        idx = self.quantize_indices(rgb)
        pix = PALETTE[idx]
        pix_u16 = self.palette_u8[idx]

        lum = 0.30 * pix[..., 0] + 0.59 * pix[..., 1] + 0.11 * pix[..., 2]
        lum_idx = np.clip(np.round(lum * (self.dot_levels - 1)).astype(np.int32), 0, self.dot_levels - 1)
        dot_weights = self.dot_lut_q[lum_idx].transpose(0, 2, 1, 3)  # (H, CELL, W, CELL)
        dotted_u8 = ((pix_u16[:, None, :, None, :] * dot_weights[..., None]) >> 8).astype(np.uint8)
        dotted_u8 = dotted_u8.reshape(WIN_H, WIN_W, 3).transpose(1, 0, 2)

        # 2x2 box-averaged half-res buffer prevents 1px sparkles/dots from aliasing in haze & bloom
        pix_half = 0.25 * (
            pix[0::2, 0::2] + pix[0::2, 1::2] + pix[1::2, 0::2] + pix[1::2, 1::2]
        )
        haze_lo = box_blur_rgb(pix_half, 1)
        haze_surf = pygame.surfarray.make_surface(
            (np.clip(haze_lo, 0.0, 1.0) * 255).astype(np.uint8).transpose(1, 0, 2)
        )
        haze_full = pygame.transform.smoothscale(haze_surf, (WIN_W, WIN_H))
        haze_full.set_alpha(34)

        shine = np.clip(pix_half - 0.74, 0.0, 1.0) * 1.65
        bloom_lo = box_blur_rgb(shine, 1) * 0.50 + box_blur_rgb(shine, 2) * 0.42
        bloom_surf = pygame.surfarray.make_surface(
            (np.clip(bloom_lo, 0.0, 1.0) * 255).astype(np.uint8).transpose(1, 0, 2)
        )
        bloom_full = pygame.transform.smoothscale(bloom_surf, (WIN_W, WIN_H))

        pygame.surfarray.blit_array(target, dotted_u8)
        target.blit(haze_full, (0, 0))
        target.blit(bloom_full, (0, 0), special_flags=pygame.BLEND_ADD)


class LakesideScene:
    """Procedural landscape geometry, pendulum swing, ripples, particles, and seasons."""

    def __init__(self) -> None:
        self.noise_foliage = make_noise_grid(101, 64, 64)
        self.noise_bark = make_noise_grid(202, 64, 64)
        self.noise_dapple = make_noise_grid(303, 64, 64)
        self.noise_water = make_noise_grid(404, 64, 64)

        self._build_geometry()
        self._build_particles()

    def branch_y(self, x: np.ndarray | float) -> np.ndarray | float:
        """Main arching willow limb curve spanning from right trunk across the top."""
        u = np.clip((118.0 - x) / 118.0, 0.0, 1.0)
        return 52.0 - 30.0 * np.sin(u * 1.38) - 2.0 * u

    def branch_r(self, x: np.ndarray | float) -> np.ndarray | float:
        u = np.clip((118.0 - x) / 118.0, 0.0, 1.0)
        return 4.2 * (1.0 - 0.72 * u)

    def knot_y(self, rx: float) -> float:
        return float(self.branch_y(rx) + self.branch_r(rx) * 0.6)

    def _build_geometry(self) -> None:
        # 1. Rounded distant mountain dome visible through the archway + far treeline
        x1d = np.arange(GRID_W, dtype=np.float32)
        dome_y = 20.0 + 0.020 * ((x1d - 74.0) ** 2)
        self.far_hill = YY >= dome_y[None, :]

        tree_h = (
            4.8
            + 2.6 * sample_bilinear(self.noise_foliage, x1d * 0.45, np.full_like(x1d, 3.0))
            + 1.3 * np.sin(x1d * 0.22)
        )
        self.far_treeline = (YY >= (HORIZON_Y - tree_h[None, :])) & (YY < HORIZON_Y)
        self.far_snow_cap = (YY >= (HORIZON_Y - tree_h[None, :])) & (
            YY <= (HORIZON_Y - tree_h[None, :] + 1.8)
        )

        # 2. Lake & meadow masks with ragged shore grass edge
        shore_edge = SHORE_Y + 1.3 * np.sin(XX * 0.22) + 1.2 * (
            sample_bilinear(self.noise_foliage, XX * 0.4, YY * 0.4) - 0.5
        )
        self.water_y0 = HORIZON_Y
        self.water_y1 = int(np.ceil(shore_edge[HORIZON_Y:].max())) + 1
        self.is_water = (YY >= HORIZON_Y) & (YY < shore_edge)
        self.water_slice_mask = self.is_water[self.water_y0 : self.water_y1]
        self.w_xx = XX[self.water_y0 : self.water_y1]
        self.w_yy = YY[self.water_y0 : self.water_y1]
        self.is_grass = YY >= shore_edge
        self.shore_dist = YY - shore_edge
        self.water_depth = np.clip(
            (self.w_yy - HORIZON_Y) / float(SHORE_Y - HORIZON_Y), 0.0, 1.0
        )
        self.refl_src_y = np.clip(
            HORIZON_Y - 1 - np.round((self.w_yy - HORIZON_Y) * 1.15).astype(np.int32),
            0,
            HORIZON_Y - 1,
        )
        self.refl_k = (0.55 * (1.0 - smoothstep((self.w_yy - HORIZON_Y) / 14.0)))[..., None]

        # Precompute sun path core geometry on lake (both full-grid for sparkle sampling & slice for render)
        sun_dx_full = (XX - (41.0 + 4.0 * np.clip((YY - HORIZON_Y) / float(SHORE_Y - HORIZON_Y), 0.0, 1.0))) / (
            12.0 + 9.0 * np.clip((YY - HORIZON_Y) / float(SHORE_Y - HORIZON_Y), 0.0, 1.0)
        )
        sun_dy_full = (YY - 94.0) / 13.0
        self.sun_core = np.exp(-(sun_dx_full ** 2 + sun_dy_full ** 2) * 1.7)
        self.w_sun_core = self.sun_core[self.water_y0 : self.water_y1]

        # 3. Precompute static meadow dapple, cohesive diagonal canopy shadow, & leaf litter mask
        dapple = fbm(self.noise_dapple, XX * 0.14, YY * 0.26, 3)
        diag = (XX - 46.0) / 38.0 + (YY - 128.0) / 18.0
        canopy_shadow_l = np.exp(-(((XX - 78.0) / 38.0) ** 2 + ((YY - 134.0) / 12.5) ** 2))
        canopy_shadow_r = 0.72 * np.exp(-(((XX - 142.0) / 26.0) ** 2 + ((YY - 130.0) / 11.0) ** 2))
        canopy_shadow = np.maximum(canopy_shadow_l, canopy_shadow_r)
        shade_bias = 0.14 + 0.62 * canopy_shadow + 0.24 * smoothstep(diag * 0.55)
        self.grass_base_lit = smoothstep((dapple - shade_bias + 0.24) / 0.16)
        self.grass_blades = 0.86 + 0.24 * fbm(self.noise_foliage, XX * 0.7, YY * 0.25, 2)
        self.grass_edge_mask = self.is_grass & (self.shore_dist < 2.0)

        # Snow melt noise & autumn fallen leaf litter map on meadow
        self.melt_noise = fbm(self.noise_foliage, XX * 0.16, YY * 0.22, 2)
        litter_noise = sample_bilinear(self.noise_dapple, XX * 0.9, YY * 0.9)
        litter_density = 0.08 + 0.18 * smoothstep((YY - SHORE_Y - 2.0) / 26.0)
        self.litter_mask = self.is_grass & (self.shore_dist > 1.8) & (litter_noise < litter_density)
        rng_lit = np.random.default_rng(515)
        litter_palette = np.array(
            [[0.94, 0.48, 0.14], [0.78, 0.26, 0.08], [0.98, 0.70, 0.22], [0.64, 0.30, 0.10]],
            dtype=np.float32,
        )
        self.litter_col = litter_palette[rng_lit.integers(0, len(litter_palette), size=(GRID_H, GRID_W))]

        # 4. Precompute volumetric sunbeams & distant horizon glow
        sun_x, sun_y = 46.0, 8.0
        ang = np.arctan2(YY - sun_y, XX - sun_x)
        ray1 = 0.5 + 0.5 * np.sin(ang * 15.0 + 0.7)
        ray2 = 0.5 + 0.5 * np.sin(ang * 23.0 - 0.3)
        self.beams = (
            smoothstep((ray1 * 0.65 + ray2 * 0.35 - 0.44) / 0.34)
            * smoothstep((YY - 16.0) / 18.0)
            * (1.0 - smoothstep((YY - 86.0) / 28.0))
            * smoothstep((XX - 40.0) / 22.0)
            * (1.0 - smoothstep((XX - 96.0) / 24.0))
        )
        glow_d = np.hypot((XX - 68.0) / 40.0, (YY - 48.0) / 30.0)
        self.horizon_glow = (np.clip(1.0 - glow_d, 0.0, 1.0) ** 2)[..., None]
        self.sky_v = np.clip(YY / float(HORIZON_Y), 0.0, 1.0)[..., None]
        self.hill_mist_k = smoothstep((YY - 34.0) / 42.0)[..., None]

        # 5. Refined narrower willow trunk on right, natural branching fork & curved overarching limbs
        flare = 14.5 * smoothstep((YY - 92.0) / 30.0)
        height_taper = 3.6 * smoothstep((78.0 - YY) / 76.0)
        bark_edge = 2.1 * (fbm(self.noise_bark, XX * 0.22, YY * 0.12, 2) - 0.5)
        trunk_left = 117.5 - flare * 0.36 + height_taper + bark_edge
        trunk_right = 135.4 + flare * 0.38 - height_taper * 0.45 + bark_edge
        trunk_bottom = 119.0 + 2.0 * np.sin(XX * 0.4) + bark_edge
        # Fork organically into major upper boughs with a natural sloped shoulder (no flat cut at y=33)
        fork_shoulder = 32.0 + 6.5 * np.clip((XX - 126.0) / 8.0, 0.0, 1.0)
        self.is_trunk = (
            (XX >= trunk_left) & (XX <= trunk_right) & (YY <= trunk_bottom) & (YY >= fork_shoulder)
        )

        canopy_noise = fbm(self.noise_foliage, XX * 0.15, YY * 0.15, 3)
        fine_leaf = fbm(self.noise_dapple, XX * 0.48, YY * 0.30, 2)
        air_noise = fbm(self.noise_foliage, XX * 0.09 + 4.2, YY * 0.11 + 1.7, 3)

        hole1 = np.hypot((XX - 27.0) / 8.5, (YY - 16.0) / 7.5)
        hole2 = np.hypot((XX - 14.0) / 6.5, (YY - 25.0) / 5.5)
        sky_hole = (hole1 < (0.85 + 0.25 * canopy_noise)) | (
            hole2 < (0.80 + 0.22 * canopy_noise)
        )

        # Primary arching limb supporting swing knots (branch_y preserved at ROPE_XS 72 & 94)
        by = self.branch_y(XX)
        br = self.branch_r(XX)
        main_arch = (XX <= 126.0) & (np.abs(YY - by) <= br)

        # Major upper boughs dividing naturally from trunk top (y~36)
        bough_r_cx = 128.0 + 0.12 * np.maximum(0.0, 36.0 - YY) + 1.4 * np.sin(YY * 0.11)
        bough_r_hw = 3.2 * (1.0 - 0.48 * np.clip((36.0 - YY) / 36.0, 0.0, 1.0))
        crown_bough_r = (YY <= 37.0) & (np.abs(XX - bough_r_cx) <= bough_r_hw)

        by2 = 36.0 - 28.0 * smoothstep((123.0 - XX) / 78.0) + 1.4 * np.sin(XX * 0.09)
        br2 = 2.8 * (1.0 - 0.60 * np.clip((123.0 - XX) / 120.0, 0.0, 1.0))
        upper_branch = (XX <= 126.0) & (np.abs(YY - by2) <= br2) & (XX >= 28.0)

        # Irregular fanning limbs & curved secondary willow branches
        by3 = 42.0 - 19.0 * smoothstep((122.0 - XX) / 50.0) + 1.2 * np.sin(XX * 0.13)
        fork1 = (XX >= 70.0) & (XX <= 123.0) & (np.abs(YY - by3) <= 1.5)
        by4 = 16.0 - 0.34 * (72.0 - XX) + 0.9 * np.sin(XX * 0.16)
        fork2 = (XX >= 36.0) & (XX <= 72.0) & (np.abs(YY - by4) <= 1.15)
        by5 = 24.0 - 0.28 * (52.0 - XX) + 0.8 * np.cos(XX * 0.18)
        fork3 = (XX >= 26.0) & (XX <= 52.0) & (np.abs(YY - by5) <= 1.05) & (~sky_hole)
        by_droop_l = 16.0 + 18.0 * smoothstep((36.0 - XX) / 34.0) + 1.1 * np.sin(XX * 0.15)
        fork_droop_l = (XX >= 2.0) & (XX <= 38.0) & (np.abs(YY - by_droop_l) <= 1.0) & (~sky_hole)

        # Rightward limbs emerging organically from the trunk toward x=135+ (continued in extended view)
        by_r1 = 44.0 - 11.0 * smoothstep((XX - 129.0) / 22.0) + 0.26 * np.maximum(0.0, XX - 144.0) + 0.8 * np.sin(XX * 0.14)
        br_r1 = 2.4 * (1.0 - 0.70 * np.clip((XX - 129.0) / 42.0, 0.0, 1.0))
        right_limb1 = (XX >= 129.0) & (np.abs(YY - by_r1) <= br_r1)

        by_r2 = 22.0 - 10.0 * smoothstep((XX - 128.0) / 22.0) + 0.18 * np.maximum(0.0, XX - 146.0) + 0.9 * np.sin(XX * 0.11)
        br_r2 = 1.9 * (1.0 - 0.68 * np.clip((XX - 128.0) / 38.0, 0.0, 1.0))
        right_limb2 = (XX >= 128.0) & (np.abs(YY - by_r2) <= br_r2)

        # Fine bare winter twigs branching organically near limbs
        twig_wave = fbm(self.noise_bark, XX * 0.62, YY * 0.48, 2)
        near_limb = (
            (np.abs(YY - by) <= br + 7.5)
            | (np.abs(YY - by2) <= br2 + 6.5)
            | (np.abs(YY - by_droop_l) <= 5.0)
            | ((XX >= 128.0) & ((np.abs(YY - by_r1) <= br_r1 + 5.5) | (np.abs(YY - by_r2) <= br_r2 + 5.0)))
            | ((YY <= 22.0) & (XX >= 38.0) & (XX <= 135.0))
        )
        twig_zone = near_limb & (YY >= 1.0) & (twig_wave > 0.65) & (~sky_hole)

        self.is_wood = (
            self.is_trunk
            | main_arch
            | crown_bough_r
            | upper_branch
            | fork1
            | fork2
            | fork3
            | fork_droop_l
            | right_limb1
            | right_limb2
        )
        self.is_twigs = twig_zone & (~self.is_wood)
        bark = fbm(self.noise_bark, XX * 0.55, YY * 0.14, 3)
        bark_light = smoothstep((122.0 - XX) / 10.0) * 0.38
        self.wood_shade = np.clip(bark * 0.65 + bark_light, 0.0, 1.0)[..., None]

        # 6. Organic layered willow canopy & curved drooping willow strands on BOTH sides
        arch_top = self.branch_y(XX) + 4.5
        left_factor = np.maximum(0.0, 1.0 - XX / 50.0)
        left_drape = 31.0 * (left_factor ** 1.08)
        right_drape = 24.0 * smoothstep((XX - 122.0) / 14.0)
        canopy_limit = np.where(
            XX < 52.0,
            np.maximum(arch_top, 26.0 + left_drape),
            np.where(XX >= 122.0, 28.0 + right_drape, arch_top + 5.0),
        )
        in_canopy_zone = (YY <= canopy_limit + 9.0 * canopy_noise) & (~sky_hole)
        arch_clear = (XX >= 50.0) & (XX <= 116.0) & (YY >= self.branch_y(XX) + 1.5)

        # Break canopy into organic clusters around branches with subtle sky air pockets
        near_wood_band = (
            (np.abs(YY - by) <= br + 11.0)
            | (np.abs(YY - by2) <= br2 + 10.5)
            | (np.abs(YY - by3) <= 8.5)
            | (np.abs(YY - by_droop_l) <= 8.0)
            | (np.abs(XX - bough_r_cx) <= 11.0)
            | ((XX >= 126.0) & ((np.abs(YY - by_r1) <= 10.0) | (np.abs(YY - by_r2) <= 9.0)))
        )
        cluster_keep = np.where(
            near_wood_band,
            air_noise > 0.24,
            air_noise > 0.44,
        )

        self.canopy_density = np.where(
            in_canopy_zone & (~arch_clear) & cluster_keep,
            np.clip((canopy_noise * 0.72 + fine_leaf * 0.35) + 0.08, 0.0, 1.0),
            0.0,
        )

        # Curved, naturally swaying willow strands of staggered lengths on both sides
        vine_start = np.where(
            XX < 50.0,
            24.0 + 4.0 * np.sin(XX * 0.14),
            np.where(XX >= 126.0, 26.0 + 0.20 * (XX - 126.0), self.branch_y(XX) + 1.0),
        )
        drop = np.maximum(0.0, YY - vine_start)
        sway_bend = np.where(
            XX < 54.0,
            -2.8 * smoothstep(drop / 28.0) + 1.4 * np.sin(drop * 0.15 + XX * 0.21),
            np.where(
                XX >= 126.0,
                2.4 * smoothstep(drop / 24.0) + 1.1 * np.sin(drop * 0.17 - XX * 0.24),
                1.6 * smoothstep(drop / 20.0) + 0.9 * np.sin(drop * 0.19 - XX * 0.28),
            ),
        )
        curvy_x = XX - sway_bend
        strand_wave = sample_bilinear(self.noise_foliage, curvy_x * 0.78, YY * 0.04 + 7.0)
        strand_col = (np.sin(curvy_x * 1.45 + strand_wave * 4.5) > 0.38) | (
            np.cos(curvy_x * 0.98 - strand_wave * 3.0) > 0.66
        )
        len_var = 0.62 + 0.38 * np.sin(curvy_x * 0.43 + strand_wave * 3.1)
        vine_len = np.where(
            XX < 50.0,
            (24.0 + 44.0 * strand_wave * np.maximum(0.0, 1.0 - XX / 56.0)) * len_var,
            np.where(
                XX >= 126.0,
                (18.0 + 26.0 * strand_wave) * len_var,
                (9.0 + 16.0 * strand_wave) * len_var,
            ),
        )
        swing_clear = (XX >= 58.0) & (XX <= 104.0) & (YY > vine_start + 12.0)
        in_vine = (
            strand_col
            & (YY >= vine_start)
            & (YY <= vine_start + vine_len)
            & (~swing_clear)
        )
        self.vine_mask = in_vine & (fine_leaf > 0.34)
        self.bare_tendril_mask = (
            (np.sin(curvy_x * 1.32 + strand_wave * 4.8) > 0.76)
            & (YY >= vine_start)
            & (YY <= vine_start + vine_len * 0.88)
            & (~swing_clear)
        )
        self.foliage_base = np.where(
            self.vine_mask, np.maximum(self.canopy_density, 0.85), self.canopy_density
        )
        self.foliage_order = sample_bilinear(self.noise_dapple, XX * 0.55, YY * 0.55)

        leaf_light = fbm(self.noise_dapple, XX * 0.25, YY * 0.25, 2)
        sun_side = smoothstep((65.0 - XX) / 48.0) * 0.45 + smoothstep((45.0 - YY) / 35.0) * 0.25
        self.leaf_luma = np.clip(leaf_light * 0.55 + fine_leaf * 0.28 + sun_side - 0.08, 0.0, 1.0)
        self.canopy_rows = int(np.max(np.nonzero((self.foliage_base > 0.0) | self.bare_tendril_mask)[0])) + 2
        self.sway_depth = np.clip((YY - 14.0) / 56.0, 0.0, 1.0)

        self.burst1 = np.exp(-(((XX - 27.0) / 9.5) ** 2 + ((YY - 16.0) / 8.0) ** 2))
        self.burst2 = np.exp(-(((XX - 14.0) / 7.0) ** 2 + ((YY - 25.0) / 6.0) ** 2))

    def _build_particles(self) -> None:
        rng = np.random.default_rng(777)

        # Water & foliage sparkle candidates (~600 lake glints so ~220-280 shine in summer)
        water_pts = np.argwhere(self.is_water)
        wy, wx = water_pts[:, 0], water_pts[:, 1]
        sun_w = 0.12 + 3.0 * self.sun_core[wy, wx]
        sun_w /= sun_w.sum()
        n_water_sp = min(620, len(water_pts))
        chosen = rng.choice(len(water_pts), size=n_water_sp, replace=False, p=sun_w)
        self.sp_y = wy[chosen]
        self.sp_x = wx[chosen]
        self.sp_phase = rng.uniform(0.0, 2.0 * math.pi, size=n_water_sp).astype(np.float32)
        self.sp_freq = rng.uniform(2.2, 6.4, size=n_water_sp).astype(np.float32)
        self.sp_thresh = rng.uniform(0.05, 0.65, size=n_water_sp).astype(np.float32)

        # Falling leaves pool (active in autumn, occasional drift in spring/summer)
        n_leaves = 80
        self.leaf_x0 = rng.uniform(6.0, 114.0, size=n_leaves).astype(np.float32)
        self.leaf_y0 = rng.uniform(6.0, 40.0, size=n_leaves).astype(np.float32)
        self.leaf_y1 = rng.uniform(116.0, 149.0, size=n_leaves).astype(np.float32)
        self.leaf_speed = rng.uniform(14.0, 23.0, size=n_leaves).astype(np.float32)
        self.leaf_phase = rng.uniform(0.0, 2.0 * math.pi, size=n_leaves).astype(np.float32)
        self.leaf_sway_amp = rng.uniform(2.5, 6.5, size=n_leaves).astype(np.float32)
        self.leaf_sway_freq = rng.uniform(1.8, 3.6, size=n_leaves).astype(np.float32)
        self.leaf_drift = rng.uniform(-7.0, 1.5, size=n_leaves).astype(np.float32)
        self.leaf_slot = rng.uniform(0.0, 1.0, size=n_leaves).astype(np.float32)
        autumn_cols = np.array(
            [
                [0.95, 0.50, 0.14],
                [0.86, 0.34, 0.10],
                [0.98, 0.74, 0.24],
                [0.72, 0.20, 0.08],
            ],
            dtype=np.float32,
        )
        self.leaf_col = autumn_cols[rng.integers(0, len(autumn_cols), size=n_leaves)]

        # Winter snowflakes pool
        n_flakes = 110
        self.snow_x0 = rng.uniform(0.0, GRID_W, size=n_flakes).astype(np.float32)
        self.snow_y0 = rng.uniform(0.0, GRID_H, size=n_flakes).astype(np.float32)
        self.snow_speed = rng.uniform(15.0, 27.0, size=n_flakes).astype(np.float32)
        self.snow_phase = rng.uniform(0.0, 2.0 * math.pi, size=n_flakes).astype(np.float32)
        self.snow_amp = rng.uniform(1.5, 4.2, size=n_flakes).astype(np.float32)
        self.snow_slot = rng.uniform(0.0, 1.0, size=n_flakes).astype(np.float32)

    def _draw_swing(self, img: np.ndarray, theta: float, snow_amt: float, t_sec: float) -> float:
        rope_lit = np.array([0.90, 0.80, 0.62], dtype=np.float32)
        rope_dark = np.array([0.58, 0.47, 0.34], dtype=np.float32)
        seat_top = np.array([0.92, 0.81, 0.63], dtype=np.float32) * (1.0 - snow_amt * 0.72) + np.array(
            [0.96, 0.98, 1.0], dtype=np.float32
        ) * (snow_amt * 0.72)
        seat_bot = np.array([0.44, 0.31, 0.20], dtype=np.float32)

        ends: list[tuple[float, float]] = []
        sin_t = math.sin(theta)
        cos_t = math.cos(theta)
        for rx in ROPE_XS:
            ky = self.knot_y(rx)
            length = SEAT_REST_Y - ky
            ex = rx + length * sin_t
            ey = ky + length * cos_t
            ends.append((ex, ey))

            y_start = max(0, int(round(ky)))
            y_end = min(GRID_H - 1, int(round(ey)) - 2)
            for yy in range(y_start, y_end + 1):
                q = (yy - ky) / max(1.0, (ey - ky))
                px = int(round(rx + (ex - rx) * q))
                if 0 <= px < GRID_W:
                    img[yy, px] = rope_lit if (yy % 3 != 0) else rope_dark

            k_y = int(round(ey)) - 2
            k_x = int(round(ex))
            if 0 <= k_y < GRID_H and 0 <= k_x < GRID_W:
                img[k_y, k_x] = rope_lit
            for dy in (1, 2):
                by = k_y + dy
                if 0 <= by < GRID_H:
                    for ox in (-1, 1):
                        bx = k_x + ox
                        if 0 <= bx < GRID_W:
                            img[by, bx] = rope_dark if ox > 0 else rope_lit

        (x0, y0), (x1, y1) = ends
        px0 = max(0, int(round(x0)) - 3)
        px1 = min(GRID_W - 1, int(round(x1)) + 3)
        sy = int(round(0.5 * (y0 + y1)))
        if 0 <= sy < GRID_H - 1:
            img[sy, px0 : px1 + 1] = seat_top
            img[sy + 1, px0 : px1 + 1] = seat_bot
            for rx_end in (int(round(x0)), int(round(x1))):
                if 0 <= rx_end < GRID_W:
                    img[sy, rx_end] = rope_lit
        self._draw_swing_girl(img, ends, theta, t_sec)
        return 0.5 * (x0 + x1)

    def _draw_swing_girl(
        self,
        img: np.ndarray,
        ends: list[tuple[float, float]],
        theta: float,
        t_sec: float,
    ) -> None:
        """Render a dark-charcoal girl from behind seated naturally on the swaying swing."""
        (x0, y0), (x1, y1) = ends
        seat_cx = 0.5 * (x0 + x1)
        seat_y = 0.5 * (y0 + y1)
        sin_t = math.sin(theta)
        cos_t = math.cos(theta)

        x_min = max(0, int(math.floor(seat_cx)) - 17)
        x_max = min(GRID_W, int(math.ceil(seat_cx)) + 18)
        y_min = max(0, int(math.floor(seat_y)) - 38)
        y_max = min(GRID_H, int(math.ceil(seat_y)) + 16)
        if x_min >= x_max or y_min >= y_max:
            return

        dx = XX[y_min:y_max, x_min:x_max] - seat_cx
        dy = YY[y_min:y_max, x_min:x_max] - seat_y
        # Local coordinates aligned to the swaying swing (lx=0 center, ly=0 seat top, negative=up)
        lx = dx * cos_t + dy * sin_t
        ly = -dx * sin_t + dy * cos_t

        # Very gentle secondary breeze/swing lag for hair tips and flowing skirt hem
        breeze = 0.65 * math.sin(2.0 * math.pi * t_sec / SWING_PERIOD - 0.8) + 0.35 * math.sin(
            t_sec * 1.9
        )

        # --- 1. Relaxed shoulders & arms hanging naturally downward beside waist (NOT on ropes) ---
        # Elbows sit gently outward (lx=±5.6) then forearms angle inward toward sides of dress/seat
        arm_l = np.minimum(
            _capsule_dist(lx, ly, -3.5, -19.8, -5.6, -12.2),
            _capsule_dist(lx, ly, -5.6, -12.2, -4.4, -5.4),
        )
        arm_r = np.minimum(
            _capsule_dist(lx, ly, 3.5, -19.8, 5.6, -12.2),
            _capsule_dist(lx, ly, 5.6, -12.2, 4.4, -5.4),
        )
        hand_l = np.hypot(lx + 4.3, ly + 4.9)
        hand_r = np.hypot(lx - 4.3, ly + 4.9)
        arm_dist = np.minimum(arm_l, arm_r)
        hand_dist = np.minimum(hand_l, hand_r)
        arms_cov = np.maximum(
            1.0 - smoothstep((arm_dist - 0.58) / 0.45),
            1.0 - smoothstep((hand_dist - 0.75) / 0.42),
        )

        # --- 2. Slender back/waist & dress spreading naturally across the swing seat ---
        u_torso = np.clip((ly + 21.4) / 10.8, 0.0, 1.0)
        torso_hw = 2.6 - 0.85 * smoothstep(u_torso)
        torso_in = np.maximum(
            np.abs(lx) - torso_hw,
            np.maximum(-21.4 - ly, ly + 10.4),
        )
        torso_cov = 1.0 - smoothstep((torso_in + 0.18) / 0.45)

        u_hip = np.clip((ly + 10.6) / 10.2, 0.0, 1.0)
        # Skirt gathers at waist and spreads wide outward over the wooden seat
        hip_hw = 2.0 + 5.8 * (smoothstep(u_hip) ** 0.85)
        hip_in = np.maximum(
            np.abs(lx) - hip_hw,
            np.maximum(-10.6 - ly, ly + 0.25),
        )
        hip_cov = 1.0 - smoothstep((hip_in + 0.22) / 0.55)

        # --- 3. Flowing lower skirt folds & subtle tucked legs below the seat ---
        u_skirt = np.clip((ly - 1.0) / 11.2, 0.0, 1.0)
        skirt_shift = (-0.55 + 0.65 * breeze) * (u_skirt ** 1.2)
        lx_sk = lx - skirt_shift
        skirt_hw = 6.8 + 2.4 * (u_skirt ** 0.85)
        hem_wave = 9.8 + 1.2 * np.cos(lx_sk * 0.48) + 0.5 * np.sin(lx_sk * 1.2 + 0.5)
        skirt_in = np.maximum(
            np.abs(lx_sk) - skirt_hw,
            np.maximum(1.0 - ly, ly - hem_wave),
        )
        skirt_cov = 1.0 - smoothstep((skirt_in + 0.22) / 0.55)

        # Subtle seated calves/legs tucked naturally below the ruffled hem
        leg_l = _capsule_dist(lx, ly, -1.6, 8.5, -1.2, 13.5)
        leg_r = _capsule_dist(lx, ly, 1.6, 8.5, 1.2, 13.5)
        legs_cov = 1.0 - smoothstep((np.minimum(leg_l, leg_r) - 0.85) / 0.50)
        legs_cov *= smoothstep((ly - 7.5) / 1.5)

        # --- 4. Neck, head, half-up gathered hair, braided band, side wisps & wavy back locks ---
        neck_in = np.maximum(np.abs(lx) - 1.15, np.maximum(-25.2 - ly, ly + 21.0))
        neck_cov = 1.0 - smoothstep((neck_in + 0.20) / 0.50)

        head_d = np.hypot(lx / 3.3, (ly + 29.2) / 3.7)
        head_cov = 1.0 - smoothstep((head_d - 0.88) / 0.20)

        u_hair = np.clip((ly + 30.0) / 18.0, 0.0, 1.0)
        hair_shift = 0.45 * breeze * (u_hair ** 1.6)
        lx_h = lx - hair_shift

        # Thick rounded upper hair gathering into a lush wavy cascade down mid-back (ly ~ -11.5)
        braid_y = -26.8 + 0.05 * (lx ** 2)
        upper_hw = 3.65 * np.sqrt(np.clip(1.0 - ((ly + 29.2) / 4.2) ** 2, 0.08, 1.0))
        mid_t = np.clip((ly + 26.5) / 15.0, 0.0, 1.0)
        # Lush upper-back drape (4.7 at ly=-23), tapering gently to 3.0 at ly=-14 and curled tips
        lower_hw = 4.75 * (1.0 - 0.42 * (mid_t ** 1.15)) + 0.35 * np.sin(ly * 0.85)
        hair_hw = np.where(ly < -26.5, upper_hw, lower_hw)
        # Distinct tapered, slightly curled lock tips at mid-back
        lock_tips = (
            1.1 * np.cos(lx_h * 1.40)
            + 0.55 * np.sin(lx_h * 2.6 + 0.4)
            - 0.42 * np.abs(lx_h)
        )
        hair_bot = -12.4 + lock_tips
        hair_in = np.maximum(
            np.abs(lx_h) - hair_hw,
            np.maximum(-33.0 - ly, ly - hair_bot),
        )
        main_hair_cov = 1.0 - smoothstep((hair_in + 0.20) / 0.48)

        # Loose side strands flaring delicately outward below the braided band (above shoulders)
        wisp_l1 = _capsule_dist(lx_h, ly, -3.2, -26.0, -5.8, -22.2 - 0.15 * breeze)
        wisp_l2 = _capsule_dist(lx_h, ly, -3.5, -26.3, -6.3, -23.7 - 0.20 * breeze)
        wisp_r1 = _capsule_dist(lx_h, ly, 3.2, -26.0, 5.8, -22.2 + 0.15 * breeze)
        wisp_r2 = _capsule_dist(lx_h, ly, 3.5, -26.3, 6.3, -23.7 + 0.20 * breeze)
        wisp_dist = np.minimum(np.minimum(wisp_l1, wisp_l2), np.minimum(wisp_r1, wisp_r2))
        wisp_r = 0.62 - 0.24 * np.clip((np.abs(lx_h) - 3.2) / 3.2, 0.0, 1.0)
        wisps_cov = 1.0 - smoothstep((wisp_dist - wisp_r) / 0.40)

        hair_cov = np.maximum(main_hair_cov, wisps_cov)

        # Near-black charcoal base + restrained medium/lighter-grey strand & contour highlights
        col_deep = np.array([0.04, 0.04, 0.04], dtype=np.float32)       # #0a0908
        col_char = np.array([0.12, 0.15, 0.20], dtype=np.float32)       # #1c2432 (clean cool charcoal)
        col_mid = np.array([0.20, 0.25, 0.32], dtype=np.float32)        # #2c3749
        col_hi = np.array([0.28, 0.34, 0.43], dtype=np.float32)         # #3f4d63
        col_hair_med = np.array([0.38, 0.45, 0.55], dtype=np.float32)   # #56667e (visible strand ridge)
        col_hair_lt = np.array([0.54, 0.62, 0.72], dtype=np.float32)    # #71829b / #8ea0b8 (braid & crest)

        # Dress shading: deep charcoal interior with subtle dark-grey pleat ridges & waist gather
        dress_cov = np.maximum(torso_cov, np.maximum(hip_cov, skirt_cov))
        pleats = np.clip(np.cos(lx_sk * 1.35 + 0.2 * np.sin(ly * 0.3)), 0.0, 1.0) ** 1.5
        hip_puff = np.exp(-((ly + 4.8) / 3.2) ** 2) * (0.45 + 0.55 * np.cos(lx * 1.1) ** 2)
        waist_seam = np.exp(-((ly + 10.5) / 0.75) ** 2)
        hem_edge = np.exp(-((ly - hem_wave + 0.6) / 0.85) ** 2)

        dress_col = col_deep * (1.0 - 0.58 * pleats[..., None]) + col_mid * (0.58 * pleats[..., None])
        dress_col = dress_col * (1.0 - 0.50 * hip_puff[..., None]) + col_mid * (
            0.50 * hip_puff[..., None]
        )
        dress_col = dress_col * (1.0 - 0.42 * hem_edge[..., None]) + col_mid * (
            0.42 * hem_edge[..., None]
        )
        dress_col = dress_col * (1.0 - 0.80 * waist_seam[..., None]) + col_deep * (
            0.80 * waist_seam[..., None]
        )
        # Subtle shoulder contour
        shoulder_hi = np.exp(-((ly + 20.6) / 1.1) ** 2) * smoothstep((np.abs(lx) - 1.5) / 2.2)
        dress_col = dress_col * (1.0 - 0.60 * shoulder_hi[..., None]) + col_hi * (
            0.60 * shoulder_hi[..., None]
        )

        # Arms & hands: slightly brighter charcoal-grey contour with subtle inner shadow crease by torso
        arm_core = 1.0 - smoothstep(np.minimum(arm_dist, hand_dist) / 0.90)
        arm_col = col_char * (1.0 - 0.72 * arm_core[..., None]) + col_hi * (0.72 * arm_core[..., None])

        # Hair shading:
        # 1) Flowing wavy S-curve locks underneath the braid (deep near-black valleys + distinct grey ridges)
        lock_wave = lx_h * 1.48 + 1.15 * np.sin(ly * 0.45 + 0.25 * lx_h)
        strand_ridge = np.clip(0.5 + 0.5 * np.sin(lock_wave), 0.0, 1.0) ** 1.35
        fine_strand = np.clip(0.5 + 0.5 * np.cos(lx_h * 2.7 - 0.7 * np.sin(ly * 0.60)), 0.0, 1.0) ** 1.5
        # Upper crown gathered strands converging into the braided band
        crown_strands = np.clip(0.5 + 0.5 * np.cos(lx * 2.1 * (1.0 + 0.05 * (ly + 32.0))), 0.0, 1.0) ** 1.4
        lower_mask = smoothstep((ly + 26.8) / 1.4)
        strands = lower_mask * np.clip(0.85 * strand_ridge + 0.38 * fine_strand, 0.0, 1.0) + (
            1.0 - lower_mask
        ) * crown_strands

        # 2) Braided woven hairband wrapping across back of head
        braid_band = np.exp(-((ly - braid_y) / 0.85) ** 2) * (np.abs(lx) <= 3.9)
        braid_weave = 0.5 + 0.5 * np.cos(lx * 2.7 + (ly - braid_y) * 2.3)
        braid_border = (
            np.exp(-((ly - (braid_y - 1.1)) / 0.45) ** 2)
            + np.exp(-((ly - (braid_y + 1.1)) / 0.45) ** 2)
        ) * (np.abs(lx) <= 3.9)

        # 3) Loose side wisps & subtle hair contour to separate flowing locks from back/dress
        wisp_hi = wisps_cov * (1.0 - main_hair_cov) * (1.0 - smoothstep(wisp_dist / 0.65))
        hair_edge = np.clip(main_hair_cov * (1.0 - main_hair_cov) * 4.0, 0.0, 1.0) * smoothstep(
            (ly + 25.0) / 3.0
        )
        # Tapered curl-tip highlight along the wavy bottom edge of the locks
        tip_hi = np.exp(-((ly - hair_bot + 0.7) / 1.1) ** 2) * (main_hair_cov > 0.3)

        hair_col = col_deep * (1.0 - 0.85 * strands[..., None]) + col_hi * (0.85 * strands[..., None])
        # Distinct medium-grey strand sheen along lock peaks (keeping ~80-85% dark valleys/base)
        peak_strand = np.clip((strands - 0.42) / 0.58, 0.0, 1.0)
        hair_col = hair_col * (1.0 - 0.80 * peak_strand[..., None]) + col_hair_med * (
            0.80 * peak_strand[..., None]
        )
        # Subtle light-grey accent on center of main wavy lock curves & curl tips
        lock_crest = np.clip((strands - 0.76) / 0.24, 0.0, 1.0) * lower_mask
        hair_col = hair_col * (1.0 - 0.65 * lock_crest[..., None]) + col_hair_lt * (
            0.65 * lock_crest[..., None]
        )
        hair_col = hair_col * (1.0 - 0.45 * tip_hi[..., None]) + col_hair_med * (
            0.45 * tip_hi[..., None]
        )
        # Subtle edge lift along lower hair contour to separate hair from back/dress
        hair_col = hair_col * (1.0 - 0.65 * hair_edge[..., None]) + col_hair_med * (
            0.65 * hair_edge[..., None]
        )
        # Wisp highlight
        hair_col = hair_col * (1.0 - 0.80 * wisp_hi[..., None]) + col_hair_med * (
            0.80 * wisp_hi[..., None]
        )
        # Crisp dark border framing the woven braid band
        hair_col = hair_col * (1.0 - np.clip(braid_border, 0.0, 0.9)[..., None]) + col_deep * (
            np.clip(braid_border, 0.0, 0.9)[..., None]
        )
        braid_col = col_char * (1.0 - braid_weave[..., None]) + col_hair_lt * braid_weave[..., None]
        hair_col = hair_col * (1.0 - braid_band[..., None]) + braid_col * braid_band[..., None]

        # Composite layers in depth order: legs -> dress -> arms/hands beside dress -> neck/head/hair
        total_cov = np.zeros_like(dress_cov)
        girl_rgb = np.zeros((y_max - y_min, x_max - x_min, 3), dtype=np.float32)

        def layer_over(cov: np.ndarray, col: np.ndarray) -> None:
            nonlocal total_cov, girl_rgb
            a = np.clip(cov, 0.0, 1.0)[..., None]
            girl_rgb = girl_rgb * (1.0 - a) + col * a
            total_cov = np.clip(total_cov + cov * (1.0 - total_cov), 0.0, 1.0)

        layer_over(legs_cov, col_char)
        layer_over(neck_cov, col_mid)
        layer_over(dress_cov, dress_col)
        # Subtle dark crease along inner edge of arms so arms separate cleanly from waist/skirt
        inner_arm_crease = arms_cov * dress_cov * 0.65
        dress_with_crease = girl_rgb * (1.0 - inner_arm_crease[..., None]) + col_deep * (
            inner_arm_crease[..., None]
        )
        girl_rgb = dress_with_crease
        layer_over(arms_cov, arm_col)
        layer_over(np.maximum(head_cov, hair_cov), hair_col)

        # Restrained dark-grey rim & arm-edge lift over dark backgrounds (e.g. dark water/treeline)
        patch = img[y_min:y_max, x_min:x_max]
        bg_lum = 0.30 * patch[..., 0] + 0.59 * patch[..., 1] + 0.11 * patch[..., 2]
        dark_bg = smoothstep((0.36 - bg_lum) / 0.18)
        col_slate_rim = np.array([0.36, 0.42, 0.51], dtype=np.float32)  # #56667e dark slate highlight
        rim = np.clip(total_cov * (1.0 - total_cov) * 4.0, 0.0, 1.0) * dark_bg
        arm_lift = arms_cov * (1.0 - np.maximum(dress_cov, hair_cov)) * 0.50 * dark_bg
        lift = np.clip(rim * 0.78 + arm_lift, 0.0, 0.76)[..., None]
        girl_rgb = girl_rgb * (1.0 - lift) + col_slate_rim * lift

        alpha = (total_cov * 0.96)[..., None]
        img[y_min:y_max, x_min:x_max] = patch * (1.0 - alpha) + girl_rgb * alpha

    def _draw_sparkles(
        self, img: np.ndarray, t_sec: float, strength: float, tint: np.ndarray
    ) -> int:
        if strength <= 0.04:
            return 0
        wave = np.sin(t_sec * self.sp_freq + self.sp_phase)
        cutoff = self.sp_thresh + (1.0 - strength) * 0.90
        active = wave > cutoff
        count = int(active.sum())
        if count == 0:
            return 0

        intens = np.clip((wave[active] - cutoff[active]) / 0.35, 0.0, 1.0) * strength
        ys = self.sp_y[active]
        xs = self.sp_x[active]
        img[ys, xs] = np.clip(img[ys, xs] + intens[:, None] * tint * 0.90, 0.0, 1.0)

        peak = intens > 0.88
        if np.any(peak):
            pys = ys[peak]
            pxs = xs[peak]
            for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                ny = np.clip(pys + dy, 0, GRID_H - 1)
                nx = np.clip(pxs + dx, 0, GRID_W - 1)
                img[ny, nx] = np.clip(img[ny, nx] + 0.18 * tint, 0.0, 1.0)
        return count

    def _draw_falling_leaves(
        self, img: np.ndarray, t_sec: float, fall_amt: float, w_spring: float
    ) -> int:
        """Render falling autumn leaves (and rare gentle summer/spring leaf) and return count."""
        # Keep 4-6 occasional leaves in summer/spring, surging up to ~65 in autumn
        rate = max(0.08, fall_amt)
        active = self.leaf_slot < rate
        if not np.any(active):
            return 0

        idx = np.flatnonzero(active)
        dur = (self.leaf_y1[idx] - self.leaf_y0[idx]) / self.leaf_speed[idx]
        cycle = dur + 1.4
        local_t = np.mod(t_sec + self.leaf_slot[idx] * 9.7, cycle)
        in_flight = local_t < dur
        if not np.any(in_flight):
            return 0

        f_idx = idx[in_flight]
        ft = local_t[in_flight]
        prog = ft / dur[in_flight]
        y = np.round(self.leaf_y0[f_idx] + (self.leaf_y1[f_idx] - self.leaf_y0[f_idx]) * prog).astype(
            np.int32
        )
        sway = self.leaf_sway_amp[f_idx] * np.sin(
            ft * self.leaf_sway_freq[f_idx] + self.leaf_phase[f_idx]
        )
        x = np.round(self.leaf_x0[f_idx] + sway + self.leaf_drift[f_idx] * prog).astype(np.int32)
        valid = (x >= 0) & (x < GRID_W) & (y >= 0) & (y < GRID_H)
        if not np.any(valid):
            return 0

        vx, vy = x[valid], y[valid]
        cols = self.leaf_col[f_idx[valid]]
        if w_spring > 0.3:
            spring_green = np.array([0.58, 0.86, 0.28], dtype=np.float32)
            cols = cols * (1.0 - w_spring) + spring_green * w_spring
        img[vy, vx] = cols
        return int(valid.sum())

    def _draw_snowflakes(self, img: np.ndarray, t_sec: float, snow_amt: float) -> int:
        if snow_amt <= 0.05:
            return 0
        active = self.snow_slot < snow_amt
        if not np.any(active):
            return 0

        idx = np.flatnonzero(active)
        y = np.mod(self.snow_y0[idx] + t_sec * self.snow_speed[idx], float(GRID_H)).astype(np.int32)
        x = np.mod(
            self.snow_x0[idx]
            + self.snow_amp[idx] * np.sin(t_sec * 1.6 + self.snow_phase[idx])
            - t_sec * 2.5,
            float(GRID_W),
        ).astype(np.int32)
        flake_col = np.array([0.95, 0.98, 1.0], dtype=np.float32)
        img[y, x] = img[y, x] * 0.18 + flake_col * 0.82
        return len(idx)

    def render_frame(self, t_sec: float) -> tuple[np.ndarray, np.ndarray, str, int, int, str, float]:
        """Render frame -> (RGB image, season_weights, season, sparkles, particle_count, particle_label, swing_deg)."""
        w, season_name, phase = season_state(t_sec)

        # Seasonal curves derived smoothly from phase in [0, 4)
        # Leaf density: full in summer (0..1), drops in autumn (1.05..2.0), bare in winter, regrows in spring (3.0..3.9)
        if phase < 1.05:
            leafage = 1.0
        elif phase < 2.05:
            leafage = 1.0 - float(smoothstep((phase - 1.05) / 0.95))
        elif phase < 3.05:
            leafage = 0.0
        else:
            leafage = float(smoothstep((phase - 3.05) / 0.85))

        fall_amt = cyclic_window(phase, 0.95, 1.35, 1.80, 2.15)
        litter_amt = cyclic_window(phase, 1.15, 1.65, 2.05, 2.40)
        snow_fall = cyclic_window(phase, 1.90, 2.25, 2.75, 3.05)
        snow_ground = cyclic_window(phase, 1.95, 2.30, 2.80, 3.30)

        theta = SWING_MAX_RAD * math.sin(2.0 * math.pi * t_sec / SWING_PERIOD)
        angle_deg = math.degrees(theta)
        avg_len = SEAT_REST_Y - 25.0
        seat_x = 0.5 * (ROPE_XS[0] + ROPE_XS[1]) + avg_len * math.sin(theta)

        img = np.zeros((GRID_H, GRID_W, 3), dtype=np.float32)

        # --- Sky & hazy distance ---
        sky_top = blend_season(w, COL_SKY_TOP)
        sky_mid = blend_season(w, COL_SKY_MID)
        img[:] = sky_top * (1.0 - self.sky_v) + sky_mid * self.sky_v

        hill_col = blend_season(w, COL_HILL)
        hill_blend = hill_col * (1.0 - 0.44 * self.hill_mist_k) + sky_mid * (0.44 * self.hill_mist_k)
        img[self.far_hill] = hill_blend[self.far_hill]

        sun_strength = float(1.0 - 0.85 * w[2])
        img += self.horizon_glow * np.array([0.09, 0.11, 0.08], dtype=np.float32) * sun_strength

        far_col = blend_season(w, COL_FAR_TREE)
        img[self.far_treeline] = far_col
        if snow_ground > 0.05:
            snow_far = np.array([0.92, 0.96, 1.00], dtype=np.float32)
            img[self.far_snow_cap] = (
                img[self.far_snow_cap] * (1.0 - 0.88 * snow_ground)
                + snow_far * (0.88 * snow_ground)
            )

        # --- Lake water & animated ripples (computed only on water rows) ---
        water_far = blend_season(w, COL_WATER_FAR)
        water_near = blend_season(w, COL_WATER_NEAR)
        water_base = (
            water_far * (1.0 - self.water_depth[..., None])
            + water_near * self.water_depth[..., None]
        )

        wobble = np.round(1.3 * np.sin(self.w_yy * 0.85 + t_sec * 2.1)).astype(np.int32)
        src_x = np.clip(self.w_xx.astype(np.int32) + wobble, 0, GRID_W - 1)
        refl = img[self.refl_src_y, src_x]
        water = water_base * (1.0 - self.refl_k) + refl * 0.85 * self.refl_k

        r1 = sample_bilinear(self.noise_water, self.w_xx * 0.24 + t_sec * 0.35, self.w_yy * 1.45)
        r2 = sample_bilinear(self.noise_water, self.w_xx * 0.42 - t_sec * 0.25, self.w_yy * 2.1 + 5.0)
        rip = 0.65 * r1 + 0.35 * r2
        water *= 0.84 + 0.30 * rip[..., None]

        sun_glint = smoothstep((rip - 0.40) / 0.34) * self.w_sun_core * sun_strength
        sun_tint = blend_season(w, COL_SUN_TINT)
        water = np.clip(
            water + (self.w_sun_core * 0.36 * sun_strength + sun_glint * 0.58)[..., None] * sun_tint,
            0.0,
            1.0,
        )
        img[self.water_y0 : self.water_y1][self.water_slice_mask] = water[self.water_slice_mask]

        # --- Foreground meadow grass, leaf litter, and snow cover ---
        swing_sh = np.exp(-(((XX - seat_x) / 11.5) ** 2 + ((YY - 120.5) / 3.2) ** 2))
        lit_grass = self.grass_base_lit * (1.0 - 0.78 * swing_sh)

        grass_sun = blend_season(w, COL_GRASS_SUN)
        grass_shade = blend_season(w, COL_GRASS_SHADE)
        grass_col = (
            grass_sun * lit_grass[..., None] + grass_shade * (1.0 - lit_grass[..., None])
        ) * self.grass_blades[..., None]
        grass_col[self.grass_edge_mask] *= 0.68

        if litter_amt > 0.02:
            lit_k = litter_amt * 0.85
            grass_col[self.litter_mask] = (
                grass_col[self.litter_mask] * (1.0 - lit_k)
                + self.litter_col[self.litter_mask] * lit_k
            )

        if snow_ground > 0.02:
            # Snow blankets ground & melts patchily in spring
            snow_mask_val = smoothstep((snow_ground - (1.0 - self.melt_noise) * 0.45) / 0.28)
            snow_lit = np.array([0.96, 0.98, 1.00], dtype=np.float32)
            snow_shade = np.array([0.62, 0.71, 0.83], dtype=np.float32)
            snow_sh = 1.0 - 0.65 * swing_sh - 0.20 * (1.0 - self.grass_base_lit)
            snow_col = snow_shade * (1.0 - np.clip(snow_sh, 0.0, 1.0)[..., None]) + snow_lit * np.clip(
                snow_sh, 0.0, 1.0
            )[..., None]
            grass_col = grass_col * (1.0 - snow_mask_val[..., None]) + snow_col * snow_mask_val[..., None]

        img[self.is_grass] = np.clip(grass_col[self.is_grass], 0.0, 1.0)

        # --- Soft multi-ray volumetric sunbeams through leaves ---
        beam_col = blend_season(w, COL_BEAM)
        img = np.clip(img + self.beams[..., None] * beam_col, 0.0, 1.0)

        # --- Water & sun sparkles ---
        sparkle_strength = 0.94 * (0.14 + 0.86 * sun_strength)
        sparkle_count = self._draw_sparkles(img, t_sec, sparkle_strength, sun_tint)

        # --- Pendulum rope swing + sitting girl ---
        self._draw_swing(img, theta, snow_ground, t_sec)

        # --- Willow trunk, branches, & winter twigs ---
        wood_dark = np.array([0.14, 0.09, 0.06], dtype=np.float32)
        wood_lit = np.array([0.34, 0.24, 0.16], dtype=np.float32)
        wood_col = wood_dark * (1.0 - self.wood_shade) + wood_lit * self.wood_shade
        img[self.is_wood] = wood_col[self.is_wood]

        # Gentle wind sway & sunlight shimmer across willow canopy & drooping tendrils
        cr = self.canopy_rows
        wind_wave = np.sin(t_sec * 1.55 + YY[:cr] * 0.10 + XX[:cr] * 0.07)
        sway_shift = int(round(1.1 * math.sin(t_sec * 1.15)))

        if leafage < 0.75:
            twig_vis = 1.0 - leafage
            twig_col = np.array([0.18, 0.13, 0.09], dtype=np.float32)
            img[self.is_twigs] = img[self.is_twigs] * (1.0 - 0.75 * twig_vis) + twig_col * (0.75 * twig_vis)
            tendril_m = self.bare_tendril_mask[:cr]
            if sway_shift != 0:
                tendril_m = np.where(self.sway_depth[:cr] > 0.35, np.roll(tendril_m, sway_shift, axis=1), tendril_m)
            tendril_col = np.array([0.36, 0.34, 0.24], dtype=np.float32)
            img[:cr][tendril_m] = (
                img[:cr][tendril_m] * (1.0 - 0.70 * twig_vis) + tendril_col * (0.70 * twig_vis)
            )

        # --- Willow canopy & hanging vines modulated by seasonal leafage + gentle breeze ---
        if leafage > 0.02:
            leaf_dark = blend_season(w, COL_LEAF_DARK)
            leaf_mid = blend_season(w, COL_LEAF_MID)
            leaf_bright = blend_season(w, COL_LEAF_BRIGHT)

            shimmer = 0.06 * sun_strength * wind_wave
            luma_c = np.clip(self.leaf_luma[:cr] + shimmer, 0.0, 1.0)
            t1 = smoothstep(luma_c / 0.52)[..., None]
            t2 = smoothstep((luma_c - 0.48) / 0.44)[..., None]
            leaf_col = leaf_dark * (1.0 - t1) + leaf_mid * t1
            leaf_col = leaf_col * (1.0 - t2) + leaf_bright * t2

            f_base = self.foliage_base[:cr]
            if sway_shift != 0:
                f_base = np.where(self.sway_depth[:cr] > 0.32, np.roll(f_base, sway_shift, axis=1), f_base)
            # Thin out leaves progressively as leafage drops in autumn / regrows in spring
            keep_mask = self.foliage_order[:cr] < (0.15 + 0.85 * leafage)
            foliage_alpha = np.where(keep_mask, f_base * (0.35 + 0.65 * leafage), 0.0)
            foliage_mask = foliage_alpha > 0.18
            a = smoothstep((foliage_alpha - 0.18) / 0.32)[..., None]
            a = np.where(self.is_wood[:cr, :, None], a * 0.62, a)
            img[:cr][foliage_mask] = (
                img[:cr][foliage_mask] * (1.0 - a[foliage_mask]) + leaf_col[foliage_mask] * a[foliage_mask]
            )

        # Bright sky burst halos inside upper-left canopy gaps (fade in overcast winter)
        burst_tint = sky_mid * 0.85 + np.array([0.15, 0.15, 0.10], dtype=np.float32)
        img = np.clip(
            img + (self.burst1 * 0.32 + self.burst2 * 0.24)[..., None] * burst_tint * sun_strength,
            0.0,
            1.0,
        )

        # --- Falling leaves or winter snowflakes ---
        if snow_fall > 0.25:
            particle_count = self._draw_snowflakes(img, t_sec, snow_fall)
            particle_label = "flakes"
        else:
            particle_count = self._draw_falling_leaves(img, t_sec, fall_amt, float(w[3]))
            particle_label = "leaves"

        return np.clip(img, 0.0, 1.0), w, season_name, sparkle_count, particle_count, particle_label, angle_deg


# 6-pixel-tall proportional bold pixel font for 136x152 dot-matrix lyric rendering
PIXEL_FONT_6: dict[str, tuple[str, ...]] = {
    "A": (".##.", "#..#", "####", "#..#", "#..#", "#..#"),
    "B": ("###.", "#..#", "###.", "#..#", "#..#", "###."),
    "C": (".###", "#...", "#...", "#...", "#...", ".###"),
    "D": ("###.", "#..#", "#..#", "#..#", "#..#", "###."),
    "E": ("####", "#...", "###.", "#...", "#...", "####"),
    "F": ("####", "#...", "###.", "#...", "#...", "#..."),
    "G": (".###", "#...", "#.##", "#..#", "#..#", ".###"),
    "H": ("#..#", "#..#", "####", "#..#", "#..#", "#..#"),
    "I": ("###", ".#.", ".#.", ".#.", ".#.", "###"),
    "J": ("..##", "...#", "...#", "#..#", "#..#", ".##."),
    "K": ("#..#", "#.#.", "##..", "#.#.", "#..#", "#..#"),
    "L": ("#...", "#...", "#...", "#...", "#...", "####"),
    "M": ("#...#", "##.##", "#.#.#", "#...#", "#...#", "#...#"),
    "N": ("#..#", "##.#", "#.##", "#..#", "#..#", "#..#"),
    "O": (".##.", "#..#", "#..#", "#..#", "#..#", ".##."),
    "P": ("###.", "#..#", "###.", "#...", "#...", "#..."),
    "Q": (".##.", "#..#", "#..#", "#.##", ".###", "...#"),
    "R": ("###.", "#..#", "###.", "#.#.", "#..#", "#..#"),
    "S": (".###", "#...", ".##.", "...#", "...#", "###."),
    "T": ("###", ".#.", ".#.", ".#.", ".#.", ".#."),
    "U": ("#..#", "#..#", "#..#", "#..#", "#..#", ".##."),
    "V": ("#..#", "#..#", "#..#", "#..#", ".##.", ".##."),
    "W": ("#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"),
    "X": ("#..#", "#..#", ".##.", ".##.", "#..#", "#..#"),
    "Y": ("#..#", "#..#", ".##.", ".#..", ".#..", ".#.."),
    "Z": ("####", "..#.", ".#..", "#...", "#...", "####"),
    "a": ("....", ".###", "...#", ".###", "#..#", ".###"),
    "b": ("#...", "#...", "###.", "#..#", "#..#", "###."),
    "c": ("....", ".###", "#...", "#...", "#...", ".###"),
    "d": ("...#", "...#", ".###", "#..#", "#..#", ".###"),
    "e": ("....", ".##.", "#..#", "####", "#...", ".###"),
    "f": (".##", "#..", "###", "#..", "#..", "#.."),
    "g": ("....", ".###", "#..#", ".###", "...#", "###."),
    "h": ("#...", "#...", "###.", "#..#", "#..#", "#..#"),
    "i": ("#", ".", "#", "#", "#", "#"),
    "j": (".#", "..", ".#", ".#", "#.", ".#"),
    "k": ("#..", "#.#", "##.", "#.#", "#.#", "#.#"),
    "l": ("#.", "#.", "#.", "#.", "#.", ".#"),
    "m": (".....", ".#.#.", "#.#.#", "#.#.#", "#...#", "#...#"),
    "n": ("....", "###.", "#..#", "#..#", "#..#", "#..#"),
    "o": ("....", ".##.", "#..#", "#..#", "#..#", ".##."),
    "p": ("....", "###.", "#..#", "###.", "#...", "#..."),
    "q": ("....", ".###", "#..#", ".###", "...#", "...#"),
    "r": ("...", ".##", "#..", "#..", "#..", "#.."),
    "s": ("....", ".###", "#...", ".##.", "...#", "###."),
    "t": (".#.", "###", ".#.", ".#.", ".#.", "..#"),
    "u": ("....", "#..#", "#..#", "#..#", "#..#", ".###"),
    "v": ("....", "#..#", "#..#", "#..#", ".##.", ".##."),
    "w": (".....", "#...#", "#.#.#", "#.#.#", ".#.#.", ".#.#."),
    "x": ("....", "#..#", ".##.", ".##.", "#..#", "#..#"),
    "y": ("....", "#..#", "#..#", ".###", "...#", "###."),
    "z": ("....", "####", "..#.", ".#..", "#...", "####"),
    "'": ("#", "#", ".", ".", ".", "."),
    ",": ("..", "..", "..", "..", ".#", "#."),
    ".": (".", ".", ".", ".", ".", "#"),
    "!": ("#", "#", "#", "#", ".", "#"),
    "?": (".##.", "#..#", "..#.", ".#..", "....", ".#.."),
    " ": ("..", "..", "..", "..", "..", ".."),
}


def render_pixel_text_mask(lines: list[str], y_bottom: int = 139) -> np.ndarray:
    """Render 1 or 2 centered lines of 6px pixel text into a (GRID_H, GRID_W) float32 mask."""
    mask = np.zeros((GRID_H, GRID_W), dtype=np.float32)
    line_h = 6
    line_gap = 2
    n_lines = min(2, len(lines))
    total_h = n_lines * line_h + max(0, n_lines - 1) * line_gap
    y0 = y_bottom - total_h

    for li, text in enumerate(lines[:2]):
        glyphs = [PIXEL_FONT_6.get(ch, PIXEL_FONT_6[" "]) for ch in text]
        widths = [len(g[0]) for g in glyphs]
        total_w = sum(widths) + max(0, len(widths) - 1)
        x_cur = (GRID_W - total_w) // 2
        y_cur = y0 + li * (line_h + line_gap)
        for g, gw in zip(glyphs, widths):
            for ry, row in enumerate(g):
                yy = y_cur + ry
                if 0 <= yy < GRID_H:
                    for rx, ch in enumerate(row):
                        if ch == "#":
                            xx = x_cur + rx
                            if 0 <= xx < GRID_W:
                                mask[yy, xx] = 1.0
            x_cur += gw + 1
    return mask


def probe_audio_duration(audio_path: Path, fallback_sec: float = 34.08) -> float:
    """Measure exact decoded audio stream duration in seconds via ffmpeg."""
    if not audio_path.exists():
        return fallback_sec
    try:
        import imageio_ffmpeg

        ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
        proc = subprocess.run(
            [
                ffmpeg_exe,
                "-i",
                str(audio_path),
                "-map",
                "0:a:0",
                "-f",
                "f32le",
                "-ac",
                "2",
                "-ar",
                "48000",
                "pipe:1",
            ],
            capture_output=True,
            check=False,
        )
        n_samples = len(proc.stdout) // 8
        if n_samples > 0:
            return n_samples / 48000.0
    except Exception:
        pass
    return fallback_sec


# Seasonal lyric color palettes: (summer, autumn, winter, spring)
LYRIC_CORE_COLS = (
    (1.00, 0.98, 0.89),  # Summer: warm ivory / bright cream
    (0.99, 0.96, 0.87),  # Autumn: pale warm ivory / soft champagne
    (0.91, 0.95, 1.00),  # Winter: soft icy white / very pale blue-white
    (1.00, 0.95, 0.97),  # Spring: bright warm white / very pale pink-white
)
LYRIC_GLOW_COLS = (
    (0.99, 0.89, 0.53),  # Summer: slight golden glow
    (0.97, 0.79, 0.36),  # Autumn: subtle amber/golden glow
    (0.81, 0.89, 0.99),  # Winter: subtle cool-white glow
    (0.96, 0.78, 0.85),  # Spring: subtle soft-pink glow
)


class LyricOverlay:
    """Pre-renders dot-matrix lyric masks and blends season-adaptive high-contrast colors."""

    def __init__(self, config_path: Path) -> None:
        self.entries: list[dict] = []
        if config_path.exists():
            data = json.loads(config_path.read_text(encoding="utf-8"))
            raw_entries = data.get("lyrics", [])
        else:
            raw_entries = []

        for item in raw_entries:
            lines = item.get("display_lines") or [item["text"]]
            mask = render_pixel_text_mask(lines, y_bottom=142)
            # Directional 1px drop-shadow (down & down-right) without filling interior gaps
            sh_down = np.roll(mask, 1, axis=0)
            sh_diag = np.roll(np.roll(mask, 1, axis=0), 1, axis=1)
            sh_right = np.roll(mask, 1, axis=1)
            shadow = np.clip(
                np.maximum(sh_diag, np.maximum(sh_down * 0.88, sh_right * 0.58)) - mask,
                0.0,
                1.0,
            )
            # Subtle 1px glow aura around glyphs + wider soft local contrast cloud for bright snow
            aura = box_blur_rgb(mask[..., None], 1)[..., 0]
            aura = np.clip(aura - mask * 0.65 - shadow * 0.5, 0.0, 1.0)
            soft_cloud = np.clip(box_blur_rgb(mask[..., None], 2)[..., 0] * 1.6, 0.0, 1.0)
            region_mask = (mask > 0.1) | (shadow > 0.1)
            self.entries.append(
                {
                    "start": float(item["start"]),
                    "end": float(item["end"]),
                    "mask": mask,
                    "shadow": shadow,
                    "aura": aura,
                    "soft_cloud": soft_cloud,
                    "region_mask": region_mask,
                }
            )

    def apply(
        self,
        img: np.ndarray,
        audio_t: float | None,
        season_weights: np.ndarray,
    ) -> None:
        """Composite active lyric mask with smooth seasonal color and background-contrast adaptation."""
        if audio_t is None or not self.entries:
            return
        fade_in = 0.22
        fade_out = 0.25
        for entry in self.entries:
            s, e = entry["start"], entry["end"]
            if s <= audio_t <= e:
                a_in = float(smoothstep((audio_t - s) / fade_in))
                a_out = float(smoothstep((e - audio_t) / fade_out))
                alpha = min(a_in, a_out)
                if alpha <= 0.01:
                    return

                core_col = blend_season(season_weights, LYRIC_CORE_COLS)
                glow_col = blend_season(season_weights, LYRIC_GLOW_COLS)

                # Evaluate actual background brightness behind the lyric region
                bg_lum_map = 0.30 * img[..., 0] + 0.59 * img[..., 1] + 0.11 * img[..., 2]
                bg_lum_p85 = float(np.percentile(bg_lum_map[entry["region_mask"]], 85))
                contrast_need = float(smoothstep((bg_lum_p85 - 0.38) / 0.42))

                core_lum = float(0.30 * core_col[0] + 0.59 * core_col[1] + 0.11 * core_col[2])
                if bg_lum_p85 > 0.45 and (core_lum - bg_lum_p85) < 0.32:
                    core_col = np.clip(core_col * 1.06, 0.0, 1.0)

                # Local per-pixel luminance scaling so shadows deepen smoothly over snow/bright grass
                local_dark = np.clip((bg_lum_map - 0.15) / 0.65, 0.38, 1.0)
                sh_strength = (0.58 + 0.36 * contrast_need) * local_dark
                # Organic glyph-shaped contrast tint only when background is very bright (e.g. winter snow)
                bright_bg = float(smoothstep((bg_lum_p85 - 0.68) / 0.20))
                if bright_bg > 0.01:
                    cloud_k = (entry["soft_cloud"] * (0.48 * bright_bg * alpha))[..., None]
                    img *= 1.0 - cloud_k

                img *= 1.0 - (entry["shadow"] * sh_strength * alpha)[..., None]

                aura = (entry["aura"] * ((0.26 - 0.12 * bright_bg) * alpha))[..., None]
                img += aura * glow_col

                m = (entry["mask"] * (0.98 * alpha))[..., None]
                img[:] = img * (1.0 - m) + core_col * m
                np.clip(img, 0.0, 1.0, out=img)
                return


def export_mp4(
    scene: LakesideScene,
    renderer: DotMatrixRenderer,
    lyrics: LyricOverlay,
    audio_path: Path,
    output_mp4: Path,
    duration_sec: float,
) -> None:
    """Render exact 30 fps frames and mux with original audio via ffmpeg."""
    import imageio_ffmpeg

    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    n_frames = int(math.ceil(duration_sec * FPS))
    surf = pygame.Surface((WIN_W, WIN_H))

    cmd = [
        ffmpeg_exe,
        "-y",
        "-f",
        "rawvideo",
        "-vcodec",
        "rawvideo",
        "-s",
        f"{WIN_W}x{WIN_H}",
        "-pix_fmt",
        "rgb24",
        "-r",
        str(FPS),
        "-i",
        "-",
        "-i",
        str(audio_path),
        "-map",
        "0:v:0",
        "-map",
        "1:a:0",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-crf",
        "18",
        "-c:a",
        "aac",
        "-ar",
        "48000",
        "-ac",
        "2",
        "-b:a",
        "192k",
        "-movflags",
        "+faststart",
        "-shortest",
        str(output_mp4),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
    assert proc.stdin is not None
    try:
        for i in range(n_frames):
            t_sec = i / float(FPS)
            frame_rgb, season_w, _season, _sparkles, _p_count, _p_label, _angle_deg = (
                scene.render_frame(t_sec)
            )
            lyrics.apply(frame_rgb, t_sec, season_w)
            renderer.render_to_surface(frame_rgb, surf)
            raw = pygame.image.tobytes(surf, "RGB")
            proc.stdin.write(raw)
        proc.stdin.close()
        ret = proc.wait()
        if ret != 0:
            raise RuntimeError(f"ffmpeg failed ({ret})")
    finally:
        if proc.poll() is None:
            proc.kill()


def main() -> None:
    parser = argparse.ArgumentParser(description="Lakeside animated dot-matrix scene")
    parser.add_argument("--screenshot", type=str, default="", help="Save a single frame PNG and exit")
    parser.add_argument("--time", type=float, default=0.0, help="Start/screenshot time in seconds")
    parser.add_argument("--export-mp4", type=str, default="", help="Export synchronized MP4 and exit")
    parser.add_argument("--no-audio", action="store_true", help="Run without audio playback")
    args = parser.parse_args()

    if args.screenshot or args.export_mp4:
        os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

    pygame.init()
    screen = pygame.display.set_mode((WIN_W, WIN_H))
    pygame.display.set_caption("lakeside.py")
    clock = pygame.time.Clock()

    base_dir = Path(__file__).resolve().parent
    audio_path = base_dir / AUDIO_FILE
    lyrics_path = base_dir / LYRICS_FILE

    scene = LakesideScene()
    renderer = DotMatrixRenderer()
    lyrics = LyricOverlay(lyrics_path)
    audio_duration = probe_audio_duration(audio_path)

    if args.screenshot:
        frame_rgb, season_w, _season, _sparkles, _p_count, _p_label, _angle_deg = (
            scene.render_frame(args.time)
        )
        lyrics.apply(frame_rgb, args.time, season_w)
        renderer.render_to_surface(frame_rgb, screen)
        pygame.image.save(screen, args.screenshot)
        pygame.quit()
        return

    if args.export_mp4:
        export_mp4(scene, renderer, lyrics, audio_path, Path(args.export_mp4), audio_duration)
        pygame.quit()
        return

    audio_end_event = pygame.USEREVENT + 1
    audio_active = False
    if not args.no_audio and audio_path.exists():
        pygame.mixer.init(frequency=48000, channels=2)
        pygame.mixer.music.load(str(audio_path))
        pygame.mixer.music.set_endevent(audio_end_event)
        pygame.mixer.music.play(start=args.time if args.time > 0.0 else 0.0)
        audio_active = True

    running = True
    t_sec = args.time
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT or (
                event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE
            ):
                running = False
            elif audio_active and event.type == audio_end_event:
                running = False

        if not running:
            break

        if audio_active:
            pos_ms = pygame.mixer.music.get_pos()
            if pos_ms < 0 or not pygame.mixer.music.get_busy():
                break
            audio_t = args.time + pos_ms / 1000.0
            if audio_t >= audio_duration:
                break
            t_sec = audio_t
        else:
            if t_sec >= audio_duration:
                break

        frame_rgb, season_w, _season, _sparkles, _p_count, _p_label, _angle_deg = (
            scene.render_frame(t_sec)
        )
        lyrics.apply(frame_rgb, t_sec, season_w)
        renderer.render_to_surface(frame_rgb, screen)
        pygame.display.flip()

        if not audio_active:
            t_sec += 1.0 / FPS
        clock.tick(FPS)

    if pygame.mixer.get_init():
        pygame.mixer.music.stop()
        pygame.mixer.music.unload()
        pygame.mixer.quit()
    pygame.quit()


if __name__ == "__main__":
    main()
