import pytest

from handwriting_sim.core import jitter as j
from handwriting_sim.core.jitter import Jitter


def draw_many(seed, strength, n=2000):
    jit = Jitter(seed, strength)
    return [jit.char() for _ in range(n)]


def test_same_seed_gives_same_values():
    assert draw_many(7, 1.0, 50) == draw_many(7, 1.0, 50)


def test_different_seeds_give_different_values():
    assert draw_many(1, 1.0, 50) != draw_many(2, 1.0, 50)


def test_strength_zero_changes_nothing():
    for c in draw_many(3, 0.0, 100):
        assert (c.dx, c.dy, c.angle) == (0, 0, 0)
        assert c.scale == 1.0 and c.opacity == 1.0


@pytest.mark.parametrize("strength", [0.5, 1.0, 2.0])
def test_values_stay_inside_their_limits(strength):
    for c in draw_many(11, strength):
        assert abs(c.dx) <= j.DX_LIMIT * strength + 1e-12
        assert abs(c.dy) <= j.DY_LIMIT * strength + 1e-12
        assert abs(c.angle) <= j.ANGLE_LIMIT * strength + 1e-12
        assert abs(c.scale - 1.0) <= j.SIZE_LIMIT * strength + 1e-12
        assert j.OPACITY_FLOOR <= c.opacity <= 1.0


def test_values_actually_vary():
    angles = {round(c.angle, 6) for c in draw_many(5, 1.0, 200)}
    assert len(angles) > 100


def test_negative_strength_is_an_error():
    with pytest.raises(ValueError):
        Jitter(0, -1.0)


def test_values_line_up_by_position():
    """One value set is drawn per character, so the same position gets the same values."""
    a, b = Jitter(9, 1.0), Jitter(9, 1.0)
    assert [a.char() for _ in range(5)] == [b.char() for _ in range(5)]
    assert a.char() == b.char()


def test_wave_is_small_and_zero_when_off():
    jit = Jitter(0, 1.0)
    phase = jit.new_line_phase()
    size = 58.0
    for x in range(0, 2000, 37):
        assert abs(jit.wave(phase, x, size)) <= j.WAVE_LIMIT * size + 1e-9
    assert Jitter(0, 0.0).wave(phase, 123, size) == 0
