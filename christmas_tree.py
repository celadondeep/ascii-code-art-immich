"""Procedural 3D colored ASCII Christmas tree animation engine (leo.code.art style).

Uses an analytic 3D rotating layered-bough spruce model evaluated directly per ASCII cell
(zero gaps, crisp 3D silhouettes, 40-60 FPS in pure NumPy) combined with z-buffered 3D
spiral fairy-light ribbons, jewel ornaments, a blazing golden star, distant glowing horizon,
shimmering snowy light reflection, and delicate 3-layer parallax snow.
"""

from __future__ import annotations

from dataclasses import dataclass
import math
import numpy as np


# Curated glyph set combining smooth luminance density with expressive element symbols.
# Indices:
#  0:' '  1:'.'  2:','  3:':'  4:'-'  5:'='  6:'+'  7:'*'
#  8:'/'  9:'\\' 10:'^' 11:'o' 12:'O' 13:'#' 14:'%' 15:'@'
GLYPH_SET: str = " .,:;-=+*/\\^oO#%@".replace(";", "")

IDX_SPACE = 0
IDX_DOT = 1
IDX_COMMA = 2
IDX_COLON = 3
IDX_DASH = 4
IDX_EQ = 5
IDX_PLUS = 6
IDX_STAR = 7
IDX_SLASH = 8
IDX_BSLASH = 9
IDX_CARET = 10
IDX_SMALL_O = 11
IDX_BIG_O = 12
IDX_HASH = 13
IDX_PCT = 14
IDX_AT = 15

# Smooth atmospheric ramp indices for sky/water/ground gradients.
SKY_RAMP = np.array([IDX_SPACE, IDX_DOT, IDX_COLON, IDX_DASH, IDX_EQ, IDX_PLUS], dtype=np.uint8)
FOLIAGE_RAMP = np.array([IDX_COLON, IDX_DASH, IDX_EQ, IDX_PLUS, IDX_CARET, IDX_STAR, IDX_HASH, IDX_PCT, IDX_AT], dtype=np.uint8)


@dataclass(frozen=True)
class ThemePalette:
    name: str
    sky_top: tuple[float, float, float]
    sky_mid: tuple[float, float, float]
    sky_horizon: tuple[float, float, float]
    aurora_a: tuple[float, float, float]
    aurora_b: tuple[float, float, float]
    foliage_deep: tuple[float, float, float]
    foliage_mid: tuple[float, float, float]
    foliage_bright: tuple[float, float, float]
    foliage_frost: tuple[float, float, float]
    garland_core: tuple[float, float, float]
    garland_halo: tuple[float, float, float]
    star_core: tuple[float, float, float]
    star_halo: tuple[float, float, float]
    ornaments: tuple[tuple[float, float, float], ...]
    snow_far: tuple[float, float, float]
    snow_near: tuple[float, float, float]
    ground_dark: tuple[float, float, float]
    ground_snow: tuple[float, float, float]
    trunk_dark: tuple[float, float, float]
    trunk_lit: tuple[float, float, float]


THEMES: dict[str, ThemePalette] = {
    "classic": ThemePalette(
        name="Classic Emerald & Gold",
        sky_top=(8, 12, 26),
        sky_mid=(16, 26, 52),
        sky_horizon=(36, 48, 82),
        aurora_a=(22, 108, 112),
        aurora_b=(56, 72, 148),
        foliage_deep=(12, 46, 34),
        foliage_mid=(26, 118, 72),
        foliage_bright=(68, 186, 114),
        foliage_frost=(168, 224, 198),
        garland_core=(255, 246, 206),
        garland_halo=(255, 178, 62),
        star_core=(255, 252, 232),
        star_halo=(255, 196, 76),
        ornaments=(
            (255, 42, 68),    # vivid crimson ruby
            (255, 214, 48),   # blazing festive gold
            (58, 204, 255),   # electric ice sapphire
            (255, 68, 196),   # festive berry magenta
            (255, 136, 36),   # warm tangerine amber
            (255, 250, 255),  # gleaming pearl white
        ),
        snow_far=(156, 184, 226),
        snow_near=(245, 250, 255),
        ground_dark=(22, 34, 60),
        ground_snow=(122, 152, 198),
        trunk_dark=(58, 36, 22),
        trunk_lit=(124, 78, 44),
    ),
    "frost": ThemePalette(
        name="Midnight Frost & Silver",
        sky_top=(6, 11, 28),
        sky_mid=(14, 30, 66),
        sky_horizon=(34, 62, 112),
        aurora_a=(36, 144, 176),
        aurora_b=(96, 82, 188),
        foliage_deep=(14, 42, 68),
        foliage_mid=(36, 108, 152),
        foliage_bright=(108, 192, 228),
        foliage_frost=(222, 246, 255),
        garland_core=(248, 253, 255),
        garland_halo=(116, 206, 255),
        star_core=(250, 254, 255),
        star_halo=(146, 218, 255),
        ornaments=(
            (114, 218, 255),
            (246, 250, 255),
            (196, 162, 255),
            (255, 222, 148),
        ),
        snow_far=(160, 196, 238),
        snow_near=(246, 252, 255),
        ground_dark=(20, 38, 72),
        ground_snow=(146, 186, 232),
        trunk_dark=(46, 42, 58),
        trunk_lit=(96, 88, 114),
    ),
    "hearth": ThemePalette(
        name="Warm Hearth & Ruby",
        sky_top=(14, 8, 18),
        sky_mid=(34, 18, 36),
        sky_horizon=(74, 38, 48),
        aurora_a=(136, 52, 66),
        aurora_b=(98, 56, 110),
        foliage_deep=(22, 48, 28),
        foliage_mid=(48, 118, 58),
        foliage_bright=(116, 178, 84),
        foliage_frost=(238, 198, 134),
        garland_core=(255, 246, 204),
        garland_halo=(255, 138, 46),
        star_core=(255, 250, 224),
        star_halo=(255, 176, 62),
        ornaments=(
            (255, 68, 72),
            (255, 198, 68),
            (255, 128, 54),
            (255, 238, 196),
        ),
        snow_far=(204, 172, 182),
        snow_near=(255, 244, 236),
        ground_dark=(42, 26, 38),
        ground_snow=(164, 134, 148),
        trunk_dark=(68, 38, 22),
        trunk_lit=(142, 84, 44),
    ),
}


