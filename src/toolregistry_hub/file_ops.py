"""Atomic file operations toolkit for LLM agents."""

import contextlib
import difflib
import hashlib
import os
import stat
import tempfile
import uuid
from pathlib import Path
from typing import Literal, TypedDict

from toolregistry import ToolTag

from ._metadata import tool_metadata


class ReadResult(TypedDict, total=False):
    """Result of ``FileOps.read``."""

    digest: str
    is_symlink: bool
    real_path: str
    content: str


class EditResult(TypedDict, total=False):
    """Result of ``FileOps.edit``."""

    diff: str
    digest: str


class WriteResult(TypedDict, total=False):
    """Result of ``FileOps.write``."""

    digest: str


class FileOps:
    """Core file operations with read/edit/write safety semantics."""

    # ======================
    #  Internal Helpers
    # ======================

    @staticmethod
    def _detect_encoding(raw: bytes) -> tuple[str, bytes]:
        """Detect file encoding from BOM bytes."""
        if raw.startswith(b"\xef\xbb\xbf"):
            return ("utf-8-sig", b"")
        if raw.startswith(b"\xff\xfe"):
            return ("utf-16-le", b"\xff\xfe")
        if raw.startswith(b"\xfe\xff"):
            return ("utf-16-be", b"\xfe\xff")
        return ("utf-8", b"")

    @staticmethod
    def _detect_line_ending(text: str) -> str:
        """Detect dominant line ending in text."""
        crlf_count = text.count("\r\n")
        lf_count = text.count("\n") - crlf_count
        return "\r\n" if crlf_count > lf_count else "\n"

    @staticmethod
    def _real_path(path: str) -> str:
        """Return absolute real path."""
        return os.path.realpath(os.path.abspath(path))

    @staticmethod
    def _digest(raw: bytes) -> str:
        """Return SHA-256 digest for file content."""
        return hashlib.sha256(raw).hexdigest()

    @staticmethod
    def _digest_file(path: str, buf_size: int = 65536) -> str:
        """Return SHA-256 digest by streaming the file without loading it all into memory."""
        h = hashlib.sha256()
        with open(path, "rb") as f:
            while chunk := f.read(buf_size):
                h.update(chunk)
        return h.hexdigest()

    @staticmethod
    def _read_raw(path: str) -> bytes:
        """Read file as bytes."""
        with open(path, "rb") as f:
            return f.read()

    @staticmethod
    def _decode(raw: bytes) -> tuple[str, str, bytes]:
        """Decode raw bytes preserving encoding metadata."""
        encoding, bom = FileOps._detect_encoding(raw)
        text = raw[len(bom) :].decode(encoding) if bom else raw.decode(encoding)
        return text, encoding, bom

    @staticmethod
    def _assert_not_symlink(path: str) -> None:
        """Reject writes through symlinks (leaf + parent components)."""
        # Leaf check: reject if the path itself is a symlink.
        if os.path.islink(path):
            raise ValueError(
                f"Refusing to write through symlink: {path}. "
                "Resolve the symlink and pass the real target path explicitly."
            )
        # Parent-directory check: walk up to catch a/b/c where ``a`` is a symlink.
        # Only checks components that actually exist on disk; nonexistent parents
        # (new file in new dir) are skipped — they will be mkdir'd by the caller
        # or fail naturally on write.
        parent = os.path.dirname(os.path.abspath(path))
        cur = parent
        while True:
            if os.path.exists(cur) and os.path.islink(cur):
                raise ValueError(
                    f"Refusing to write through symlinked parent: {cur} "
                    f"(from {path}). Resolve the symlink and pass the real target path."
                )
            nxt = os.path.dirname(cur)
            if nxt == cur:
                break
            # Stop once we leave the parent chain — no need to walk to "/"
            # if parent itself is shallow.
            if len(cur) < len(parent) and cur == os.path.dirname(parent):
                # already checked all ancestors of parent; can stop at filesystem root below
                pass
            cur = nxt
            if cur == os.path.dirname(cur):
                # reached filesystem root
                if os.path.islink(cur):
                    raise ValueError(
                        f"Refusing to write through symlink: {cur}. "
                        "Resolve the symlink and pass the real target path explicitly."
                    )
                break

    @staticmethod
    def _assert_digest(path: str, digest: str | None, raw: bytes) -> None:
        """Require and verify digest for existing file modifications."""
        if digest is None:
            raise ValueError(
                f"digest is required for existing file: {path}. "
                "Call read(path) first and pass the returned digest."
            )
        if digest != FileOps._digest(raw):
            raise ValueError("File changed since digest was issued; read it again")

    @staticmethod
    def _atomic_write(path: str, data: bytes) -> None:
        """Write *data* to *path* atomically, cross-platform.

        - Temp file is created in the same directory as *path* (same filesystem → atomic rename).
        - Name is randomised (pid + uuid) to avoid TOCTOU / predictable-name attacks.
        - Original permission bits are preserved when the target already exists.
        - Falls back to a direct (non-atomic) write if the atomic path fails
          (e.g. cross-device rename on some mounts).
        - Works on Linux, macOS, and Windows (``os.replace`` overwrites atomically on all three;
          ``chmod`` is best-effort on Windows where it only affects the read-only flag).
        """
        abs_path = os.path.abspath(path)
        parent = os.path.dirname(abs_path) or "."

        # Preserve permission bits if target exists (best-effort on Windows).
        orig_mode: int | None = None
        target_existed = os.path.exists(abs_path)
        if target_existed:
            with contextlib.suppress(OSError):
                orig_mode = stat.S_IMODE(os.stat(abs_path).st_mode)

        # Ensure parent directory exists (matches CCC's mkdir-before-write).
        if parent and not os.path.exists(parent):
            os.makedirs(parent, exist_ok=True)

        tmp_path: str | None = None
        try:
            # Use a randomised name in the same directory.  ``delete=False`` so
            # we control the lifecycle; ``os.replace`` needs the file closed
            # first on Windows.
            fd, tmp_path = tempfile.mkstemp(
                prefix=f".{Path(abs_path).name}.tmp.{os.getpid()}.",
                suffix=f".{uuid.uuid4().hex[:8]}",
                dir=parent,
            )
            try:
                if orig_mode is not None:
                    with contextlib.suppress(AttributeError, OSError, PermissionError):
                        os.fchmod(fd, orig_mode)  # noqa: SIM105 — suppress is clearer but this branch needs explicit comment
                os.write(fd, data)
                with contextlib.suppress(OSError):
                    os.fsync(fd)
            finally:
                os.close(fd)

            # Apply chmod after close for platforms where fchmod was unavailable.
            if orig_mode is not None:
                with contextlib.suppress(OSError):
                    os.chmod(tmp_path, orig_mode)

            # Atomic replace — overwrites on POSIX and Windows alike.
            os.replace(tmp_path, abs_path)
            tmp_path = None  # successfully moved; don't unlink

        except OSError:
            # Clean up temp file if we created one.
            if tmp_path is not None:
                with contextlib.suppress(OSError):
                    os.unlink(tmp_path)
            # Fallback: direct write (non-atomic but best we can do).
            try:
                with open(abs_path, "wb") as f:
                    f.write(data)
                    try:
                        f.flush()
                        os.fsync(f.fileno())
                    except OSError:
                        pass
                if orig_mode is not None:
                    with contextlib.suppress(OSError):
                        os.chmod(abs_path, orig_mode)
            except OSError:
                raise

        finally:
            if tmp_path is not None:
                with contextlib.suppress(OSError):
                    os.unlink(tmp_path)

    # ======================
    #  Public Tools
    # ======================

    @staticmethod
    @tool_metadata(
        tags={ToolTag.DESTRUCTIVE, ToolTag.FILE_SYSTEM},
        read_only_hint=True,
        destructive_hint=False,
        idempotent_hint=True,
        open_world_hint=False,
        title="Read File",
        extra={
            "output_schema": {
                "type": "object",
                "properties": {
                    "digest": {"type": "string"},
                    "is_symlink": {"type": "boolean"},
                    "real_path": {"type": "string"},
                    "content": {"type": "string"},
                },
                "additionalProperties": True,
            }
        },
    )
    def read(path: str, digest_only: bool = False) -> ReadResult:
        """Read text file content and return a digest for safe edits/writes.

        Symlinks are allowed for reading. Writes through symlinks are rejected,
        so callers should pass ``real_path`` to ``edit`` or ``write`` when
        ``is_symlink`` is true.

        Args:
            path: File path to read.
            digest_only: If True, return only metadata (digest, is_symlink,
                real_path) without file content. Useful when the caller only
                needs the digest for a subsequent edit or write.

        Returns:
            Dict with ``digest``, ``is_symlink``, ``real_path``, and
            (unless ``digest_only``) ``content``.
        """
        # Keys ordered so metadata serializes before content — if MCP
        # transport truncates large responses, digest/symlink info survives.
        if digest_only:
            return ReadResult(
                digest=FileOps._digest_file(path),
                is_symlink=os.path.islink(path),
                real_path=FileOps._real_path(path),
            )
        raw = FileOps._read_raw(path)
        text, _encoding, _bom = FileOps._decode(raw)
        return ReadResult(
            digest=FileOps._digest(raw),
            is_symlink=os.path.islink(path),
            real_path=FileOps._real_path(path),
            content=text,
        )

    @staticmethod
    @tool_metadata(
        tags={ToolTag.DESTRUCTIVE, ToolTag.FILE_SYSTEM},
        read_only_hint=False,
        destructive_hint=True,
        idempotent_hint=False,
        open_world_hint=False,
        title="Edit File",
        extra={
            "output_schema": {
                "type": "object",
                "properties": {
                    "diff": {"type": "string"},
                    "digest": {"type": "string"},
                },
                "additionalProperties": True,
            }
        },
    )
    def edit(
        path: str,
        old_string: str,
        new_string: str,
        digest: str,
        replace_all: bool = False,
        start_line: int | None = None,
    ) -> EditResult:
        """Replace exact string in file.

        Args:
            path: Absolute path to file.
            old_string: Exact text to find. Must not be empty.
            new_string: Replacement text (must differ from old_string).
            digest: SHA-256 digest returned by ``read(path)``.
            replace_all: Replace all occurrences instead of just one.
            start_line: Optional 1-based line number hint for disambiguation.

        Returns:
            Dict with ``diff`` and updated ``digest``.
        """
        if not old_string:
            raise ValueError("old_string must not be empty")
        if old_string == new_string:
            raise ValueError("old_string and new_string are identical")
        FileOps._assert_not_symlink(path)

        raw = FileOps._read_raw(path)
        FileOps._assert_digest(path, digest, raw)

        text, encoding, bom = FileOps._decode(raw)
        line_ending = FileOps._detect_line_ending(text)

        content = text.replace("\r\n", "\n")
        old_str = old_string.replace("\r\n", "\n")
        new_str = new_string.replace("\r\n", "\n")

        positions: list[int] = []
        start = 0
        while True:
            idx = content.find(old_str, start)
            if idx == -1:
                break
            positions.append(idx)
            start = idx + len(old_str)

        n = len(positions)
        if n == 0:
            raise ValueError("old_string not found in file")

        if n == 1:
            pos = positions[0]
            new_content = content[:pos] + new_str + content[pos + len(old_str) :]
        elif replace_all:
            new_content = content.replace(old_str, new_str)
        elif start_line is not None:

            def _pos_to_line(pos: int) -> int:
                return content[:pos].count("\n") + 1

            match_lines = [(pos, _pos_to_line(pos)) for pos in positions]
            closest = min(match_lines, key=lambda x: abs(x[1] - start_line))
            pos = closest[0]
            new_content = content[:pos] + new_str + content[pos + len(old_str) :]
        else:
            raise ValueError(
                f"old_string found {n} times in file. Use replace_all=True to "
                f"replace all occurrences, or provide start_line to disambiguate."
            )

        diff_output = "\n".join(
            difflib.unified_diff(
                content.splitlines(), new_content.splitlines(), lineterm=""
            )
        )

        if line_ending == "\r\n":
            new_content = new_content.replace("\n", "\r\n")

        encoded = bom + new_content.encode(encoding)
        FileOps._atomic_write(path, encoded)

        return EditResult(diff=diff_output, digest=FileOps._digest(encoded))

    @staticmethod
    @tool_metadata(
        tags={ToolTag.DESTRUCTIVE, ToolTag.FILE_SYSTEM},
        read_only_hint=False,
        destructive_hint=True,
        idempotent_hint=True,
        open_world_hint=False,
        title="Write File",
        extra={
            "output_schema": {
                "type": "object",
                "properties": {"digest": {"type": "string"}},
                "additionalProperties": True,
            }
        },
    )
    def write(
        path: str,
        content: str,
        digest: str | None = None,
        mode: Literal["overwrite", "append"] = "overwrite",
    ) -> WriteResult:
        """Write content to a file.

        Existing files require a digest from ``read(path)``.  New files can be
        created without a digest.  ``mode=\"append\"`` appends content without
        requiring the caller to provide the full original file content.

        Args:
            path: Destination file path.
            content: Content to write or append.
            digest: Required when the file already exists.
            mode: ``\"overwrite\"`` or ``\"append\"``.

        Returns:
            Dict with updated ``digest``.
        """
        if mode not in {"overwrite", "append"}:
            raise ValueError('mode must be "overwrite" or "append"')
        FileOps._assert_not_symlink(path)

        existing = b""
        if os.path.exists(path):
            existing = FileOps._read_raw(path)
            FileOps._assert_digest(path, digest, existing)

        if mode == "append" and existing:
            existing_text, encoding, bom = FileOps._decode(existing)
            raw = bom + (existing_text + content).encode(encoding)
        elif existing:
            # Overwrite existing file: preserve original encoding instead of
            # silently converting to utf-8 (e.g. utf-16 files would corrupt).
            # Normalise CRLF the same way ``edit`` does.
            _existing_text, encoding, bom = FileOps._decode(existing)
            # Detect dominant line ending of the existing file to preserve it.
            line_ending = FileOps._detect_line_ending(_existing_text)
            normalised = content.replace("\r\n", "\n")
            if line_ending == "\r\n":
                normalised = normalised.replace("\n", "\r\n")
            raw = bom + normalised.encode(encoding)
        else:
            raw = content.encode("utf-8")

        FileOps._atomic_write(path, raw)

        return WriteResult(digest=FileOps._digest(raw))

    # ======================
    #  Internal Utilities
    # ======================

    @staticmethod
    def _make_diff(ours: str, theirs: str) -> str:
        """Generate unified diff text between two strings."""
        return "\n".join(
            difflib.unified_diff(ours.splitlines(), theirs.splitlines(), lineterm="")
        )

    @staticmethod
    def _make_git_conflict(ours: str, theirs: str) -> str:
        """Generate git merge conflict marker text between two strings."""
        return f"<<<<<<< HEAD\n{ours}\n=======\n{theirs}\n>>>>>>> incoming\n"
