"""Generate a local-first agent project from a registered bundled template."""
import ctypes
import errno
import json
import os
import re
import sys
import tempfile
from importlib.resources import files
from pathlib import Path

from .registry import DEFAULT_TEMPLATE, MANIFEST_FILE, MANIFEST_VERSION, get_template
from .provider_settings import validate_settings, apply_example
from .rag_corpus import CORPUS_PATH, DEFAULT_TOP_K, SAMPLE_CORPUS_PATH, RagCorpus, rag_environment

NAME_PATTERN = re.compile(r"^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$")
MODEL_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}$")
DEFAULT_OLLAMA_MODEL = "llama3.2:1b"
# Keep this export for callers of the existing generator module.
SUPPORTED_PROVIDERS = ("mock", "ollama", "openai", "azure-openai", "anthropic", "bedrock")
_DOCUMENTS_NOTE = f"""
**Documents:** this app answers from your own documents in `{CORPUS_PATH}`, not from the bundled sample described below (`{SAMPLE_CORPUS_PATH}`), which only the tests use. Git and Docker leave your documents file out, so copy or mount it yourself wherever else you run the app; if it is missing, questions and `/ready` return HTTP 503.
"""


class GenerationError(ValueError):
    """Raised when project creation cannot safely proceed."""


def validate_name(name: str) -> None:
    if not isinstance(name, str) or not NAME_PATTERN.fullmatch(name):
        raise GenerationError("name must be lowercase kebab-case, e.g. 'demo-agent'")
    if re.fullmatch(r"con|prn|aux|nul|com[1-9]|lpt[1-9]", name):
        raise GenerationError("name is reserved on Windows")


def generate(
    name: str,
    *,
    output_dir: str | Path = ".",
    template: str = DEFAULT_TEMPLATE,
    provider: str = "mock",
    model: str | None = None,
    provider_settings: dict | None = None,
    rag_settings: dict | None = None,
    corpus: RagCorpus | None = None,
) -> Path:
    validate_name(name)
    try:
        spec = get_template(template)
    except ValueError as exc:
        raise GenerationError(str(exc)) from exc
    if provider not in spec.providers:
        raise GenerationError(
            f"provider for '{template}' must be one of: {', '.join(spec.providers)}"
        )
    if provider != "ollama" and model is not None:
        raise GenerationError("--model can only be used with --provider ollama")
    selected_model = model if model is not None else DEFAULT_OLLAMA_MODEL
    if not MODEL_PATTERN.fullmatch(selected_model):
        raise GenerationError("invalid Ollama model name (no spaces or control characters allowed)")
    try:
        settings = validate_settings(template, provider, provider_settings)
        settings.update(rag_environment(rag_settings, corpus is not None))
    except ValueError as exc:
        raise GenerationError(str(exc)) from exc
    if spec.kind != "rag" and (rag_settings is not None or corpus is not None):
        raise GenerationError("RAG settings and documents require a RAG template")
    parent = Path(output_dir).resolve()
    if not parent.is_dir():
        raise GenerationError(f"output directory does not exist: {parent}")
    target = parent / name
    if target.exists() or target.is_symlink():
        raise GenerationError(f"refusing to overwrite existing path: {target}")
    source = files("aet_scaffolder").joinpath("templates", spec.directory)
    replacements = {
        "__PROJECT_NAME__": name,
        "__PACKAGE_NAME__": name.replace("-", "_"),
        "__PROVIDER__": provider,
        "__OLLAMA_MODEL__": selected_model,
    }
    try:
        with tempfile.TemporaryDirectory(prefix=".aet-", dir=str(parent)) as temporary:
            staging = Path(temporary) / name
            staging.mkdir()
            _copy_template(source, staging, replacements)
            if settings:
                example = staging / ".env.example"
                try:
                    updated = apply_example(example.read_text(encoding="utf-8"), settings)
                except ValueError as exc:
                    raise GenerationError(str(exc)) from exc
                example.write_text(updated, encoding="utf-8", newline="\n")
            _apply_rag_defaults(staging, rag_settings, corpus is not None)
            if corpus is not None:
                (staging / CORPUS_PATH).write_text(corpus.payload, encoding="ascii", newline="\n")
            (staging / MANIFEST_FILE).write_text(
                json.dumps(
                    {"schema_version": MANIFEST_VERSION, "template": spec.name},
                    indent=2,
                ) + "\n",
                encoding="utf-8",
                newline="\n",
            )
            # Recheck after staging: another process may have claimed the path.
            if target.exists() or target.is_symlink():
                raise GenerationError(f"refusing to overwrite existing path: {target}")
            _publish_without_replacing(staging, target)
    except OSError as exc:
        if exc.errno in (errno.EEXIST, errno.ENOTEMPTY):
            raise GenerationError(f"refusing to overwrite existing path: {target}") from exc
        raise GenerationError(f"could not generate project: {exc}") from exc
    return target


