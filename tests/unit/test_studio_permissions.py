"""Approved Watch Studio / Dual Feed rules (Brief 012, M89): permission matrix and mappings."""

from __future__ import annotations

from interactive_scrolling.gestures.types import GestureType
from interactive_scrolling.integrations.studio.permissions import (
    FeedId,
    Grants,
    QueueEntry,
    QueueRules,
    WatchAction,
    gesture_target,
    watch_action,
)

G = GestureType


def test_queue_permissions_follow_the_approved_matrix() -> None:
    rules = QueueRules(host="Alex")
    mine = QueueEntry("v1", "Sam")
    theirs = QueueEntry("v2", "Alex")
    assert rules.can_add("Sam") and rules.can_add("Alex")
    assert rules.can_remove("Sam", mine) and not rules.can_remove("Sam", theirs)
    assert rules.can_remove("Alex", mine)  # the host removes any pending entry
    assert rules.can_reorder("Alex") and not rules.can_reorder("Sam")
    assert not rules.can_control_playback("Sam") and rules.can_control_playback("Alex")
    assert not rules.can_remove("Alex", QueueEntry("v3", "Sam", pending=False))
    rules.grants = Grants(playback=True, manage_queue=True)
    assert rules.can_remove("Sam", theirs) and rules.can_reorder("Sam")
    assert rules.can_control_playback("Sam")
    assert not rules.can_manage_permissions("Sam") and rules.can_manage_permissions("Alex")


def test_watch_studio_gesture_mappings() -> None:
    assert watch_action(G.INDEX_SWIPE_UP, queue_mode=False, has_next=True) is WatchAction.NONE
    assert watch_action(G.INDEX_SWIPE_RIGHT, False, False) is WatchAction.FORWARD_10
    assert watch_action(G.INDEX_SWIPE_LEFT, False, False) is WatchAction.BACK_10
    assert watch_action(G.STOP_GESTURE, False, False) is WatchAction.TOGGLE
    assert watch_action(G.HALF_HEART, True, True) is WatchAction.NONE
    assert watch_action(G.INDEX_SWIPE_UP, True, True) is WatchAction.NEXT_QUEUED
    assert watch_action(G.INDEX_SWIPE_DOWN, True, True) is WatchAction.PREVIOUS
    # No further queued video: the single-video behaviour (never suggested content).
    assert watch_action(G.INDEX_SWIPE_UP, True, has_next=False) is WatchAction.NONE


def test_a_gesture_never_targets_both_feeds() -> None:
    a, b = FeedId("Alex"), FeedId("Sam")
    assert gesture_target([a, b], None) is None
    assert gesture_target([a, b], b) == b
    assert gesture_target([a], None) == a
    assert gesture_target([a, b], FeedId("Kim")) is None
