"""Tests for Bonus B1: StickyRouter canary session routing."""

from lab.canary import StickyRouter


def test_sticky_session_does_not_flip_when_percent_increases():
    router = StickyRouter(salt="test-salt")
    router.set_percent(10)
    # Find a session that lands in stable at 10% but would be canary at 90%
    target_sid = None
    for i in range(200):
        sid = f"sess-{i}"
        b = router.bucket(sid)
        if 10 <= b < 90:
            target_sid = sid
            break
    assert target_sid is not None

    first = router.assign(target_sid)
    assert first == "stable"

    # Increase canary percentage to 90%: existing session must stay on stable
    router.set_percent(90)
    assert router.assign(target_sid) == "stable"


def test_abort_keeps_existing_canary_and_routes_new_to_stable():
    router = StickyRouter(salt="test-salt")
    router.set_percent(100)
    assert router.assign("s-b") == "canary"
    assert router.assign("s-a") == "canary"

    to_drain = router.abort()
    assert to_drain == ["s-a", "s-b"]
    assert router.canary_percent == 0
    assert router.aborted is True

    # Existing canary sessions stay canary until ended; new sessions go stable
    assert router.assign("s-a") == "canary"
    assert router.assign("s-new") == "stable"

    router.end_session("s-a")
    assert router.assign("s-a") == "stable"
