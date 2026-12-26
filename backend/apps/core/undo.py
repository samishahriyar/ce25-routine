"""Pluggable undo/restore registry for ActivityLog entries."""
from collections.abc import Callable

_UNDO_HANDLERS: dict[str, Callable] = {}


def register_undo_handler(model_name: str, handler: Callable):
    _UNDO_HANDLERS[model_name] = handler


def can_undo_entry(entry) -> bool:
    if entry.reverted_at is not None:
        return False
    if entry.model_name not in _UNDO_HANDLERS:
        return False
    return entry.action in {"create", "update", "soft_delete", "restore", "reschedule", "cancel_day"}


def execute_undo(entry, user):
    handler = _UNDO_HANDLERS.get(entry.model_name)
    if handler is None:
        raise ValueError(f"Undo is not supported for {entry.model_name}.")
    return handler(entry, user)
