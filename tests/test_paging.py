"""Tests for producer-side paging in Hub glue tools (#277 L1)."""

from __future__ import annotations

import json
import os
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from polyfetch import Fetch as PolyfetchFetch

from toolregistry_hub.fetch import Fetch
from toolregistry_hub.file_reader import FileReader
from toolregistry_hub.file_search import FileSearch, GrepPage


@pytest.fixture
def text_file(tmp_path):
    path = tmp_path / "sample.txt"
    path.write_text("".join(f"line {i}\n" for i in range(1, 11)))
    return str(path)


@pytest.fixture
def match_tree(tmp_path):
    (tmp_path / "a.txt").write_text("".join(f"needle {i}\n" for i in range(1, 7)))
    (tmp_path / "b.txt").write_text("".join(f"needle {i}\n" for i in range(7, 11)))
    return tmp_path


class TestFileReaderPaging:
    def test_first_page(self, text_file):
        result = FileReader.read(text_file, offset=1, limit=3)
        assert "1 | line 1" in result
        assert "3 | line 3" in result
        assert "4 | line 4" not in result
        assert "lines 1-3 of 10" in result
        assert "use offset=4 to read more" in result

    def test_middle_page(self, text_file):
        result = FileReader.read(text_file, offset=4, limit=3)
        assert "4 | line 4" in result
        assert "6 | line 6" in result
        assert "lines 4-6 of 10" in result
        assert "use offset=7 to read more" in result

    def test_last_page(self, text_file):
        result = FileReader.read(text_file, offset=8, limit=5)
        assert "8 | line 8" in result
        assert "10 | line 10" in result
        assert "lines 8-10 of 10" in result
        assert "use offset=" not in result

    def test_offset_past_end(self, text_file):
        result = FileReader.read(text_file, offset=50, limit=3)
        assert "lines none of 10" in result
        assert "use offset=" not in result

    def test_max_bytes_is_hard_cap_on_full_payload(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        Path("sample.txt").write_text("".join(f"line {i}\n" for i in range(1, 11)))
        result = FileReader.read("sample.txt", max_bytes=100)
        assert len(result.encode("utf-8")) <= 100
        assert "line 1" in result
        assert "use offset=" in result

    def test_max_bytes_pages_to_end(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        Path("f.txt").write_text("aaaa\n" * 5)
        offset = 1
        chunks = []
        pages = 0
        while offset is not None:
            result = FileReader.read("f.txt", offset=offset, max_bytes=60)
            assert len(result.encode("utf-8")) <= 60
            pages += 1
            header, _, body = result.partition("\n")
            chunks.extend(body.splitlines())
            if "use offset=" in header:
                offset = int(header.split("use offset=")[1].split()[0])
            else:
                offset = None
            assert pages < 10
        assert pages > 1
        assert chunks == [f"{i} | aaaa" for i in range(1, 6)]

    def test_max_bytes_unicode_boundary(self, tmp_path):
        path = tmp_path / "u.txt"
        path.write_text("ééé\n" * 3)
        result = FileReader.read(str(path), max_bytes=90)
        assert len(result.encode("utf-8")) <= 90
        assert "\ufffd" not in result

    def test_max_bytes_trimmed_to_empty_still_fits(self, text_file):
        result = FileReader.read(text_file, max_bytes=5)
        assert len(result.encode("utf-8")) <= 5

    def test_max_bytes_with_no_fitting_line_does_not_repeat_offset(
        self, tmp_path, monkeypatch
    ):
        monkeypatch.chdir(tmp_path)
        Path("f.txt").write_text("aaaa\n" * 5)
        result = FileReader.read("f.txt", offset=1, max_bytes=55)
        assert len(result.encode("utf-8")) <= 55
        assert "lines none of 5" in result
        assert "use offset=1" not in result

    @pytest.mark.parametrize(
        ("kwargs", "match"),
        [
            ({"offset": 0}, "offset"),
            ({"limit": 0}, "limit"),
            ({"max_bytes": 0}, "max_bytes"),
            ({"max_bytes": -1}, "max_bytes"),
            ({"max_bytes": True}, "max_bytes"),
        ],
    )
    def test_validation(self, text_file, kwargs, match):
        with pytest.raises(ValueError, match=match):
            FileReader.read(text_file, **kwargs)


class TestFileSearchGrepPaging:
    def test_first_page(self, match_tree):
        page = FileSearch.grep("needle", path=str(match_tree), limit=3)
        assert isinstance(page, GrepPage)
        assert len(page) == 3
        assert page.offset == 0
        assert page.next_offset == 3
        assert page.has_more is True
        assert page.returned == 3

    def test_middle_page(self, match_tree):
        page = FileSearch.grep("needle", path=str(match_tree), offset=3, limit=3)
        assert [r["content"] for r in page] == ["needle 4", "needle 5", "needle 6"]
        assert page.next_offset == 6
        assert page.has_more is True

    def test_last_page(self, match_tree):
        page = FileSearch.grep("needle", path=str(match_tree), offset=6, limit=5)
        assert len(page) == 4
        assert page.next_offset is None
        assert page.has_more is False

    def test_offset_past_end(self, match_tree):
        page = FileSearch.grep("needle", path=str(match_tree), offset=50, limit=3)
        assert page == []
        assert page.next_offset is None
        assert page.has_more is False
        assert page.returned == 0

    def test_legacy_max_results_keeps_head_behaviour(self, match_tree):
        page = FileSearch.grep("needle", path=str(match_tree), max_results=2)
        assert len(page) == 2
        assert page.next_offset == 2
        assert page.has_more is True

    def test_limit_overrides_max_results(self, match_tree):
        page = FileSearch.grep(
            "needle", path=str(match_tree), max_results=8, offset=1, limit=2
        )
        assert [r["content"] for r in page] == ["needle 2", "needle 3"]
        assert page.next_offset == 3

    def test_limit_zero_returns_empty(self, match_tree):
        page = FileSearch.grep("needle", path=str(match_tree), offset=2, limit=0)
        assert page == []
        assert page.offset == 2
        assert page.limit == 0
        assert page.next_offset is None

    def test_max_bytes_drops_trailing_rows(self, match_tree):
        page = FileSearch.grep("needle", path=str(match_tree), limit=10, max_bytes=120)
        assert 0 < len(page) < 10
        assert page.truncated_bytes is True
        assert page.next_offset == len(page)
        assert page.has_more is True
        payload = [dict(r) for r in page]
        assert page.byte_length == len(
            json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode(
                "utf-8"
            )
        )
        assert page.byte_length <= 120

    def test_max_bytes_trims_first_row_content(self, tmp_path):
        (tmp_path / "big.txt").write_text("needle " + "x" * 500 + "\n")
        page = FileSearch.grep("needle", path=str(tmp_path), max_bytes=100)
        assert len(page) == 1
        assert len(page[0]["content"]) < 506
        assert page.byte_length <= 100
        assert page.truncated_bytes is True

    def test_max_bytes_counts_json_escapes_when_trimming(self, tmp_path):
        (tmp_path / "esc.txt").write_text("needle " + "\\" * 100 + "\n")
        page = FileSearch.grep("needle", path=str(tmp_path / "esc.txt"), max_bytes=100)
        assert len(page) == 1
        assert page.byte_length <= 100
        assert page.truncated_bytes is True
        assert page[0]["content"]

    def test_max_bytes_too_small_for_a_match_raises(self, match_tree):
        with pytest.raises(ValueError, match="too small"):
            FileSearch.grep("needle", path=str(match_tree), max_bytes=20)

    def test_metadata_dict(self, match_tree):
        page = FileSearch.grep("needle", path=str(match_tree), offset=1, limit=2)
        meta = page.metadata
        assert meta["offset"] == 1
        assert meta["limit"] == 2
        assert meta["returned"] == 2
        assert meta["next_offset"] == 3
        assert meta["has_more"] is True
        assert meta["total"] is None

    @pytest.mark.parametrize(
        ("kwargs", "match"),
        [
            ({"offset": -1}, "offset"),
            ({"offset": True}, "offset"),
            ({"limit": -1}, "limit"),
            ({"limit": True}, "limit"),
            ({"max_bytes": 0}, "max_bytes"),
            ({"max_bytes": 1}, "max_bytes"),
            ({"max_bytes": True}, "max_bytes"),
        ],
    )
    def test_validation(self, match_tree, kwargs, match):
        with pytest.raises(ValueError, match=match):
            FileSearch.grep("needle", path=str(match_tree), **kwargs)

    def test_invalid_path_still_raises(self, tmp_path):
        with pytest.raises(FileNotFoundError):
            FileSearch.grep("x", path=os.path.join(tmp_path, "nope"))


class TestFetchPagingForwarding:
    def test_paging_arguments_forwarded_to_polyfetch(self, monkeypatch):
        mock_fetch = MagicMock(return_value={"content": "x"})
        monkeypatch.setattr(PolyfetchFetch, "fetch", mock_fetch)

        Fetch().fetch_content("https://example.com", offset=2, limit=5, max_bytes=100)

        mock_fetch.assert_called_once_with(
            mock_fetch.call_args.args[0],
            "https://example.com",
            timeout=30.0,
            proxy=None,
            strategy="auto",
            offset=2,
            limit=5,
            max_bytes=100,
        )

    def test_default_call_omits_paging_keys(self, monkeypatch):
        mock_fetch = MagicMock(return_value={"content": "x"})
        monkeypatch.setattr(PolyfetchFetch, "fetch", mock_fetch)

        Fetch().fetch_content("https://example.com")

        assert "offset" not in mock_fetch.call_args.kwargs
        assert "limit" not in mock_fetch.call_args.kwargs
        assert "max_bytes" not in mock_fetch.call_args.kwargs

    @pytest.mark.parametrize(
        ("kwargs", "match"),
        [
            ({"offset": -1}, "offset"),
            ({"offset": True}, "offset"),
            ({"limit": -1}, "limit"),
            ({"limit": True}, "limit"),
            ({"max_bytes": 0}, "max_bytes"),
            ({"max_bytes": True}, "max_bytes"),
        ],
    )
    def test_invalid_paging_arguments_raise_before_fetch(
        self, monkeypatch, kwargs, match
    ):
        mock_fetch = MagicMock(return_value={"content": "x"})
        monkeypatch.setattr(PolyfetchFetch, "fetch", mock_fetch)
        with pytest.raises(ValueError, match=match):
            Fetch().fetch_content("https://example.com", **kwargs)
        assert mock_fetch.call_count == 0
