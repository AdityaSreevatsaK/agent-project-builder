"""RAG settings and bounded, in-memory document ingestion for generated projects.

Produces the same passages as the generated ``app/ingest.py``, so keep the limits,
chunking and identifiers in step with that template file. Only the order can differ:
this module sorts by plain file name on every platform, while the template sorts
paths, which ignores case on Windows.
Documents are private: errors here never contain document text, names or paths.
"""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

MIN_TOP_K, MAX_TOP_K, DEFAULT_TOP_K = 1, 5, 2
CORPUS_PATH = "data/documents.jsonl"
SAMPLE_CORPUS_PATH = "data/knowledge.jsonl"
EXTENSIONS = (".md", ".txt")
MAX_FILES = 30
MAX_FILE_BYTES = 200_000
MAX_REQUEST_BYTES = 2_000_000
MAX_NAME_LENGTH = 255
MAX_PASSAGES = 200
MAX_CORPUS_BYTES = 1_000_000
CHUNK_LIMIT = 600
# Same identifier contract as the generated app/knowledge.py loader.
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,79}")


class RagCorpusError(ValueError):
    """Documents were rejected. Messages are fixed text, safe to show to a user."""


@dataclass(frozen=True)
class CorpusFile:
    name: str
    bytes: int


@dataclass(frozen=True)
class RagCorpus:
    """Immutable corpus. Private fields stay out of repr, and so out of tracebacks."""
    payload: str = field(repr=False)
    files: tuple[CorpusFile, ...] = field(repr=False)

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self.payload.encode("ascii")).hexdigest()

    @property
    def passages(self) -> int:
        return self.payload.count("\n")

    @property
    def bytes(self) -> int:
        return len(self.payload)

    def summary(self) -> dict:
        """Describe the corpus for a plan, without names or text."""
        return {"files": len(self.files), "passages": self.passages, "bytes": self.bytes,
                "sha256": self.sha256, "path": CORPUS_PATH}


def rag_options(kind: str) -> dict | None:
    """Declare the optional RAG inputs supported by a template kind."""
    if kind != "rag":
        return None
    return {
        "top_k": {"min": MIN_TOP_K, "max": MAX_TOP_K, "default": DEFAULT_TOP_K},
        "documents": {"max_files": MAX_FILES, "max_file_bytes": MAX_FILE_BYTES,
                      "max_request_bytes": MAX_REQUEST_BYTES, "max_passages": MAX_PASSAGES,
                      "passage_characters": CHUNK_LIMIT, "extensions": list(EXTENSIONS)},
    }


def validate_rag_settings(settings: object) -> int:
    """Return the validated top_k from an exact {"top_k": int} object."""
    if not isinstance(settings, dict) or set(settings) != {"top_k"}:
        raise ValueError("RAG settings must contain only top_k")
    top_k = settings["top_k"]
    if type(top_k) is not int or not MIN_TOP_K <= top_k <= MAX_TOP_K:
        raise ValueError(f"top_k must be an integer from {MIN_TOP_K} to {MAX_TOP_K}")
    return top_k


def rag_environment(rag_settings: dict | None, has_corpus: bool) -> dict[str, str]:
    """Return the generated app's variables for user-supplied RAG values only."""
    result = {}
    if rag_settings is not None:
        result["AET_TOP_K"] = str(validate_rag_settings(rag_settings))
    if has_corpus:
        result["AET_KNOWLEDGE_PATH"] = CORPUS_PATH
    return result


def _chunk_text(text: str) -> list[str]:
    output: list[str] = []
    current: list[str] = []
    length = 0
    for word in text.split():
        if len(word) > CHUNK_LIMIT:
            raise RagCorpusError(f"A document contains a word longer than {CHUNK_LIMIT} characters")
        if current and length + 1 + len(word) > CHUNK_LIMIT:
            output.append(" ".join(current))
            current, length = [], 0
        length += len(word) + (1 if current else 0)
        current.append(word)
    if current:
        output.append(" ".join(current))
    return output


