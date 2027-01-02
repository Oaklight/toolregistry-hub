"""File and content search tools.

Provides glob-based file finding, regex content search (grep), and directory
tree display — the three most common file-discovery operations in agent
workflows.
"""

from __future__ import annotations

import fnmatch
import json
import re
from pathlib import Path
from typing import Annotated, TypedDict

from toolregistry import ToolTag
from toolregistry.tools.parameter_models import Doc

from ._metadata import tool_metadata
from .gitignore import GitIgnoreFilter

#: Shown in each tool's ``inputSchema`` so a model knows the filter is a
#: per-call choice rather than a fixed behaviour.  ``Doc`` is the public
#: toolregistry helper that attaches a description to an argument.
_RESPECT_GITIGNORE_DOC = Doc(
    "Honour .gitignore when searching. Omit to follow the repository (on "
    "inside a git checkout, off elsewhere); true always applies the rules "
    "found under the search root; false returns ignored paths too."
)

# Hard caps to prevent oversized returns
_MAX_GLOB_RESULTS = 1000
_MAX_GREP_RESULTS = 200
_MAX_TREE_ENTRIES = 2000


class GrepMatch(TypedDict):
    """One line matched by ``FileSearch.grep``."""

    file: str
    line_number: int
    content: str


class GrepPage(list[GrepMatch]):
    """One page of grep matches plus paging metadata.

    Behaves like a plain ``list[GrepMatch]``; paging metadata is exposed as
    attributes and through :attr:`metadata`:

    - ``offset``: 0-based index of the first match in this page.
    - ``limit``: effective page size (``limit`` or legacy ``max_results``).
    - ``returned``: number of matches in this page.
    - ``next_offset``: offset for the next call, or ``None`` at the end.
    - ``has_more``: whether more matches exist after this page.
    - ``total``: total matches when known (currently ``None``).
    - ``max_bytes``: byte cap applied, if any.
    - ``byte_length``: UTF-8 byte length of the compact JSON array payload.
    - ``truncated_bytes``: whether ``max_bytes`` cut or dropped rows.
    """

    def __init__(
        self,
        items: list[GrepMatch] | tuple[GrepMatch, ...] = (),
        *,
        offset: int = 0,
        limit: int = 0,
        next_offset: int | None = None,
        has_more: bool = False,
        total: int | None = None,
        max_bytes: int | None = None,
        byte_length: int = 0,
        truncated_bytes: bool = False,
    ) -> None:
        super().__init__(items)
        self.offset = offset
        self.limit = limit
        self.returned = len(self)
        self.next_offset = next_offset
        self.has_more = has_more
        self.total = total
        self.max_bytes = max_bytes
        self.byte_length = byte_length
        self.truncated_bytes = truncated_bytes

    @property
    def metadata(self) -> dict[str, object]:
        """Paging metadata as a plain dict."""
        return {
            "offset": self.offset,
            "limit": self.limit,
            "returned": self.returned,
            "next_offset": self.next_offset,
            "has_more": self.has_more,
            "total": self.total,
            "max_bytes": self.max_bytes,
            "byte_length": self.byte_length,
            "truncated_bytes": self.truncated_bytes,
        }


_MIN_JSON_ARRAY_BYTES = 2


