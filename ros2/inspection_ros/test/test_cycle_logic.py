"""Deterministic part correlation and routing, independent of DDS."""
import pytest

from inspection_ros.cycle_logic import CycleLogic

FRAME = "inspection_camera_optical_frame"
A = (10_000_000_000, FRAME)
B = (11_000_000_000, FRAME)


@pytest.mark.parametrize("code", [1, 2, 3])
def test_route_once_and_ignore_duplicate(code):
    c = CycleLogic(3.)
    c.begin("a", A, 1.)
    assert c.pending and sum(c.counts) == 0
    assert c.decide(A, code, 40., 20., A[0], 1.1)
    assert c.state == code and c.counts[code - 1] == 1
    assert not c.decide(A, 1, 40., 20., A[0], 1.2)
    assert not c.expire(A[0], 5.)
    assert sum(c.counts) == 1


def test_old_accept_cannot_route_new_part_even_when_fresh():
    c = CycleLogic(3.)
    c.begin("a", A, 1.)
    c.decide(A, 1, 40., 20., A[0], 1.1)
    c.begin("b", B, 2.)
    for key in (A, (B[0], "wrong_frame"), None):
        assert not c.decide(key, 1, 40., 20., B[0], 2.1)
        assert c.pending and c.counts == [1, 0, 0, 0]
    assert c.decide(B, 3, 42., 20., B[0], 2.2)
    assert c.counts == [1, 0, 1, 0]


@pytest.mark.parametrize("now,wall", [
    (A[0], 4.), (A[0]+3_000_000_000, 1.1),
    (A[0]-1, 1.1), (A[0], 0.9),
])
def test_expired_accept_cannot_release_even_before_timer(now, wall):
    c = CycleLogic(3.)
    c.begin("a", A, 1.)
    assert c.decide(A, 1, 40., 20., now, wall)
    assert c.state == c.SAFETY_HOLD and c.counts == [0, 0, 0, 1]


def test_missing_result_and_late_replay():
    c = CycleLogic(3.)
    c.begin("a", A, 1.)
    assert c.expire(A[0], 4.)
    assert not c.decide(A, 1, 40., 20., A[0], 4.1)
    c.begin("b", B, 5.)
    assert not c.decide(A, 1, 40., 20., B[0], 5.1)
    assert c.expire(B[0], 8.)
    assert c.counts == [0, 0, 0, 2]


@pytest.mark.parametrize("code,length,width", [(0,40.,20.), (1,float("nan"),20.), (1,10.,20.)])
def test_invalid_matching_result_holds(code, length, width):
    c = CycleLogic(3.)
    c.begin("a", A, 1.)
    assert c.decide(A, code, length, width, A[0], 1.1)
    assert c.reason == "invalid_decision" and c.counts == [0, 0, 0, 1]


def test_arrival_cannot_replace_pending_or_reuse_stamp():
    c = CycleLogic(3.)
    c.begin("a", A, 1.)
    with pytest.raises(RuntimeError):
        c.begin("b", B, 2.)
    c.expire(A[0], 4.)
    with pytest.raises(ValueError):
        c.begin("b", A, 5.)
