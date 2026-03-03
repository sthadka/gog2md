"""Thread grouping, deduplication, and chronological sorting."""

from __future__ import annotations

from .gog_wrapper import Message, Thread


def group_messages_by_thread(messages: list[Message]) -> dict[str, list[Message]]:
    """Group messages by thread_id."""
    groups: dict[str, list[Message]] = {}
    for msg in messages:
        groups.setdefault(msg.thread_id, []).append(msg)
    return groups


def deduplicate_threads(threads: list[Thread]) -> list[Thread]:
    """Remove duplicate threads (by thread ID), preserving first occurrence."""
    seen: set[str] = set()
    result: list[Thread] = []
    for thread in threads:
        if thread.id not in seen:
            seen.add(thread.id)
            result.append(thread)
    return result


def sort_messages_in_thread(messages: list[Message]) -> list[Message]:
    """Sort messages chronologically (by date)."""
    return sorted(messages, key=lambda m: m.date)


def get_thread_hierarchy(thread: Thread) -> list[list[Message]]:
    """
    Analyze In-Reply-To and References headers to determine message hierarchy.

    Returns list of levels, where each level contains messages at that depth.
    Messages without In-Reply-To are at level 0 (root).

    Note: future feature, not used in initial implementation.
    """
    # Build a map from message-id to Message
    msg_by_id: dict[str, Message] = {}
    for msg in thread.messages:
        mid = msg.get_header("Message-ID")
        if mid:
            msg_by_id[mid.strip()] = msg

    # Assign depth based on In-Reply-To chain
    depth: dict[str, int] = {}

    def get_depth(msg: Message) -> int:
        mid = msg.get_header("Message-ID") or msg.id
        if mid in depth:
            return depth[mid]
        in_reply_to = msg.get_header("In-Reply-To")
        if in_reply_to and in_reply_to.strip() in msg_by_id:
            parent = msg_by_id[in_reply_to.strip()]
            d = get_depth(parent) + 1
        else:
            d = 0
        depth[mid] = d
        return d

    for msg in thread.messages:
        get_depth(msg)

    # Group by depth
    max_depth = max(depth.values(), default=0) if depth else 0
    levels: list[list[Message]] = [[] for _ in range(max_depth + 1)]
    for msg in thread.messages:
        mid = msg.get_header("Message-ID") or msg.id
        d = depth.get(mid, 0)
        levels[d].append(msg)

    return levels