def _apply_rag_defaults(staging: Path, rag_settings: dict | None, has_corpus: bool) -> None:
    """Make the user's RAG values the app's own defaults, so that it needs no .env file."""
    config, readme = staging / "app" / "config.py", staging / "README.md"
    if rag_settings is not None:
        _replace_once(config, f"top_k: int = Field(default={DEFAULT_TOP_K},",
                      f"top_k: int = Field(default={rag_settings['top_k']},")
    if has_corpus:
        _replace_once(config, f'knowledge_path: str = "{SAMPLE_CORPUS_PATH}"',
                      f'knowledge_path: str = "{CORPUS_PATH}"')
        # Tenant corpora share the configured file name, so the hardened-mode path changes too.
        tenant = "data/tenants/<tenant>/"
        _replace_once(readme, tenant + Path(SAMPLE_CORPUS_PATH).name, tenant + Path(CORPUS_PATH).name)
        title = readme.read_text(encoding="utf-8").partition("\n")[0] + "\n"
        _replace_once(readme, title, title + _DOCUMENTS_NOTE)


def _replace_once(path: Path, old: str, new: str) -> None:
    """Edit a staged template file, failing rather than silently leaving the sample default."""
    content = path.read_text(encoding="utf-8")
    if content.count(old) != 1:
        raise GenerationError(f"template file {path.name} does not contain the expected default")
    path.write_text(content.replace(old, new), encoding="utf-8", newline="\n")


def _publish_without_replacing(staging: Path, target: Path) -> None:
    """Publish a fully staged directory atomically, never replacing a claimant.

    Linux's ordinary rename replaces an existing empty directory, so use
    renameat2(RENAME_NOREPLACE). Windows os.rename refuses existing targets.
    Unsupported platforms/filesystems fail closed rather than risking data loss.
    """
    if sys.platform.startswith("linux"):
        libc = ctypes.CDLL(None, use_errno=True)
        try:
            renameat2 = libc.renameat2
        except AttributeError as exc:
            raise GenerationError(
                "Atomic no-overwrite publication requires Linux renameat2 support"
            ) from exc
        renameat2.argtypes = (
            ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint
        )
        renameat2.restype = ctypes.c_int
        if renameat2(-100, os.fsencode(staging), -100, os.fsencode(target), 1) != 0:
            error = ctypes.get_errno()
            raise OSError(error, os.strerror(error), str(target))
    elif os.name == "nt":
        staging.rename(target)
    else:
        raise GenerationError(
            "Atomic no-overwrite publication is supported on Windows and Linux only"
        )


def _copy_template(src, dest: Path, replacements: dict[str, str]) -> None:
    for item in src.iterdir():
        if item.name == "__pycache__":
            continue
        path = dest / item.name.replace("_dot_", ".")
        if item.is_dir():
            path.mkdir()
            _copy_template(item, path, replacements)
        else:
            content = item.read_text(encoding="utf-8")
            for key, value in replacements.items():
                content = content.replace(key, value)
            path.write_text(content, encoding="utf-8", newline="\n")
