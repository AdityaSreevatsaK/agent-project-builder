"""Non-credential configuration contract for the existing cloud integrations.

Only declared fields are accepted. Values are example configuration, not
credentials, provider availability checks or authorisation to make live calls.
"""
from __future__ import annotations

import re
from urllib.parse import urlsplit

_IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,159}")
_REGION = re.compile(r"[a-z]{2}(?:-gov)?-[a-z]+-[0-9]+")
_VERSION = re.compile(r"[A-Za-z0-9][A-Za-z0-9.-]{0,63}")
_HOST = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9.-]{0,251}[A-Za-z0-9])?")


def fields_for(template: str, provider: str) -> list[dict]:
    common = {
        "openai": [("AET_OPENAI_MODEL", "OpenAI model", "identifier", True)],
        "anthropic": [("AET_ANTHROPIC_MODEL", "Anthropic model", "identifier", True)],
        "bedrock": [("AET_BEDROCK_MODEL_ID", "Bedrock model ID", "identifier", True),
                    ("AET_AWS_REGION", "AWS region", "region", template == "strands-agent")],
        "azure-openai": [("AET_AZURE_OPENAI_DEPLOYMENT", "Azure deployment", "identifier", True),
                         ("AET_AZURE_OPENAI_ENDPOINT", "Azure HTTPS origin", "https-origin", True),
                         ("AET_AZURE_OPENAI_API_VERSION", "Azure API version", "version", True)],
    }
    fields = list(common.get(provider, []))
    if template == "llamaindex-rag" and provider == "azure-openai":
        fields.insert(0, ("AET_AZURE_OPENAI_MODEL", "Azure model", "identifier", True))
    return [{"key": key, "label": label, "kind": kind, "required_for_live_use": required}
            for key, label, kind, required in fields]


def _valid(value: str, kind: str) -> bool:
    # No whitespace, quotes, dotenv interpolation, comments or control chars.
    if kind == "identifier":
        return _IDENTIFIER.fullmatch(value) is not None
    if kind == "region":
        return _REGION.fullmatch(value) is not None
    if kind == "version":
        return _VERSION.fullmatch(value) is not None
    if kind == "https-origin":
        if len(value) > 270 or not re.fullmatch(r"https://[A-Za-z0-9.-]+(?::443)?/?", value):
            return False
        try:
            url = urlsplit(value)
            return bool(url.hostname and _HOST.fullmatch(url.hostname)
                        and all(re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?", label)
                                for label in url.hostname.split("."))
                        and url.port in (None, 443))
        except ValueError:
            return False
    return False


def validate_settings(template: str, provider: str, values: dict | None = None) -> dict[str, str]:
    if values is None:
        return {}
    if not isinstance(values, dict):
        raise ValueError("Provider settings must be a JSON object")
    fields = {field["key"]: field for field in fields_for(template, provider)}
    result = {}
    for key, value in values.items():
        if key not in fields:
            raise ValueError("Unknown or incompatible provider setting; credential fields are not accepted")
        if not isinstance(value, str) or not _valid(value, fields[key]["kind"]):
            raise ValueError(f"Invalid value for {key}; enter non-secret model configuration only")
        result[key] = value
    return dict(sorted(result.items()))


def parse_assignments(assignments: list[str]) -> dict[str, str]:
    result = {}
    for assignment in assignments:
        key, separator, value = assignment.partition("=")
        if not separator or not key or key in result:
            raise ValueError("Use unique --provider-setting KEY=VALUE arguments")
        result[key] = value
    return result


def apply_example(text: str, settings: dict[str, str]) -> str:
    """Replace only the exact existing declaration, never append arbitrary keys."""
    for key, value in settings.items():
        pattern = re.compile(r"^" + re.escape(key) + r"=[^\r\n]*$", re.MULTILINE)
        text, count = pattern.subn(lambda _: f"{key}={value}", text)
        if count != 1:
            raise ValueError(f"Bundled example does not contain exactly one {key} declaration")
    return text
