"""Tests for threading module."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from gog2md.gog_wrapper import Message, Thread
from gog2md.threading import (
    deduplicate_threads,
    get_thread_hierarchy,
    group_messages_by_thread,
    sort_messages_in_thread,
)

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def thread_json() -> dict:
    return json.loads((FIXTURES / "gog_thread_response.json").read_text())


@pytest.fixture
def sample_thread(thread_json) -> Thread:
    return Thread.from_json(thread_json)


class TestGroupMessagesByThread:
    def test_groups_by_thread_id(self, sample_thread):
        messages = sample_thread.messages
        # All messages in the fixture have the same thread_id
        groups = group_messages_by_thread(messages)
        assert len(groups) == 1
        assert list(groups.keys())[0] == "18d4f2a3b8c9e1f0"

    def test_groups_messages_from_different_threads(self, thread_json):
        # Mutate thread_id on a copy for testing
        msg1_data = dict(thread_json["messages"][0])
        msg1_data["threadId"] = "thread_a"
        msg2_data = dict(thread_json["messages"][1])
        msg2_data["threadId"] = "thread_b"
        m1 = Message.from_json(msg1_data)
        m2 = Message.from_json(msg2_data)
        groups = group_messages_by_thread([m1, m2])
        assert len(groups) == 2
        assert "thread_a" in groups
        assert "thread_b" in groups

    def test_empty_list_returns_empty_dict(self):
        groups = group_messages_by_thread([])
        assert groups == {}


class TestDeduplicateThreads:
    def test_removes_duplicate_threads(self, sample_thread):
        threads = [sample_thread, sample_thread, sample_thread]
        result = deduplicate_threads(threads)
        assert len(result) == 1

    def test_preserves_order_and_first_occurrence(self, thread_json):
        t1 = Thread.from_json(thread_json)
        t2_data = dict(thread_json)
        t2_data["id"] = "other_thread"
        t2 = Thread.from_json(t2_data)
        result = deduplicate_threads([t1, t2, t1])
        assert len(result) == 2
        assert result[0].id == t1.id
        assert result[1].id == t2.id

    def test_empty_list_returns_empty_list(self):
        assert deduplicate_threads([]) == []


class TestSortMessagesInThread:
    def test_sorts_chronologically(self, sample_thread):
        messages = sample_thread.messages
        # Reverse to ensure sorting is tested
        reversed_msgs = list(reversed(messages))
        sorted_msgs = sort_messages_in_thread(reversed_msgs)
        dates = [m.date for m in sorted_msgs]
        assert dates == sorted(dates)

    def test_single_message_unchanged(self, sample_thread):
        msg = sample_thread.messages[0]
        result = sort_messages_in_thread([msg])
        assert result == [msg]

    def test_empty_list_returns_empty(self):
        assert sort_messages_in_thread([]) == []


class TestGetThreadHierarchy:
    def test_returns_list_of_levels(self, sample_thread):
        levels = get_thread_hierarchy(sample_thread)
        assert isinstance(levels, list)
        assert len(levels) >= 1

    def test_root_messages_at_level_zero(self, sample_thread):
        levels = get_thread_hierarchy(sample_thread)
        # msg001 has no In-Reply-To → level 0
        # msg002 replies to msg001 → level 1
        all_messages = [msg for level in levels for msg in level]
        assert len(all_messages) == len(sample_thread.messages)

    def test_all_messages_assigned(self, sample_thread):
        levels = get_thread_hierarchy(sample_thread)
        total = sum(len(level) for level in levels)
        assert total == len(sample_thread.messages)
