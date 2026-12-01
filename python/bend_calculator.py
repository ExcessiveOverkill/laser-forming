
# bend angles for various width and passes
measured_baseline_1mm_SS_widths = {
    2:{
        1: 0.1,
        2: 0.5,
        4: 1.6,
        8: 3.2,
        16: 4.1,
        32: 6.7,
        64: 12.5,
        128: 20.5
    },
    4: {
        1: 0.2,
        2: 2.4,
        4: 3.2,
        8: 7.0,
        16: 11.5,
        32: 21.3,
        64: 34.2,
        128: 61.4
    },
    8: {
        1: 1.5,
        2: 2.4,
        4: 5.0,
        8: 11.0,
        16: 20.5,
        32: 38.6,
        64: 62.8,
        128: 95.4
    },
    16: {
        1: 1.4,
        2: 2.2,
        4: 6.3,
        8: 14.6,
        16: 26.1,
        32: 47.8,
        64: 79.1,
        128: 97.8
    },
    32: {
        1: 0.4,
        2: 3.8,
        4: 7.7,
        8: 13.5,
        16: 28.4,
        32: 48.9,
        64: 85.0,
        128: 99.0
    },
    64: {
        1: 0.9,
        2: 4.7,
        4: 6.9,
        8: 14.2,
        16: 28.9,
        32: 47.7,
        64: 86.6,
        128: 98.3
    }
}

"""
                                        128     16      4      1      2      8     32     64
  #1: len 80.0 mm  t 0.97 mm  angles  -20.5   -4.1   -1.6   +0.1   -0.5   -3.2   -6.7  -12.5#
  #2: len 79.5 mm  t 1.01 mm  angles  -61.4  -11.5   -3.2   -0.2   -2.4   -7.0  -21.3  -34.2#
  #3: len 78.9 mm  t 1.01 mm  angles  -95.4  -20.5   -5.0   -1.5   -2.4  -11.0  -38.6  -62.8#
  #4: len 78.6 mm  t 1.01 mm  angles  -97.8  -26.1   -6.3   -1.4   -2.2  -14.6  -47.8  -79.1#
  #5: len 79.1 mm  t 0.97 mm  angles  -99.0  -28.4   -7.7   -0.4   -3.8  -13.5  -48.9  -85.0#
  #6: len 78.6 mm  t 0.97 mm  angles  -98.3  -28.9   -6.9   -0.9   -4.7  -14.2  -47.7  -86.6#
"""

measured_5s_cooldown_1mm_SS_widths = {
    2: {
        1: 1.2,
        2: 0.4,
        4: 1.4,
        8: 3.0,
        16: 4.8,
        32: 7.4,
        64: 13.8,
        128: 23.8
    },
    4: {
        1: 1.1,
        2: 0.4,
        4: 3.4,
        8: 8.1,
        16: 12.6,
        32: 20.5,
        64: 34.5,
        128: 64.2
    },
    8: {
        1: 1.1,
        2: 2.5,
        4: 5.5,
        8: 10.9,
        16: 20.6,
        32: 36.8,
        64: 61.2,
        128: 95.8
    },
    16: {
        1: 1.2,
        2: 3.1,
        4: 6.5,
        8: 13.0,
        16: 26.3,
        32: 48.6,
        64: 74.7,
        128: 98.0
    },
    32: {
        1: 1.8,
        2: 3.0,
        4: 6.9,
        8: 13.8,
        16: 28.6,
        32: 48.7,
        64: 84.6,
        128: 98.7
    },
    64: {
        1: 1.5,
        2: 5.1,
        4: 8.2,
        8: 14.2,
        16: 29.0,
        32: 47.4,
        64: 87.5,
        128: 98.1
    }
}

"""
                                        128     16      4      1      2      8     32     64
  #1: len 80.1 mm  t 0.97 mm  angles  -23.8   -4.8   -1.4   -1.2   +0.4   -3.0   -7.4  -13.8
  #2: len 79.4 mm  t 0.97 mm  angles  -64.2  -12.6   -3.4   -1.1   -0.4   -8.1  -20.5  -34.5
  #3: len 79.0 mm  t 0.97 mm  angles  -95.8  -20.6   -5.5   -1.1   -2.5  -10.9  -36.8  -61.2
  #4: len 78.9 mm  t 0.97 mm  angles  -98.0  -26.3   -6.5   -1.2   -3.1  -13.0  -48.6  -74.7
  #5: len 78.8 mm  t 0.97 mm  angles  -98.7  -28.6   -6.9   -1.8   -3.0  -13.8  -48.7  -84.6
  #6: len 79.1 mm  t 0.97 mm  angles  -98.1  -29.0   -8.2   +1.5   -5.1  -14.2  -47.4  -87.5
"""

