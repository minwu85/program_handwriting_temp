"""Seeded random variation that makes typed text look hand-written.

This module only produces numbers. It never draws, so it can be tested alone.

All limits below are for ``strength = 1`` and grow in a straight line with the
strength (``0`` = no variation, ``2`` = twice as strong).
"""

import math
import random
from dataclasses import dataclass

SIZE_LIMIT = 0.04  # character size: plus or minus 4 percent
DX_LIMIT = 0.03  # sideways move, as a fraction of the font size
DY_LIMIT = 0.012  # up/down move, as a fraction of the font size
ANGLE_LIMIT = 2.0  # rotation in degrees
OPACITY_DROP = 0.12  # ink can be up to 12 percent lighter
OPACITY_FLOOR = 0.4  # never lighter than this, even at strong settings
WAVE_LIMIT = 0.02  # slow up/down wave along a line, fraction of the font size
WAVE_LENGTH = 25.0  # one wave is about this many font sizes long


@dataclass(frozen=True)
class CharJitter:
    """Small random changes for one character."""

    dx: float  # sideways, fraction of font size
    dy: float  # up/down, fraction of font size
    scale: float  # 1.0 = normal size
    angle: float  # degrees
    opacity: float  # 1.0 = full ink


class Jitter:
    """A seeded source of variation. Same seed and strength give the same values."""

    def __init__(self, seed: int = 0, strength: float = 1.0):
        if not strength >= 0 or strength == float("inf"):  # also rejects NaN
            raise ValueError("jitter strength must be 0 or more (and a real number)")
        self.strength = strength
        self._rng = random.Random(seed)

    def _bounded(self) -> float:
        """A bell-shaped random number, cut off to the range -1 to 1."""
        return max(-1.0, min(1.0, self._rng.gauss(0.0, 0.5)))

    def new_line_phase(self) -> float:
        """Random start point of the slow wave for a new line."""
        return self._rng.uniform(0.0, 2.0 * math.pi)

    def char(self) -> CharJitter:
        """Variation for the next character. Draw one for EVERY character,
        spaces included, so changing one letter does not change later ones."""
        s = self.strength
        return CharJitter(
            dx=self._bounded() * DX_LIMIT * s,
            dy=self._bounded() * DY_LIMIT * s,
            scale=1.0 + self._bounded() * SIZE_LIMIT * s,
            angle=self._bounded() * ANGLE_LIMIT * s,
            opacity=max(OPACITY_FLOOR, 1.0 - abs(self._bounded()) * OPACITY_DROP * s),
        )

    def wave(self, phase: float, x_px: float, size_px: float) -> float:
        """Up/down offset in pixels at ``x_px`` from the line start."""
        amplitude = WAVE_LIMIT * self.strength * size_px
        return amplitude * math.sin(2.0 * math.pi * x_px / (WAVE_LENGTH * size_px) + phase)
