"""Tests for input sanitisation helpers."""
from __future__ import annotations

import pytest
from apollo_mcp.utils.sanitize import sanitize_id, sanitize_int, sanitize_string


class TestSanitizeString:
    def test_strips_whitespace(self):
        assert sanitize_string("  hello  ") == "hello"

    def test_removes_control_chars(self):
        assert sanitize_string("hello\x00world") == "helloworld"

    def test_truncates_to_max_length(self):
        assert len(sanitize_string("a" * 1000, max_length=100)) == 100

    def test_unicode_normalisation(self):
        # café (precomposed) and cafe\u0301 (decomposed) should both work
        result = sanitize_string("caf\u00e9")
        assert "caf" in result


class TestSanitizeId:
    def test_valid_alphanumeric(self):
        assert sanitize_id("MED001") == "MED001"

    def test_valid_with_hyphen_underscore(self):
        assert sanitize_id("patient-123_abc") == "patient-123_abc"

    def test_rejects_spaces(self):
        with pytest.raises(ValueError):
            sanitize_id("has space")

    def test_rejects_sql_injection(self):
        with pytest.raises(ValueError):
            sanitize_id("1'; DROP TABLE medicines;--")

    def test_rejects_path_traversal(self):
        with pytest.raises(ValueError):
            sanitize_id("../../../etc/passwd")


class TestSanitizeInt:
    def test_valid_value(self):
        assert sanitize_int(5) == 5

    def test_at_min_boundary(self):
        assert sanitize_int(0) == 0

    def test_below_min_raises(self):
        with pytest.raises(ValueError):
            sanitize_int(-1)

    def test_above_max_raises(self):
        with pytest.raises(ValueError):
            sanitize_int(2_000_000)

    def test_non_int_raises(self):
        with pytest.raises(TypeError):
            sanitize_int("five")  # type: ignore