import math
import warnings

# Data used by the pass calculator: the 5 s cooldown measurements for widths up to 8 mm,
# and the baseline (no cooldown) measurements for all wider widths.
COOLDOWN_MAX_WIDTH = 8
calculator_data = {
    w: (measured_5s_cooldown_1mm_SS_widths[w] if w <= COOLDOWN_MAX_WIDTH else measured_baseline_1mm_SS_widths[w])
    for w in sorted(measured_baseline_1mm_SS_widths)
}

# Defaults returned by passes_for_angle: every measured pass becomes its own line.
DEFAULT_LINE_SPACING = 0.01     # mm between neighbouring lines
DEFAULT_PASSES_PER_LINE = 1

# Bends at/above this angle block the laser, so measurements at or beyond it are not trusted.
MAX_USABLE_ANGLE = 90.0


def _passes_for_width(width, angle, data):
    """Fractional passes needed at one measured width. Only samples < MAX_USABLE_ANGLE are used."""
    pts = []
    for p in sorted(data[width]):
        a = data[width][p]
        if a >= MAX_USABLE_ANGLE:
            break
        pts.append((p, a))

    if angle <= pts[0][1]:
        return float(pts[0][0])  # below the first measurement: 1 pass is the minimum

    for (p0, a0), (p1, a1) in zip(pts, pts[1:]):
        if a0 < angle <= a1:
            # angle grows roughly as a power of passes -> interpolate in log-log space
            t = (math.log(angle) - math.log(a0)) / (math.log(a1) - math.log(a0))
            return 2 ** (math.log2(p0) + t * (math.log2(p1) - math.log2(p0)))

    # Beyond the usable data: continue the power law through the last two usable points.
    (p0, a0), (p1, a1) = pts[-2], pts[-1]
    exponent = (math.log(a1) - math.log(a0)) / (math.log(p1) - math.log(p0))
    warnings.warn(
        f"{width} mm: {angle:.1f} deg is beyond the measured data (max {a1:.1f} deg at {p1} passes); "
        f"extrapolating (angle ~ passes^{exponent:.2f}). Verify with a test bend.",
        stacklevel=3,
    )
    return p1 * (angle / a1) ** (1 / exponent)


def passes_for_angle(width, angle, data=calculator_data, round_up=True,
                     spacing=DEFAULT_LINE_SPACING, passes_per_line=DEFAULT_PASSES_PER_LINE):
    """Laser-forming plan to bend a `width` mm strip (1 mm SS) to `angle` degrees.

    Returns a dict:
        lines    number of bend lines (parallel, one pass each by default). This is the
                 total pass count the measurements call for; an int (rounded up) unless
                 round_up=False.
        passes   passes per line (default 1)
        spacing  centre-to-centre distance between neighbouring lines in mm (default 0.01)

    Uses the 5 s cooldown measurements for widths of 8 mm or less and the baseline
    measurements for wider widths (16, 32, 64 mm), ignoring samples >= 90 deg.
    Widths between measured widths are interpolated (log2 width); between 8 and 16 mm
    that blends the cooldown and baseline sets. Angles above the highest usable sample
    are extrapolated (power law through the last two usable points) and emit a
    warning - measure the result and adjust.
    Raises ValueError if the width is outside 2-64 mm or the angle is outside 0-90.
    """
    if not 0 < angle <= MAX_USABLE_ANGLE:
        raise ValueError(f"angle must be between 0 and {MAX_USABLE_ANGLE:.0f} deg")
    widths = sorted(data)
    if not widths[0] <= width <= widths[-1]:
        raise ValueError(f"width must be between {widths[0]} and {widths[-1]} mm")

    if width in data:
        passes = _passes_for_width(width, angle, data)
    else:
        lo = max(w for w in widths if w < width)
        hi = min(w for w in widths if w > width)
        p_lo = _passes_for_width(lo, angle, data)
        p_hi = _passes_for_width(hi, angle, data)
        t = (math.log2(width) - math.log2(lo)) / (math.log2(hi) - math.log2(lo))
        passes = 2 ** (math.log2(p_lo) + t * (math.log2(p_hi) - math.log2(p_lo)))

    # The measured "passes" are laid out as separate lines, `passes_per_line` passes each.
    lines = max(1, math.ceil(passes / passes_per_line - 1e-9)) if round_up else passes / passes_per_line
    return {"lines": lines, "passes": passes_per_line, "spacing": spacing}