def _smoothstep(edge0: float, edge1: float, x: float) -> float:
    if edge1 <= edge0:
        return 1.0 if x >= edge1 else 0.0
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def _smoothstep_arr(edge0: np.ndarray | float, edge1: np.ndarray | float, x: np.ndarray | float) -> np.ndarray:
    t = np.clip((x - edge0) / np.maximum(edge1 - edge0, 1e-5), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


class ChristmasTreeScene:
    """Procedural 3D ASCII Christmas tree generator with 5-stage self-decorating story."""

    def __init__(
        self,
        cols: int = 112,
        rows: int = 116,
        loop_seconds: float = 24.0,
        theme: str = "classic",
        seed: int = 2026,
        char_aspect: float = 0.58,
        story_mode: bool = True,
    ) -> None:
        self.cols = int(cols)
        self.rows = int(rows)
        self.loop_seconds = float(loop_seconds)
        self.char_aspect = float(char_aspect)
        self.story_mode = bool(story_mode)
        self.ramp = GLYPH_SET
        self.ramp_len = len(self.ramp)
        self.theme_key = theme if theme in THEMES else "classic"
        self.palette = THEMES[self.theme_key]
        self.rng = np.random.default_rng(seed)

        # Normalized screen coordinates: x in [-1, 1], y in [-1, 1] (top=+1, bottom=-1).
        xs = np.linspace(-1.0, 1.0, self.cols, dtype=np.float32)
        ys = np.linspace(1.0, -1.0, self.rows, dtype=np.float32)
        self.grid_x, self.grid_y = np.meshgrid(xs, ys)
        self.aspect = (self.cols * self.char_aspect) / max(1.0, float(self.rows))

        # Aspect-corrected horizontal coordinate so circles/cones stay true in any window shape.
        self.wx = self.grid_x * self.aspect
        self.wy = self.grid_y

        # Tree vertical geometry in world y coordinates:
        #   ground/horizon at y = -0.56, trunk bottom at -0.60, foliage from -0.49 to +0.69, star at +0.74.
        self.horizon_y = -0.56
        self.ground_row = int(round((1.0 - self.horizon_y) * 0.5 * (self.rows - 1)))
        self.tree_bot = -0.49
        self.tree_top = 0.69
        self.tree_height = self.tree_top - self.tree_bot
        self.tree_base_r = min(0.49, 0.74 * self.aspect)
        self.star_y = self.tree_top + 0.055

        # Precompute subtle per-cell organic noise for pine needles & sky texture.
        self.cell_noise = self.rng.uniform(0.0, 1.0, size=(self.rows, self.cols)).astype(np.float32)

        self._build_sky_and_horizon()
        self._build_garlands_and_ornaments()
        self._build_snow()

    def set_theme(self, theme: str) -> None:
        if theme in THEMES:
            self.theme_key = theme
            self.palette = THEMES[theme]

    def _build_sky_and_horizon(self) -> None:
        n_stars = max(90, int(self.cols * self.rows * 0.010))
        self.star_r = self.rng.integers(0, max(2, self.ground_row - 5), size=n_stars)
        self.star_c = self.rng.integers(0, self.cols, size=n_stars)
        self.star_phase = self.rng.uniform(0.0, 2.0 * math.pi, size=n_stars).astype(np.float32)
        self.star_speed = self.rng.choice([1.0, 2.0, 3.0], size=n_stars).astype(np.float32)
        self.star_amp = self.rng.uniform(0.45, 1.0, size=n_stars).astype(np.float32)
        self.star_tint = self.rng.uniform(0.0, 1.0, size=n_stars).astype(np.float32)

        # Distant mountain/forest treeline silhouette along the horizon.
        x_norm = np.linspace(-1.0, 1.0, self.cols, dtype=np.float32)
        hills = (
            0.052 * np.sin(x_norm * 3.0 + 0.7)
            + 0.028 * np.cos(x_norm * 7.2 - 1.0)
            + 0.015 * np.sin(x_norm * 18.0 + 2.1)
        )
        center_dip = -0.042 * np.exp(-((x_norm / 0.50) ** 2))
        pines = 0.014 * np.abs(np.sin(x_norm * 62.0 + 0.3))
        self.treeline_y = (self.horizon_y + 0.068 + hills + center_dip + pines).astype(np.float32)

        # Warm glowing distant village / skyline lights right along the horizon.
        n_city = max(36, self.cols // 2)
        self.city_c = self.rng.integers(0, self.cols, size=n_city)
        self.city_r = np.clip(
            self.ground_row - self.rng.integers(0, 3, size=n_city),
            0,
            self.rows - 1,
        )
        self.city_phase = self.rng.uniform(0.0, 2.0 * math.pi, size=n_city).astype(np.float32)
        self.city_warm = self.rng.uniform(0.25, 1.0, size=n_city).astype(np.float32)

    def _tree_radius_at(self, u: np.ndarray, theta: np.ndarray) -> np.ndarray:
        """Analytic radius of the lush multi-tiered spruce tree at height u in [0, 1] and angle theta."""
        # Classic graceful conifer taper (slightly flared skirt, slender graceful tip).
        cone = self.tree_base_r * ((1.0 - u) ** 0.90) + 0.016 * (1.0 - u)
        # 8 overlapping bough tiers with sawtooth-like drooping profile.
        n_tiers = 8.0
        tier_pos = (u * n_tiers) % 1.0
        # Wider at the bottom edge of each bough tier, tucked slightly under the next tier.
        tier_flare = 0.80 + 0.30 * ((1.0 - tier_pos) ** 1.25)
        # Organic pine branch lobes around the circumference (tier-shifted so branches stagger).
        tier_idx = np.floor(u * n_tiers)
        lobe = 1.0 + 0.085 * np.cos(7.0 * theta + tier_idx * 1.45) + 0.045 * np.sin(13.0 * theta - tier_idx * 0.9)
        return cone * tier_flare * lobe

    def _build_garlands_and_ornaments(self) -> None:
        """Build 3D glowing double-helix fairy-light ribbons and jewel ornaments hugging the tree surface."""
        # Two warm golden fairy light ribbons spiraling gracefully around the 3D tree.
        gx, gy, gz, gu, gph, gfr, grib = [], [], [], [], [], [], []
        for ribbon_idx, (turns, phase_off, n_bulbs) in enumerate([
            (6.0, 0.0, 280),
            (5.0, math.pi, 200),
        ]):
            u = np.linspace(0.025, 0.965, n_bulbs, dtype=np.float32)
            theta = u * turns * 2.0 * math.pi + phase_off
            # Graceful catenary swag between pine boughs.
            sag = -0.014 * np.abs(np.sin(theta * 3.5)) * (1.0 - u)
            r = self._tree_radius_at(u, theta) * 1.025
            gx.append(r * np.cos(theta))
            gy.append(self.tree_bot + u * self.tree_height + sag)
            gz.append(r * np.sin(theta))
            gu.append(u)
            gph.append(self.rng.uniform(0.0, 2.0 * math.pi, size=n_bulbs).astype(np.float32))
            gfr.append(self.rng.choice([2.0, 3.0, 4.0], size=n_bulbs).astype(np.float32))
            grib.append(np.full(n_bulbs, float(ribbon_idx), dtype=np.float32))

        self.gar_x = np.concatenate(gx)
        self.gar_y = np.concatenate(gy)
        self.gar_z = np.concatenate(gz)
        self.gar_u = np.concatenate(gu)
        self.gar_phase = np.concatenate(gph)
        self.gar_freq = np.concatenate(gfr)
        self.gar_ribbon = np.concatenate(grib)

        # Harmoniously distributed gleaming festive bauble ornaments (golden-angle spiral).
        n_orn = 48
        idx = np.arange(n_orn, dtype=np.float32)
        u_orn = 0.06 + 0.82 * (1.0 - np.sqrt(1.0 - (idx + 0.5) / n_orn))
        theta_orn = idx * 2.3999632 + self.rng.uniform(-0.10, 0.10, size=n_orn).astype(np.float32)
        r_orn = self._tree_radius_at(u_orn, theta_orn) * 0.88
        self.orn_x = r_orn * np.cos(theta_orn)
        self.orn_y = self.tree_bot + u_orn * self.tree_height
        self.orn_z = r_orn * np.sin(theta_orn)
        self.orn_u = ((u_orn - 0.06) / 0.82).astype(np.float32)  # normalized [0, 1] bottom->top
        self.orn_big = u_orn < 0.72
        self.orn_cidx = np.arange(n_orn, dtype=np.int32)
        self.orn_phase = self.rng.uniform(0.0, 2.0 * math.pi, size=n_orn).astype(np.float32)

    def _build_snow(self) -> None:
        """Three-layer parallax drifting snow with staggered Act-1 emergence and seamless loop."""
        n_snow = max(145, int(self.cols * self.rows * 0.014))
        self.snow_x0 = self.rng.uniform(0.0, float(self.cols), size=n_snow).astype(np.float32)
        self.snow_y0 = self.rng.uniform(0.0, float(self.rows), size=n_snow).astype(np.float32)
        self.snow_depth = self.rng.uniform(0.10, 1.0, size=n_snow).astype(np.float32)
        # Staggered appearance order so snowflakes gradually fill the sky during Act 1.
        self.snow_appear = self.rng.uniform(0.0, 0.92, size=n_snow).astype(np.float32)
        # Integer vertical wraps per loop guarantee exact seamless loop.
        self.snow_vy = np.where(self.snow_depth > 0.68, 2.0, 1.0).astype(np.float32) * float(self.rows)
        self.snow_vx = (
            self.rng.choice([-1.0, 0.0, 1.0], size=n_snow, p=[0.15, 0.25, 0.60])
            * float(self.cols)
            * 0.25
        ).astype(np.float32)
        self.snow_sway_amp = (1.1 + 2.4 * self.snow_depth).astype(np.float32)
        self.snow_sway_freq = self.rng.choice([1.0, 2.0], size=n_snow).astype(np.float32)
        self.snow_phase = self.rng.uniform(0.0, 2.0 * math.pi, size=n_snow).astype(np.float32)

    def _project_world(
        self,
        x: np.ndarray,
        y: np.ndarray,
        z: np.ndarray,
        rot: float,
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Rotate 3D points around Y and project to (col, row, depth_z) matching the analytic tree."""
        ca, sa = math.cos(rot), math.sin(rot)
        rx = x * ca + z * sa
        rz = -x * sa + z * ca

        # Orthographic match with the analytic tree surface so garlands & ornaments hug the boughs exactly.
        sx = rx / max(0.25, self.aspect)
        sy = y

        col = np.round((sx + 1.0) * 0.5 * (self.cols - 1)).astype(np.int32)
        row = np.round((1.0 - sy) * 0.5 * (self.rows - 1)).astype(np.int32)
        return col, row, rz

    def render_frame(self, t: float) -> tuple[np.ndarray, np.ndarray]:
        """Compute one full colored ASCII frame at time `t` seconds."""
        pal = self.palette
        u_loop = (t % self.loop_seconds) / self.loop_seconds
        tau = 2.0 * math.pi * u_loop
        rot = tau  # Full smooth 360-degree turn per loop.

        # ------------------------------------------------------------------
        # 5-Act Self-Decorating Choreography (normalized against loop_seconds)
        #   Act 1 (0.00 -> 0.12): Snowflakes appear & drift across starry night
        #   Act 2 (0.10 -> 0.32): Trunk rises, then 3D spruce tree grows bottom -> top
        #   Act 3 (0.31 -> 0.49): Golden spiral fairy-light garland climbs bottom -> top
        #   Act 4 (0.48 -> 0.62): Jewel ornaments pop on in a sparkling spiral cascade
        #   Act 5 (0.61 -> 0.70): Apex star ignites & blooms, sending golden light wave down
        #   Showcase (0.70 -> 0.92): Fully decorated rotating Christmas tree in full glory
        #   Outro (0.92 -> 1.00): Gentle winter wind dissolve back into snow for seamless loop
        # ------------------------------------------------------------------
        if self.story_mode:
            snow_prog = _smoothstep(0.01, 0.12, u_loop)
            trunk_prog = _smoothstep(0.095, 0.145, u_loop)
            tree_prog = _smoothstep(0.12, 0.32, u_loop)
            garland_prog = _smoothstep(0.31, 0.49, u_loop)
            orn_prog = _smoothstep(0.48, 0.62, u_loop)
            star_prog = _smoothstep(0.61, 0.70, u_loop)
            # Celebratory starlight cascade sweeping top -> bottom right after star blooms.
            star_wave_u = 1.15 - 1.35 * _smoothstep(0.65, 0.75, u_loop)
            star_wave_amp = math.sin(math.pi * _smoothstep(0.65, 0.75, u_loop))
            # Gentle dissolve at very end of loop so replay is seamless.
            outro_fade = 1.0 - _smoothstep(0.925, 0.995, u_loop)
            # Keep gentle snow softly thinning just before u_loop=0 so Act 1 starts fresh.
            snow_fade = 1.0 - 0.85 * _smoothstep(0.94, 0.998, u_loop)
        else:
            snow_prog = 1.0
            trunk_prog = 1.0
            tree_prog = 1.0
            garland_prog = 1.0
            orn_prog = 1.0
            star_prog = 1.0
            star_wave_u = -1.0
            star_wave_amp = 0.0
            outro_fade = 1.0
            snow_fade = 1.0

        rows, cols = self.rows, self.cols
        char_idx = np.zeros((rows, cols), dtype=np.uint8)
        rgb = np.zeros((rows, cols, 3), dtype=np.float32)
        tree_zbuf = np.full((rows, cols), -1e9, dtype=np.float32)

        # ------------------------------------------------------------------
        # 1. Atmospheric Night Sky + Subtle Northern Lights (Aurora)
        # ------------------------------------------------------------------
        above_horizon = self.wy >= self.horizon_y
        sky_t = np.clip((1.0 - self.wy) / (1.0 - self.horizon_y), 0.0, 1.0)

        sky_top = np.array(pal.sky_top, dtype=np.float32)
        sky_mid = np.array(pal.sky_mid, dtype=np.float32)
        sky_hor = np.array(pal.sky_horizon, dtype=np.float32)

        t1 = np.clip(sky_t / 0.55, 0.0, 1.0)[..., None]
        t2 = np.clip((sky_t - 0.48) / 0.52, 0.0, 1.0)[..., None]
        sky_col = sky_top * (1.0 - t1) + sky_mid * t1
        sky_col = sky_col * (1.0 - t2) + sky_hor * t2

        # Soft drifting aurora veil.
        aur_wave = (
            0.5
            + 0.5
            * np.sin(self.wx * 3.6 + tau + 0.8 * np.sin(self.wy * 4.2 - tau))
        )
        aur_band = np.exp(-(((self.wy - 0.34 - 0.09 * np.sin(self.wx * 2.5 - tau)) / 0.34) ** 2))
        aur_mask = aur_band * (aur_wave ** 1.8) * 0.42
        aur_mix = (0.5 + 0.5 * np.sin(self.wx * 2.2 - tau))[..., None]
        aur_col = (
            np.array(pal.aurora_a, dtype=np.float32) * (1.0 - aur_mix)
            + np.array(pal.aurora_b, dtype=np.float32) * aur_mix
        )
        sky_col = sky_col + aur_col * aur_mask[..., None]

        # Subtle horizontal atmospheric ASCII texture (clean '.' ':' '-' — never noisy commas).
        sky_intensity = 0.14 + 0.55 * aur_mask + 0.24 * (sky_t ** 1.6) + 0.14 * self.cell_noise
        sky_glyph_idx = SKY_RAMP[np.clip((sky_intensity * (len(SKY_RAMP) - 1)).astype(np.int32), 0, len(SKY_RAMP) - 1)]

        rgb[above_horizon] = sky_col[above_horizon]
        char_idx[above_horizon] = sky_glyph_idx[above_horizon]

        # ------------------------------------------------------------------
        # 2. Twinkling Background Stars
        # ------------------------------------------------------------------
        tw = 0.45 + 0.55 * np.sin(tau * self.star_speed + self.star_phase)
        st_val = self.star_amp * tw
        sr, sc = self.star_r, self.star_c
        st_ok = self.wy[sr, sc] > self.treeline_y[sc]
        sr, sc, st_val, st_tint = sr[st_ok], sc[st_ok], st_val[st_ok], self.star_tint[st_ok]
        st_col = (
            np.array(pal.snow_near, dtype=np.float32) * (1.0 - 0.35 * st_tint[:, None])
            + np.array(pal.garland_core, dtype=np.float32) * (0.35 * st_tint[:, None])
        ) * (0.45 + 0.55 * st_val[:, None])
        st_glyph = np.where(st_val > 0.80, IDX_PLUS, np.where(st_val > 0.52, IDX_COLON, IDX_DOT)).astype(np.uint8)
        rgb[sr, sc] = np.maximum(rgb[sr, sc], st_col)
        char_idx[sr, sc] = st_glyph

        # ------------------------------------------------------------------
        # 3. Distant Pine Horizon Silhouette + Warm Glowing Skyline Lights
        # ------------------------------------------------------------------
        in_hills = above_horizon & (self.wy <= self.treeline_y[None, :])
        rgb[in_hills] = sky_top * 0.72
        char_idx[in_hills] = np.where(self.cell_noise[in_hills] > 0.55, IDX_COLON, IDX_DOT).astype(np.uint8)

        city_tw = 0.62 + 0.38 * np.sin(tau * 2.0 + self.city_phase)
        city_col = (
            np.array(pal.garland_halo, dtype=np.float32) * self.city_warm[:, None]
            + np.array(pal.snow_near, dtype=np.float32) * (1.0 - self.city_warm[:, None])
        ) * (0.65 + 0.45 * city_tw[:, None])
        rgb[self.city_r, self.city_c] = np.maximum(rgb[self.city_r, self.city_c], city_col)
        char_idx[self.city_r, self.city_c] = np.where(city_tw > 0.78, IDX_STAR, IDX_PLUS).astype(np.uint8)

        # ------------------------------------------------------------------
        # 4. Snowy Ground + Shimmering Golden Reflection Pool (hanriver style!)
        # ------------------------------------------------------------------
        below_horizon = ~above_horizon
        g_depth = np.clip((self.horizon_y - self.wy) / max(0.01, (self.horizon_y + 1.0)), 0.0, 1.0)
        # Shimmering horizontal snow-crystal ripples.
        rip_1 = np.sin(self.wy * 58.0 + self.wx * 3.2 + tau * 2.0)
        rip_2 = np.cos(self.wx * 18.0 - tau * 3.0 + self.wy * 24.0)
        ripple = np.clip(0.50 + 0.34 * rip_1 + 0.20 * rip_2, 0.0, 1.0)

        # Warm golden + emerald light reflection grows dynamically as the tree decorates itself!
        reflect_x = self.wx / (0.24 + 0.38 * g_depth)
        reflect_col_beam = np.exp(-(reflect_x ** 2) * 1.45) * np.exp(-g_depth * 1.15)
        reflect_sparkle = reflect_col_beam * (0.55 + 0.68 * (ripple ** 1.35))

        green_reflect_strength = tree_prog * outro_fade
        gold_reflect_strength = (0.65 * garland_prog + 0.35 * star_prog) * outro_fade

        g_dark = np.array(pal.ground_dark, dtype=np.float32)
        g_snow = np.array(pal.ground_snow, dtype=np.float32)
        g_gold = np.array(pal.garland_halo, dtype=np.float32)
        g_core = np.array(pal.garland_core, dtype=np.float32)
        g_green = np.array(pal.foliage_bright, dtype=np.float32)

        ground_col = (
            g_dark * (0.80 + 0.45 * g_depth[..., None])
            + g_snow * (0.36 * ripple[..., None] * (0.35 + 0.65 * g_depth[..., None]))
            + g_green * (0.32 * green_reflect_strength * reflect_col_beam[..., None])
            + g_gold * (0.88 * gold_reflect_strength * reflect_sparkle[..., None])
            + g_core * (0.48 * gold_reflect_strength * (reflect_sparkle[..., None] ** 2.0))
        )
        g_lum = np.clip(
            0.18 + 0.30 * ripple + (0.14 * green_reflect_strength + 0.54 * gold_reflect_strength) * reflect_sparkle,
            0.0,
            1.0,
        )
        # Use horizontal dash/equals/plus/star characters for silky reflection bands!
        g_glyph = np.where(
            g_lum > 0.84,
            IDX_STAR,
            np.where(
                g_lum > 0.66,
                IDX_EQ,
                np.where(g_lum > 0.44, IDX_DASH, np.where(g_lum > 0.24, IDX_COLON, IDX_DOT)),
            ),
        ).astype(np.uint8)

        rgb[below_horizon] = ground_col[below_horizon]
        char_idx[below_horizon] = g_glyph[below_horizon]

        # ------------------------------------------------------------------
        # 5. Soft Golden Halo & Starlight Aura Behind the Treetop (Act 5)
        # ------------------------------------------------------------------
        star_pulse = 0.86 + 0.14 * math.sin(tau * 3.0)
        star_vis_strength = star_prog * outro_fade
        s_halo_rgb = np.array(pal.star_halo, dtype=np.float32)
        s_core_rgb = np.array(pal.star_core, dtype=np.float32)

        if star_vis_strength > 0.005:
            dx_s = self.wx
            dy_s = self.wy - self.star_y
            dist_s = np.sqrt(dx_s * dx_s + dy_s * dy_s)
            # Rays expand outward as the star blooms open!
            ray_reach = 0.25 + 0.75 * star_vis_strength
            star_aura = np.exp(-dist_s * (5.2 / ray_reach)) * 0.74 * star_pulse * star_vis_strength
            ray_h = np.exp(-np.abs(dy_s) * 42.0) * np.exp(-np.abs(dx_s) * (5.0 / ray_reach))
            ray_v = np.exp(-np.abs(dx_s) * 42.0) * np.exp(-np.abs(dy_s) * (4.8 / ray_reach))
            ray_d1 = np.exp(-np.abs(dx_s - dy_s) * 36.0) * np.exp(-dist_s * (7.5 / ray_reach))
            ray_d2 = np.exp(-np.abs(dx_s + dy_s) * 36.0) * np.exp(-dist_s * (7.5 / ray_reach))
            star_rays = (ray_h + ray_v + 0.62 * (ray_d1 + ray_d2)) * 0.72 * star_pulse * (star_vis_strength ** 1.3)

            star_halo_total = np.clip(star_aura + star_rays, 0.0, 1.0)
            rgb = (
                rgb
                + s_halo_rgb * (star_halo_total[..., None] * 0.92)
                + s_core_rgb * ((star_halo_total[..., None] ** 2.2) * 0.58)
            )
            halo_vis = above_horizon & (star_halo_total > 0.14)
            halo_glyph = np.where(
                star_halo_total > 0.62,
                IDX_STAR,
                np.where(star_halo_total > 0.36, IDX_PLUS, np.where(star_halo_total > 0.22, IDX_COLON, IDX_DOT)),
            ).astype(np.uint8)
            char_idx[halo_vis] = np.maximum(char_idx[halo_vis], halo_glyph[halo_vis])

        # ------------------------------------------------------------------
        # 6. Analytic 3D Tree Trunk (grows up from snow in Act 2)
        # ------------------------------------------------------------------
        trunk_vis = trunk_prog * outro_fade
        if trunk_vis > 0.01:
            trunk_w = self.tree_base_r * 0.145 * (0.45 + 0.55 * trunk_prog)
            trunk_bottom = self.horizon_y - 0.03
            trunk_top = trunk_bottom + ((self.tree_bot + 0.04) - trunk_bottom) * trunk_prog
            in_trunk = (self.wy >= trunk_bottom) & (self.wy <= trunk_top) & (np.abs(self.wx) <= trunk_w)
            if np.any(in_trunk):
                tx = self.wx[in_trunk] / max(1e-4, trunk_w)
                tz = np.sqrt(np.clip(1.0 - tx * tx, 0.0, 1.0)) * trunk_w
                t_shade = np.clip(0.35 + 0.65 * (0.45 * tx + 0.89 * (tz / max(1e-4, trunk_w))), 0.0, 1.0)
                t_col = (
                    np.array(pal.trunk_dark, dtype=np.float32) * (1.0 - t_shade[:, None])
                    + np.array(pal.trunk_lit, dtype=np.float32) * t_shade[:, None]
                )
                rgb[in_trunk] = rgb[in_trunk] * (1.0 - outro_fade) + t_col * outro_fade
                char_idx[in_trunk] = np.where(t_shade > 0.62, IDX_HASH, IDX_EQ).astype(np.uint8)
                tree_zbuf[in_trunk] = tz

        # ------------------------------------------------------------------
        # 7. Analytic 3D Rotating Layered-Bough Conifer Tree (grows bottom -> top in Act 2!)
        # ------------------------------------------------------------------
        tree_vis = tree_prog * outro_fade
        if tree_vis > 0.005:
            u_grid = (self.wy - self.tree_bot) / self.tree_height
            in_y = (u_grid >= 0.0) & (u_grid <= min(1.0, tree_prog + 0.015))

            u_safe = np.clip(u_grid, 0.0, 1.0)
            # Each bough height unfurls radially outward as the growth wave climbs past it!
            unfurl = _smoothstep_arr(u_safe - 0.01, u_safe + 0.13, tree_prog)
            r_est = (self.tree_base_r * ((1.0 - u_safe) ** 0.90) * 1.15 + 0.02) * unfurl
            cos_a = np.clip(self.wx / np.maximum(r_est, 1e-4), -1.0, 1.0)
            local_ang = np.arcsin(cos_a)
            world_theta = local_ang - rot

            r_surf = self._tree_radius_at(u_safe, world_theta) * unfurl
            cos_a = np.clip(self.wx / np.maximum(r_surf, 1e-4), -1.0, 1.0)
            local_ang = np.arcsin(cos_a)
            world_theta = local_ang - rot
            r_surf = self._tree_radius_at(u_safe, world_theta) * unfurl

            edge_fuzz = r_surf * (0.95 + 0.11 * self.cell_noise)
            in_tree = in_y & (unfurl > 0.03) & (np.abs(self.wx) <= edge_fuzz)

            if np.any(in_tree):
                u_t = u_safe[in_tree]
                wx_t = self.wx[in_tree]
                rs_t = np.maximum(r_surf[in_tree], 1e-4)
                th_t = world_theta[in_tree]
                n_t = self.cell_noise[in_tree]

                nx_norm = np.clip(wx_t / rs_t, -0.999, 0.999)
                nz_unit = np.sqrt(np.clip(1.0 - nx_norm * nx_norm, 0.0, 1.0))
                z_front = nz_unit * rs_t

                tier_pos = (u_t * 8.0) % 1.0
                bough_shadow = 0.56 + 0.44 * ((1.0 - tier_pos) ** 0.75)
                needle_tex = 0.5 + 0.5 * np.sin(th_t * 22.0 + u_t * 48.0)
                bough_ridge = 0.5 + 0.5 * np.cos(th_t * 7.0 + np.floor(u_t * 8.0) * 1.45)

                nx = nx_norm * 0.90
                ny = 0.44 - 0.22 * tier_pos
                nz = nz_unit * 0.90
                diffuse = np.clip(nx * 0.38 + ny * 0.52 + nz * 0.76, 0.0, 1.0)
                rim = np.clip(1.0 - nz_unit, 0.0, 1.0) ** 2.2
                apex_warm = np.exp(-((1.0 - u_t) * 4.0) ** 2) * (0.72 + 0.28 * star_pulse) * star_prog

                # Warm garland bounce only appears where the garland has already climbed!
                gar_reached = _smoothstep_arr(u_t - 0.03, u_t + 0.03, garland_prog)
                garland_band = np.exp(-(((np.sin(u_t * 6.0 * math.pi + th_t * 0.5)) ** 2) * 8.0)) * gar_reached
                # Celebratory golden starlight wave sweeping down from the star in Act 5!
                star_wave = np.exp(-(((u_t - star_wave_u) / 0.09) ** 2)) * star_wave_amp
                warm_bounce = garland_band * 0.44 + apex_warm * 0.70 + star_wave * 0.85

                # Subtle frosty sparkle right along the growing tip during Act 2!
                grow_front = (
                    np.exp(-(((u_t - tree_prog) / 0.06) ** 2))
                    * (1.0 - _smoothstep(0.95, 1.0, tree_prog))
                    * 0.85
                )

                shade = np.clip(
                    (0.24 + 0.62 * diffuse * bough_shadow + 0.16 * bough_ridge + 0.14 * needle_tex + 0.28 * grow_front)
                    * (0.86 + 0.26 * n_t),
                    0.08,
                    1.0,
                )

                f_deep = np.array(pal.foliage_deep, dtype=np.float32)
                f_mid = np.array(pal.foliage_mid, dtype=np.float32)
                f_bri = np.array(pal.foliage_bright, dtype=np.float32)
                f_frs = np.array(pal.foliage_frost, dtype=np.float32)
                g_hal = np.array(pal.garland_halo, dtype=np.float32)

                s1 = np.clip(shade * 1.55, 0.0, 1.0)[:, None]
                s2 = np.clip((shade - 0.50) * 2.0, 0.0, 1.0)[:, None]
                f_col = f_deep * (1.0 - s1) + f_mid * s1
                f_col = f_col * (1.0 - s2) + f_bri * s2
                f_col = f_col + f_frs * ((rim * 0.52 + grow_front * 0.72)[:, None])
                f_col = f_col + g_hal * (warm_bounce[:, None] * 0.48)

                f_idx = FOLIAGE_RAMP[np.clip((shade * (len(FOLIAGE_RAMP) - 1)).astype(np.int32), 0, len(FOLIAGE_RAMP) - 1)]
                left_edge = (nx_norm < -0.68) & (n_t > 0.45)
                right_edge = (nx_norm > 0.68) & (n_t > 0.45)
                f_idx = np.where(left_edge, IDX_SLASH, np.where(right_edge, IDX_BSLASH, f_idx))
                # Sparkling '*' tips right at the growing frontier.
                f_idx = np.where((grow_front > 0.48) & (n_t > 0.55), IDX_STAR, f_idx)

                rgb[in_tree] = rgb[in_tree] * (1.0 - outro_fade) + f_col * outro_fade
                if outro_fade > 0.15:
                    char_idx[in_tree] = f_idx
                tree_zbuf[in_tree] = z_front

        # ------------------------------------------------------------------
        # 8. 3D Spiraling Golden Fairy-Light Ribbons (climbs bottom -> top in Act 3!)
        # ------------------------------------------------------------------
        if garland_prog > 0.005 and outro_fade > 0.05:
            gc, gr, gz = self._project_world(self.gar_x, self.gar_y, self.gar_z, rot)
            g_ok = (gc >= 0) & (gc < cols) & (gr >= 0) & (gr < rows) & (self.gar_u <= garland_prog)
            if np.any(g_ok):
                vc, vr, vz = gc[g_ok], gr[g_ok], gz[g_ok]
                gph = self.gar_phase[g_ok]
                gfr = self.gar_freq[g_ok]
                grib = self.gar_ribbon[g_ok]
                gu = self.gar_u[g_ok]
                vis = vz >= 0.0
                if np.any(vis):
                    vc, vr, vz = vc[vis], vr[vis], vz[vis]
                    gph, gfr, grib, gu = gph[vis], gfr[vis], grib[vis], gu[vis]
                    tw_g = 0.56 + 0.44 * np.sin(tau * gfr + gph)
                    # Radiant leading comet tip as the garland winds upward!
                    is_growing = 1.0 - _smoothstep(0.96, 1.0, garland_prog)
                    lead_tip = np.exp(-(((garland_prog - gu) / 0.045) ** 2)) * is_growing

                    c_core = np.array(pal.garland_core, dtype=np.float32)
                    c_halo = np.array(pal.garland_halo, dtype=np.float32)
                    bulb_col = (
                        np.where(grib[:, None] < 0.5, c_core, c_halo * 0.35 + c_core * 0.65)
                        * (0.85 + 0.35 * tw_g[:, None] + 0.65 * lead_tip[:, None])
                    ) * outro_fade

                    for dr, dc, w in (
                        (-1, 0, 0.58), (1, 0, 0.58), (0, -1, 0.58), (0, 1, 0.58),
                        (-1, -1, 0.28), (-1, 1, 0.28), (1, -1, 0.28), (1, 1, 0.28),
                    ):
                        nr = np.clip(vr + dr, 0, rows - 1)
                        nc = np.clip(vc + dc, 0, cols - 1)
                        rgb[nr, nc] = np.clip(
                            rgb[nr, nc] * 0.65 + c_halo * ((w * tw_g + 0.55 * lead_tip)[:, None] * outro_fade),
                            0.0,
                            255.0,
                        )

                    rgb[vr, vc] = np.clip(bulb_col, 0.0, 255.0)
                    char_idx[vr, vc] = np.where(
                        lead_tip > 0.45,
                        IDX_AT,
                        np.where(tw_g > 0.72, IDX_STAR, IDX_PLUS),
                    ).astype(np.uint8)

        # ------------------------------------------------------------------
        # 9. Big, Bright, Gleaming 3D Festive Bauble Ornaments (Act 4, in front of garlands!)
        # ------------------------------------------------------------------
        if orn_prog > 0.005 and outro_fade > 0.05:
            oc, or_, oz = self._project_world(self.orn_x, self.orn_y, self.orn_z, rot)
            o_ok = (oc >= 0) & (oc < cols) & (or_ >= 0) & (or_ < rows) & (self.orn_u <= orn_prog)
            if np.any(o_ok):
                vc, vr, vz = oc[o_ok], or_[o_ok], oz[o_ok]
                cidx = self.orn_cidx[o_ok] % len(pal.ornaments)
                oph = self.orn_phase[o_ok]
                ou = self.orn_u[o_ok]
                obig = self.orn_big[o_ok]
                vis = vz >= -0.01
                if np.any(vis):
                    vc, vr, vz = vc[vis], vr[vis], vz[vis]
                    cidx, oph, ou, obig = cidx[vis], oph[vis], ou[vis], obig[vis]
                    order = np.argsort(vz)
                    vc, vr, vz = vc[order], vr[order], vz[order]
                    cidx, oph, ou, obig = cidx[order], oph[order], ou[order], obig[order]

                    orn_pal = np.array(pal.ornaments, dtype=np.float32)
                    white = np.array([255.0, 252.0, 245.0], dtype=np.float32)
                    halo_ring = (
                        (-2, 0, 0.50), (2, 0, 0.50), (-2, -1, 0.30), (2, -1, 0.30),
                        (-2, 1, 0.30), (2, 1, 0.30), (-1, -1, 0.55), (1, -1, 0.55),
                        (-1, 1, 0.55), (1, 1, 0.55), (0, -2, 0.32), (0, 2, 0.32),
                    )
                    big_cells = (
                        (-1, 0, IDX_AT, 0.96), (1, 0, IDX_AT, 0.92),
                        (0, -1, IDX_BIG_O, 0.98), (0, 1, IDX_BIG_O, 0.86),
                        (-1, -1, IDX_SMALL_O, 0.78), (1, -1, IDX_SMALL_O, 0.74),
                        (-1, 1, IDX_SMALL_O, 0.74), (1, 1, IDX_SMALL_O, 0.70),
                    )
                    small_cells = (
                        (-1, 0, IDX_BIG_O, 0.94), (1, 0, IDX_BIG_O, 0.90),
                        (0, -1, IDX_SMALL_O, 0.92), (0, 1, IDX_SMALL_O, 0.82),
                    )

                    for k_i in range(len(vc)):
                        cc = int(vc[k_i])
                        rr = int(vr[k_i])
                        age = min(1.0, max(0.0, (orn_prog - float(ou[k_i])) / 0.14))
                        pop = math.sin(age * math.pi) if age < 0.99 else 0.0
                        gleam = 0.74 + 0.26 * math.sin(tau * 2.0 + float(oph[k_i]))
                        base = orn_pal[int(cidx[k_i])]

                        body = np.clip(base * (1.05 + 0.25 * gleam) + 90.0 * pop, 0.0, 255.0) * outro_fade
                        spec = 0.52 * gleam + 0.90 * pop
                        core = np.clip(body * 0.85 + white * spec, 0.0, 255.0) * outro_fade

                        for dc, dr, hw in halo_ring:
                            nr, nc = rr + dr, cc + dc
                            if 0 <= nr < rows and 0 <= nc < cols:
                                rgb[nr, nc] = np.clip(rgb[nr, nc] * 0.62 + body * (hw * (0.85 + 0.45 * pop)), 0.0, 255.0)

                        cells = big_cells if bool(obig[k_i]) else small_cells
                        for dc, dr, sym, sh in cells:
                            nr, nc = rr + dr, cc + dc
                            if 0 <= nr < rows and 0 <= nc < cols:
                                gloss = 0.22 * gleam if (dc <= 0 and dr <= 0) else 0.0
                                rgb[nr, nc] = np.clip(body * sh + white * gloss, 0.0, 255.0)
                                char_idx[nr, nc] = sym

                        rgb[rr, cc] = core
                        char_idx[rr, cc] = IDX_STAR if pop > 0.40 else IDX_AT

        # ------------------------------------------------------------------
        # 10. Blazing Golden Top Star (ignites & blooms open in Act 5!)
        # ------------------------------------------------------------------
        if star_vis_strength > 0.02:
            sc0 = cols // 2
            sr0 = int(round((1.0 - self.star_y) * 0.5 * (rows - 1)))
            # Tiered reveal: core ignites first, then inner points, then outer diffraction rays!
            star_pattern = [
                (0, 0, IDX_AT, 1.00, 0.05),
                (-1, 0, IDX_HASH, 0.92, 0.22), (1, 0, IDX_HASH, 0.92, 0.22),
                (0, -1, IDX_STAR, 0.94, 0.22), (0, 1, IDX_STAR, 0.94, 0.22),
                (-1, -1, IDX_STAR, 0.78, 0.38), (1, -1, IDX_STAR, 0.78, 0.38),
                (-1, 1, IDX_STAR, 0.78, 0.38), (1, 1, IDX_STAR, 0.78, 0.38),
                (0, -2, IDX_PLUS, 0.70, 0.52), (0, 2, IDX_PLUS, 0.70, 0.52),
                (-2, 0, IDX_PLUS, 0.68, 0.52), (2, 0, IDX_PLUS, 0.68, 0.52),
                (0, -3, IDX_COLON, 0.46, 0.68), (0, 3, IDX_COLON, 0.46, 0.68),
                (-3, 0, IDX_DASH, 0.46, 0.68), (3, 0, IDX_DASH, 0.46, 0.68),
                (-4, 0, IDX_DOT, 0.30, 0.80), (4, 0, IDX_DOT, 0.30, 0.80),
            ]
            for dc, dr, g_sym, w, thresh in star_pattern:
                if star_vis_strength < thresh:
                    continue
                rr, cc = sr0 + dr, sc0 + dc
                if 0 <= rr < rows and 0 <= cc < cols:
                    local_k = _smoothstep(thresh, min(1.0, thresh + 0.18), star_vis_strength)
                    col_val = (s_core_rgb * w + s_halo_rgb * (1.0 - w)) * (0.85 + 0.22 * star_pulse) * local_k
                    rgb[rr, cc] = np.clip(np.maximum(rgb[rr, cc], col_val), 0.0, 255.0)
                    char_idx[rr, cc] = g_sym

        # ------------------------------------------------------------------
        # 11. Delicate 3-Layer Parallax Falling Snow (*, +, .) — Act 1!
        # ------------------------------------------------------------------
        if snow_prog > 0.005:
            sy = (self.snow_y0 + self.snow_vy * u_loop) % float(rows)
            sx = (
                self.snow_x0
                + self.snow_vx * u_loop
                + self.snow_sway_amp * np.sin(tau * self.snow_sway_freq + self.snow_phase)
            ) % float(cols)
            sr_i = np.clip(sy.astype(np.int32), 0, rows - 1)
            sc_i = np.clip(sx.astype(np.int32), 0, cols - 1)

            # Staggered snowflake arrival during Act 1!
            active_snow = self.snow_appear <= snow_prog
            if np.any(active_snow):
                d = self.snow_depth[active_snow]
                sr_a = sr_i[active_snow]
                sc_a = sc_i[active_snow]
                s_alpha = _smoothstep_arr(
                    self.snow_appear[active_snow],
                    self.snow_appear[active_snow] + 0.18,
                    snow_prog,
                ) * snow_fade

                s_col = (
                    np.array(pal.snow_far, dtype=np.float32) * (1.0 - d[:, None])
                    + np.array(pal.snow_near, dtype=np.float32) * d[:, None]
                ) * s_alpha[:, None]
                s_glyph = np.where(d > 0.74, IDX_STAR, np.where(d > 0.42, IDX_PLUS, IDX_DOT)).astype(np.uint8)

                far_mask = d < 0.58
                near_mask = ~far_mask
                if np.any(far_mask):
                    fr_s, fc_s = sr_a[far_mask], sc_a[far_mask]
                    bg = tree_zbuf[fr_s, fc_s] < -1e5
                    rgb[fr_s[bg], fc_s[bg]] = np.maximum(rgb[fr_s[bg], fc_s[bg]], s_col[far_mask][bg])
                    char_idx[fr_s[bg], fc_s[bg]] = s_glyph[far_mask][bg]

                if np.any(near_mask):
                    nr_s, nc_s = sr_a[near_mask], sc_a[near_mask]
                    rgb[nr_s, nc_s] = np.maximum(rgb[nr_s, nc_s] * (1.0 - s_alpha[near_mask][:, None]), s_col[near_mask])
                    char_idx[nr_s, nc_s] = s_glyph[near_mask]

        # ------------------------------------------------------------------
        # 12. Subtle Atmospheric Vignette
        # ------------------------------------------------------------------
        vig = np.clip(1.0 - 0.22 * (self.grid_x ** 2 * 0.65 + self.grid_y ** 2 * 0.42), 0.60, 1.0).astype(np.float32)
        rgb_u8 = np.clip(rgb * vig[..., None], 0.0, 255.0).astype(np.uint8)
        return char_idx, rgb_u8
