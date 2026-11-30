"""Brief 015.2 (M146): room text chat inside the encrypted, approved session."""

from __future__ import annotations

import time

from interactive_scrolling.ui.chat_panel import ChatController, ChatPanel
from tests.helpers import wait_until
from tests.integration.test_coop import join, pair  # noqa: F401 - fixture


def test_chat_needs_approval_and_refuses_floods_and_control_characters(pair) -> None:  # noqa: F811
    host, guest, code, _browser, _hd, guest_dispatcher = pair
    at_host: list = []
    host.on_chat = at_host.append
    join(host, guest, code, guest_dispatcher, approve=False)
    assert not guest.send_chat("hi before approval")
    host.approve()
    assert wait_until(lambda: guest.approved)
    assert guest.send_chat("hello")
    assert wait_until(lambda: [m["text"] for m in at_host] == ["hello"])
    guest._send({"type": "chat", "text": "ring\x07bell"})  # a hand-made line with a control char
    guest._send({"type": "chat", "text": "x" * 301})
    time.sleep(0.3)
    assert [m["text"] for m in at_host] == ["hello"]  # both refused
    time.sleep(1.1)
    for i in range(6):
        guest.send_chat(f"spam {i}")
    time.sleep(0.5)
    assert 1 < len(at_host) <= 4  # three per second at most


def test_chat_lines_are_plain_text_and_forgotten_at_the_end(qtbot) -> None:  # type: ignore[no-untyped-def]
    sent: list[str] = []
    c = ChatController()
    panel = ChatPanel(c)
    qtbot.addWidget(panel)
    assert c.send("hi") == "Not connected to your friend."
    c.sync_session(True, "Alex", lambda text: sent.append(text) or True)
    assert c.send("  hello\n  there ") is None and sent == ["hello there"]
    c.on_session_message({"text": "<b>bold</b> <a href='x'>link</a>"})
    qtbot.waitUntil(lambda: len(c.lines) == 2)
    shown = panel.list.item(1).text()
    assert "<b>bold</b>" in shown  # shown literally, never interpreted
    c.sync_session(False, None, None)
    assert (
        c.lines == []
        and panel.list.count() == 0
        and not panel.isVisibleTo(panel.parentWidget() or panel)
    )