def _validate_name(name: str) -> None:
    if (not name or len(name) > MAX_NAME_LENGTH or any(char in "/\\:" for char in name)
            or any(unicodedata.category(char) in {"Cc", "Cs", "Zl", "Zp"} for char in name)):
        raise RagCorpusError("Document names must be plain file names without folders or control characters")
    if PurePosixPath(name).suffix.lower() not in EXTENSIONS:
        raise RagCorpusError("Only .md and .txt documents are supported")


def _read_entry(entry: object) -> tuple[str, str, int]:
    if (not isinstance(entry, dict) or set(entry) != {"name", "text"}
            or not isinstance(entry["name"], str) or not isinstance(entry["text"], str)):
        raise RagCorpusError("Each document must have only a name and text")
    name, text = entry["name"], entry["text"]
    _validate_name(name)
    try:
        size = len(text.encode("utf-8"))
    except UnicodeEncodeError:
        # Suppress the cause: it holds the document text.
        raise RagCorpusError("Documents must be valid UTF-8 text") from None
    if size > MAX_FILE_BYTES:
        raise RagCorpusError(f"Each document must be at most {MAX_FILE_BYTES} bytes")
    return name, text, size


def ingest_documents(documents: object) -> RagCorpus:
    """Build a corpus from [{"name": str, "text": str}] without touching the disk."""
    if not isinstance(documents, list) or not 1 <= len(documents) <= MAX_FILES:
        raise RagCorpusError(f"Supply between 1 and {MAX_FILES} .md or .txt documents")
    entries = sorted((_read_entry(entry) for entry in documents), key=lambda entry: entry[0])
    records: dict[str, str] = {}
    for name, text, _ in entries:
        slug = re.sub(r"[^a-z0-9-]", "-", PurePosixPath(name).stem.lower()).strip("-")
        if not slug:
            raise RagCorpusError("Document names must contain at least one letter a-z or digit")
        for index, chunk in enumerate(_chunk_text(text), start=1):
            passage_id = f"{slug[:60]}-{index:03d}"
            if not _ID.fullmatch(passage_id):
                raise RagCorpusError("A document name cannot be used as a passage identifier")
            if passage_id in records:
                raise RagCorpusError("Two document names are too similar; rename one of them")
            records[passage_id] = chunk
            if len(records) > MAX_PASSAGES:
                raise RagCorpusError(f"Documents produce more than {MAX_PASSAGES} passages")
    if not records:
        raise RagCorpusError("Documents contain no text")
    payload = "".join(json.dumps({"id": passage_id, "text": text}, ensure_ascii=True) + "\n"
                      for passage_id, text in records.items())
    if len(payload) > MAX_CORPUS_BYTES:
        raise RagCorpusError(f"The prepared corpus exceeds {MAX_CORPUS_BYTES} bytes")
    return RagCorpus(payload, tuple(CorpusFile(name, size) for name, _, size in entries))


def ingest_directory(source: str | Path) -> RagCorpus:
    """Build a corpus from a directory's top-level .md and .txt files."""
    root = Path(source).expanduser()
    documents = []
    try:
        if root.is_symlink() or not root.is_dir():
            raise RagCorpusError("The documents directory is missing or is a symbolic link")
        paths = [path for path in root.iterdir() if path.suffix.lower() in EXTENSIONS]
        if not 1 <= len(paths) <= MAX_FILES:
            raise RagCorpusError(f"Supply between 1 and {MAX_FILES} .md or .txt documents")
        for path in paths:
            if path.is_symlink() or not path.is_file():
                raise RagCorpusError("Documents must be regular files, not links or folders")
            with path.open("rb") as handle:
                data = handle.read(MAX_FILE_BYTES + 1)
            if len(data) > MAX_FILE_BYTES:
                raise RagCorpusError(f"Each document must be at most {MAX_FILE_BYTES} bytes")
            documents.append({"name": path.name, "text": data.decode("utf-8")})
    except UnicodeDecodeError:
        raise RagCorpusError("Documents must be valid UTF-8 text") from None
    except OSError:
        raise RagCorpusError("The documents directory could not be read") from None
    return ingest_documents(documents)
