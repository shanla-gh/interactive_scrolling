"""Searchable Settings (Brief 015, M134 CP 134.6).

The index is built from what the pages really show: section headings, labels, checkboxes,
buttons, form-row labels and combo-box choices, each pointing at the widget that changes the
setting. A result opens its page, scrolls the widget into view, gives it keyboard focus and
marks it for a moment. Hidden widgets (an unavailable feature's section) are never offered, so
every result leads to a working control.
"""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (
    QAbstractButton,
    QComboBox,
    QFormLayout,
    QLabel,
    QWidget,
)

MIN_CHARS = 2
HIGHLIGHT_MS = 1600


@dataclass(frozen=True)
class Hit:
    page: str
    page_title: str
    text: str
    widget: QWidget


def _clean(text: str) -> str:
    return " ".join(text.replace("&", "").split())


def _target_of_label(label: QLabel) -> QWidget:
    """A form-row label points at its field; other labels at themselves."""
    buddy = label.buddy()
    if buddy is not None:
        return buddy
    parent = label.parentWidget()
    layout = parent.layout() if parent is not None else None
    stack = [layout] if layout is not None else []
    while stack:
        current = stack.pop()
        if isinstance(current, QFormLayout):
            for row in range(current.rowCount()):
                item = current.itemAt(row, QFormLayout.ItemRole.LabelRole)
                if item is not None and item.widget() is label:
                    field = current.itemAt(row, QFormLayout.ItemRole.FieldRole)
                    if field is not None and field.widget() is not None:
                        return field.widget()
                    if field is not None and field.layout() is not None:
                        inner = field.layout()
                        for i in range(inner.count()):
                            w = inner.itemAt(i).widget()
                            if w is not None and not isinstance(w, QLabel):
                                return w
        for i in range(current.count() if current is not None else 0):
            child = current.itemAt(i).layout()
            if child is not None:
                stack.append(child)
    return label


def build_index(pages: dict[str, QWidget], titles: dict[str, str]) -> list[Hit]:
    hits: list[Hit] = []
    for key, page in pages.items():
        title = titles[key]
        hits.append(Hit(key, title, title, page))
        for widget in page.findChildren(QWidget):
            if not widget.isVisibleTo(page):
                continue
            if isinstance(widget, QAbstractButton) and widget.text().strip():
                hits.append(Hit(key, title, _clean(widget.text()), widget))
            elif isinstance(widget, QLabel) and widget.text().strip():
                text = _clean(widget.text())
                if len(text) <= 160:  # headings and field names; long hints are prose
                    hits.append(Hit(key, title, text, _target_of_label(widget)))
                else:
                    hits.append(Hit(key, title, text[:157] + "...", widget))
            elif isinstance(widget, QComboBox):
                for i in range(widget.count()):
                    text = _clean(widget.itemText(i))
                    if text:
                        hits.append(Hit(key, title, f"{text} (choice)", widget))
    return hits


def search(index: list[Hit], query: str, limit: int = 40) -> list[Hit]:
    words = [w for w in query.lower().split() if w]
    if len(query.strip()) < MIN_CHARS or not words:
        return []
    scored: list[tuple[int, int, Hit]] = []
    seen: set[tuple[str, int]] = set()
    for order, hit in enumerate(index):
        haystack = f"{hit.text} {hit.page_title}".lower()
        if not all(w in haystack for w in words):
            continue
        key = (hit.text.lower(), id(hit.widget))
        if key in seen:
            continue
        seen.add(key)
        text = hit.text.lower()
        score = 0 if text.startswith(words[0]) else (1 if words[0] in text else 2)
        scored.append((score, order, hit))
    scored.sort(key=lambda s: (s[0], s[1]))
    return [hit for _, _, hit in scored[:limit]]


def reveal(widget: QWidget, scroll_area) -> None:  # type: ignore[no-untyped-def]
    """Scroll to the widget, focus it and mark it briefly (``searchHit`` property)."""
    if scroll_area is not None and hasattr(scroll_area, "ensureWidgetVisible"):
        scroll_area.ensureWidgetVisible(widget, 40, 40)
    widget.setFocus()
    widget.setProperty("searchHit", True)
    _repolish(widget)

    def clear() -> None:
        widget.setProperty("searchHit", False)
        _repolish(widget)

    QTimer.singleShot(HIGHLIGHT_MS, clear)


def _repolish(widget: QWidget) -> None:
    style = widget.style()
    style.unpolish(widget)
    style.polish(widget)
    widget.update()
