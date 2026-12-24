"""Ensure the TruffleHog scanner image version always comes from the pinned action."""

import re
from pathlib import Path


def test_trufflehog_scanner_version_is_derived_from_pinned_action() -> None:
    workflow = (
        Path(__file__).resolve().parents[1] / ".github" / "workflows" / "secret-scan.yml"
    ).read_text(encoding="utf-8")
    steps = re.split(r"(?m)^ {6}- ", workflow)[1:]

    scans = [i for i, step in enumerate(steps) if re.search(r"(?m)^ *uses:.*trufflehog", step)]
    assert len(scans) == 1, "Expected exactly one TruffleHog action"
    assert re.search(
        r"(?m)^ *uses: *trufflesecurity/trufflehog@[0-9a-f]{40} +# *v[0-9]+[.][0-9]+[.][0-9]+ *$",
        steps[scans[0]],
    ), "TruffleHog action must be SHA-pinned with a vX.Y.Z comment"
    assert re.findall(r"(?m)^ *version: *(.*?) *$", steps[scans[0]]) == [
        "${{ steps.scanner.outputs.version }}"
    ], "Scanner version must come from the derived step output"

    derived = [i for i, step in enumerate(steps) if re.search(r"(?m)^ *id: *scanner *$", step)]
    assert len(derived) == 1 and derived[0] < scans[0], "Version must be derived before the scan"
    assert 'echo "version=$version" >> "$GITHUB_OUTPUT"' in steps[derived[0]]

    # Comments may mention versions; anything else would bypass the derived value.
    code = re.sub(r"(?m)(^|[ \t])#.*$", "", workflow)
    literals = re.findall(r"[0-9]+[.][0-9]+[.][0-9]+|(?<!-)\blatest\b", code)
    assert literals == [], "Scanner version must not be hardcoded"