def _validate_non_negative_int(value: object, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{name} must be a non-negative integer, got {value!r}")
    return value


def _validate_max_bytes(value: int | None) -> int | None:
    if value is None:
        return None
    if (
        isinstance(value, bool)
        or not isinstance(value, int)
        or value < _MIN_JSON_ARRAY_BYTES
    ):
        raise ValueError(
            f"max_bytes must be an integer >= {_MIN_JSON_ARRAY_BYTES}, got {value!r}"
        )
    return value


def _json_byte_length(value: object) -> int:
    text = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    return len(text.encode("utf-8"))


def _grep_row(row: GrepMatch, content: str) -> GrepMatch:
    """Return a copy of *row* with *content* replaced."""
    return GrepMatch(
        file=row["file"],
        line_number=row["line_number"],
        content=content,
    )


def _fit_row_content(row: GrepMatch, max_bytes: int) -> GrepMatch | None:
    """Return the longest content prefix of *row* that fits *max_bytes*.

    The length is measured on the compact JSON encoding, so characters that
    JSON escapes (quotes, backslashes, control characters) are counted at
    their encoded size rather than their raw UTF-8 size.
    """
    content = row.get("content", "")
    if not content:
        return None
    row_budget = max_bytes - _MIN_JSON_ARRAY_BYTES
    if _json_byte_length(_grep_row(row, "")) > row_budget:
        return None
    low, high = 1, len(content)
    best: GrepMatch | None = None
    while low <= high:
        mid = (low + high) // 2
        candidate = _grep_row(row, content[:mid])
        if _json_byte_length(candidate) <= row_budget:
            best = candidate
            low = mid + 1
        else:
            high = mid - 1
    return best


def _fit_grep_rows(
    rows: list[GrepMatch], max_bytes: int | None
) -> tuple[list[GrepMatch], bool, int]:
    """Cap a page of grep rows to *max_bytes* compact JSON bytes."""
    if max_bytes is None:
        payload = [dict(row) for row in rows]
        return list(rows), False, _json_byte_length(payload)

    kept: list[GrepMatch] = []
    sizes = [_json_byte_length(dict(row)) for row in rows]
    used = _MIN_JSON_ARRAY_BYTES
    truncated = False
    for index, row in enumerate(rows):
        extra = sizes[index] + (1 if kept else 0)
        if used + extra <= max_bytes:
            kept.append(row)
            used += extra
            continue
        truncated = True
        if not kept:
            candidate = _fit_row_content(row, max_bytes)
            if candidate is not None:
                kept.append(candidate)
                used = _MIN_JSON_ARRAY_BYTES + _json_byte_length(candidate)
        break
    return kept, truncated, used


def _resolve_grep_paging(
    offset: int,
    limit: int | None,
    max_results: int,
    max_bytes: int | None,
) -> tuple[int, int, int | None]:
    """Validate grep paging arguments and return (offset, limit, max_bytes)."""
    offset = _validate_non_negative_int(offset, "offset")
    if limit is not None:
        limit = _validate_non_negative_int(limit, "limit")
    max_bytes = _validate_max_bytes(max_bytes)
    effective_limit = limit if limit is not None else max_results
    if (
        isinstance(effective_limit, bool)
        or not isinstance(effective_limit, int)
        or effective_limit < 0
    ):
        raise ValueError(
            f"limit must be a non-negative integer, got {effective_limit!r}"
        )
    return offset, min(effective_limit, _MAX_GREP_RESULTS), max_bytes


def _collect_grep_matches(
    target: Path,
    regex: re.Pattern,
    *,
    recursive: bool,
    file_pattern: str | None,
    respect_gitignore: bool | None,
    needed: int,
) -> list[GrepMatch]:
    """Collect up to *needed* matches from a file or directory tree."""
    results: list[GrepMatch] = []
    if target.is_file():
        FileSearch._grep_file(target, regex, target.parent, results, needed)
        return results
    files = target.rglob("*") if recursive else target.iterdir()
    ignore = FileSearch._gitignore(target, respect_gitignore)
    for filepath in sorted(files):
        if len(results) >= needed:
            break
        if not filepath.is_file():
            continue
        if ignore is not None and ignore.is_ignored(filepath):
            continue
        if file_pattern and not fnmatch.fnmatch(filepath.name, file_pattern):
            continue
        FileSearch._grep_file(filepath, regex, target, results, needed)
    return results


def _build_grep_page(
    results: list[GrepMatch],
    *,
    offset: int,
    limit: int,
    max_bytes: int | None,
) -> GrepPage:
    """Slice one page from *results* and attach paging metadata."""
    raw_page = list(results[offset : offset + limit])
    has_more = len(results) > offset + len(raw_page)
    kept, truncated_bytes, byte_length = _fit_grep_rows(raw_page, max_bytes)
    if truncated_bytes and raw_page and not kept:
        raise ValueError(f"max_bytes={max_bytes} is too small to fit the first match")
    if truncated_bytes:
        if kept:
            has_more = has_more or len(raw_page) > len(kept)
            next_offset = offset + len(kept) if has_more else None
        else:
            has_more = False
            next_offset = None
    else:
        next_offset = offset + len(kept) if has_more else None
    return GrepPage(
        kept,
        offset=offset,
        limit=limit,
        next_offset=next_offset,
        has_more=has_more,
        total=None,
        max_bytes=max_bytes,
        byte_length=byte_length,
        truncated_bytes=truncated_bytes,
    )


class FileSearch:
    """File and content search tools."""

    @staticmethod
    @tool_metadata(
        defer=True,
        tags={ToolTag.FILE_SYSTEM, ToolTag.READ_ONLY},
        read_only_hint=True,
        idempotent_hint=True,
        open_world_hint=False,
    )
    def glob(
        pattern: str,
        root: str = ".",
        recursive: bool = True,
        respect_gitignore: Annotated[bool | None, _RESPECT_GITIGNORE_DOC] = None,
    ) -> list[str]:
        """Find files matching a glob pattern.

        Args:
            pattern: Glob pattern (e.g. ``"**/*.py"``, ``"src/**/*.ts"``).
            root: Root directory to search from. Defaults to current directory.
            recursive: Whether ``**`` matches subdirectories. Defaults to True.
            respect_gitignore: Skip paths ignored by ``.gitignore``.  ``None``
                (default) does so inside a git repository and does not outside
                one; ``True`` always applies the rules found under *root*;
                ``False`` disables the filter.

        Returns:
            List of matching file paths relative to *root*, sorted by
            modification time (most recent first).  Capped at 1000 results.

        Raises:
            FileNotFoundError: If *root* does not exist or is not a directory.
        """
        root_path = Path(root).resolve()
        if not root_path.is_dir():
            raise FileNotFoundError(
                f"Root is not a directory or does not exist: {root}"
            )

        if recursive:
            matches = list(root_path.glob(pattern))
        else:
            # Non-recursive: only match in the root directory itself
            matches = [p for p in root_path.glob(pattern) if p.parent == root_path]

        ignore = FileSearch._gitignore(root_path, respect_gitignore)
        if ignore is not None:
            matches = [p for p in matches if not ignore.is_ignored(p)]

        # Sort by modification time, most recent first
        matches.sort(key=lambda p: p.stat().st_mtime, reverse=True)

        # Cap results
        matches = matches[:_MAX_GLOB_RESULTS]

        return [str(p.relative_to(root_path)) for p in matches]

    @staticmethod
    @tool_metadata(
        defer=True,
        tags={ToolTag.FILE_SYSTEM, ToolTag.READ_ONLY},
        read_only_hint=True,
        idempotent_hint=True,
        open_world_hint=False,
    )
    def grep(
        pattern: str,
        path: str = ".",
        recursive: bool = True,
        file_pattern: str | None = None,
        max_results: int = 50,
        respect_gitignore: Annotated[bool | None, _RESPECT_GITIGNORE_DOC] = None,
        offset: int = 0,
        limit: int | None = None,
        max_bytes: int | None = None,
    ) -> GrepPage:
        """Search file contents using regex with producer-side paging.

        Matches are collected in file order and paged with ``offset`` and
        ``limit`` (or the legacy ``max_results``).  The returned
        :class:`GrepPage` is a ``list[GrepMatch]`` that also reports
        ``next_offset``, ``has_more``, ``byte_length`` and
        ``truncated_bytes``.  When a full page is returned
        (``len(results) == limit``) or ``has_more`` is true, call again with
        ``offset=next_offset``.

        Args:
            pattern: Regex pattern to search for.
            path: File or directory to search in. Defaults to current directory.
            recursive: Whether to search subdirectories. Defaults to True.
            file_pattern: Optional glob to filter files (e.g. ``"*.py"``).
            max_results: Legacy maximum number of match results per page.
                Used when ``limit`` is omitted and clamped to 200.
            respect_gitignore: Skip files ignored by ``.gitignore``.  ``None``
                (default) does so inside a git repository and does not outside
                one; ``True`` always applies the rules found under *path*;
                ``False`` disables the filter.  An explicitly named file is
                always searched.
            offset: 0-based index of the first match to return.
            limit: Maximum matches in this page (non-negative; clamped to
                200).  Overrides ``max_results`` when given; 0 returns an
                empty page.
            max_bytes: Optional hard cap on the UTF-8 byte length of the
                returned compact JSON array (>= 2).  Trailing rows are
                dropped, or the first row's ``content`` is trimmed to fit.

        Returns:
            A :class:`GrepPage` of dicts, each with keys:

            - ``file`` (str): path relative to search root
            - ``line_number`` (int): 1-based line number
            - ``content`` (str): the matching line (stripped)

            Paging metadata is available on ``offset``, ``limit``,
            ``returned``, ``next_offset``, ``has_more``, ``total``,
            ``max_bytes``, ``byte_length`` and ``truncated_bytes``.

        Raises:
            FileNotFoundError: If *path* does not exist.
            re.error: If *pattern* is not a valid regex.
            ValueError: If offset/limit/max_bytes is invalid, or max_bytes is
                too small to fit the first match.
        """
        offset, effective_limit, max_bytes = _resolve_grep_paging(
            offset, limit, max_results, max_bytes
        )

        target = Path(path).resolve()
        if not target.exists():
            raise FileNotFoundError(f"Path does not exist: {path}")

        regex = re.compile(pattern)
        if effective_limit == 0:
            return GrepPage(
                [],
                offset=offset,
                limit=0,
                next_offset=None,
                has_more=False,
                total=None,
                max_bytes=max_bytes,
                byte_length=_json_byte_length([]),
                truncated_bytes=False,
            )

        # One extra match beyond the page tells us whether has_more is true.
        results = _collect_grep_matches(
            target,
            regex,
            recursive=recursive,
            file_pattern=file_pattern,
            respect_gitignore=respect_gitignore,
            needed=offset + effective_limit + 1,
        )
        return _build_grep_page(
            results,
            offset=offset,
            limit=effective_limit,
            max_bytes=max_bytes,
        )

    @staticmethod
    def _grep_file(
        filepath: Path,
        regex: re.Pattern,
        base: Path,
        results: list[GrepMatch],
        max_results: int,
    ) -> None:
        """Search a single file for regex matches.

        Args:
            filepath: File to search.
            regex: Compiled regex pattern.
            base: Base directory for relative path calculation.
            results: Accumulator list to append matches to.
            max_results: Stop after this many total results.
        """
        try:
            text = filepath.read_text(errors="replace")
        except (OSError, PermissionError):
            return

        for line_num, line in enumerate(text.splitlines(), start=1):
            if len(results) >= max_results:
                return
            if regex.search(line):
                results.append(
                    GrepMatch(
                        file=str(filepath.relative_to(base)),
                        line_number=line_num,
                        content=line.strip(),
                    )
                )

    @staticmethod
    @tool_metadata(
        defer=True,
        tags={ToolTag.FILE_SYSTEM, ToolTag.READ_ONLY},
        read_only_hint=True,
        idempotent_hint=True,
        open_world_hint=False,
    )
    def tree(
        path: str = ".",
        max_depth: int = 3,
        show_hidden: bool = False,
        file_pattern: str | None = None,
        respect_gitignore: Annotated[bool | None, _RESPECT_GITIGNORE_DOC] = None,
    ) -> str:
        """Display directory tree structure.

        Args:
            path: Root directory. Defaults to current directory.
            max_depth: Maximum depth to display. Defaults to 3.
            show_hidden: Whether to show hidden files/directories.
            file_pattern: Optional glob to filter displayed files.
            respect_gitignore: Hide entries ignored by ``.gitignore``.  ``None``
                (default) does so inside a git repository and does not outside
                one; ``True`` always applies the rules found under *path*;
                ``False`` disables the filter.

        Returns:
            Tree-formatted string representation of the directory.

        Raises:
            FileNotFoundError: If *path* does not exist or is not a directory.
            ValueError: If *max_depth* is less than 1.
        """
        root = Path(path).resolve()
        if not root.is_dir():
            raise FileNotFoundError(
                f"Path is not a directory or does not exist: {path}"
            )
        if max_depth < 1:
            raise ValueError("max_depth must be 1 or greater.")

        lines: list[str] = [root.name + "/"]
        count = [0]  # mutable counter for the nested function
        ignore = FileSearch._gitignore(root, respect_gitignore)

        FileSearch._build_tree(
            root, "", max_depth, 1, show_hidden, file_pattern, ignore, lines, count
        )

        if count[0] >= _MAX_TREE_ENTRIES:
            lines.append(f"\n... truncated at {_MAX_TREE_ENTRIES} entries")

        return "\n".join(lines)

    @staticmethod
    def _list_entries(
        directory: Path,
        show_hidden: bool,
        file_pattern: str | None,
        ignore: GitIgnoreFilter | None = None,
    ) -> list[Path]:
        """List and filter directory entries for tree display.

        Sorts directories first, then by name.  Filters hidden entries
        and applies optional file glob pattern (directories always pass
        so the tree structure stays intact).

        Args:
            directory: Directory to list.
            show_hidden: Whether to include hidden entries.
            file_pattern: Optional glob to filter files.
            ignore: Optional ``.gitignore`` filter for the entries.

        Returns:
            Sorted, filtered list of entries, or empty list on
            permission error.
        """
        try:
            entries = sorted(
                directory.iterdir(), key=lambda e: (not e.is_dir(), e.name)
            )
        except PermissionError:
            return []

        if not show_hidden:
            entries = [e for e in entries if not e.name.startswith(".")]

        if ignore is not None:
            entries = [e for e in entries if not ignore.is_ignored(e)]

        if file_pattern:
            entries = [
                e
                for e in entries
                if e.is_dir() or fnmatch.fnmatch(e.name, file_pattern)
            ]

        return entries

    @staticmethod
    def _build_tree(
        directory: Path,
        prefix: str,
        max_depth: int,
        current_depth: int,
        show_hidden: bool,
        file_pattern: str | None,
        ignore: GitIgnoreFilter | None,
        lines: list[str],
        count: list[int],
    ) -> None:
        """Recursively build tree lines.

        Args:
            directory: Current directory to list.
            prefix: Indentation prefix for the current level.
            max_depth: Maximum depth to display.
            current_depth: Current recursion depth.
            show_hidden: Whether to show hidden entries.
            file_pattern: Optional glob to filter files.
            ignore: Optional ``.gitignore`` filter for the entries.
            lines: Accumulator for output lines.
            count: Single-element list used as a mutable counter.
        """
        if current_depth > max_depth:
            return

        entries = FileSearch._list_entries(directory, show_hidden, file_pattern, ignore)

        for i, entry in enumerate(entries):
            if count[0] >= _MAX_TREE_ENTRIES:
                return

            is_last = i == len(entries) - 1
            connector = "\u2514\u2500\u2500 " if is_last else "\u251c\u2500\u2500 "
            suffix = "/" if entry.is_dir() else ""
            lines.append(f"{prefix}{connector}{entry.name}{suffix}")
            count[0] += 1

            if entry.is_dir() and current_depth < max_depth:
                extension = "    " if is_last else "\u2502   "
                FileSearch._build_tree(
                    entry,
                    prefix + extension,
                    max_depth,
                    current_depth + 1,
                    show_hidden,
                    file_pattern,
                    ignore,
                    lines,
                    count,
                )

    @staticmethod
    def _gitignore(root: Path, respect: bool | None) -> GitIgnoreFilter | None:
        """Build the ``.gitignore`` filter for a search root.

        Args:
            root: Directory being searched.
            respect: ``None`` follows the repository (on inside a checkout,
                off elsewhere); ``True`` / ``False`` force the behaviour.

        Returns:
            A filter, or ``None`` when ignore rules should not be applied.
        """
        if respect is False:
            return None
        return GitIgnoreFilter.for_path(root, require_repo=respect is None)
