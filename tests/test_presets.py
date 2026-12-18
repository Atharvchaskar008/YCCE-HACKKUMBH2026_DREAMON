"""Every dataset preset must be able to reach the field it claims to fill.

This guards a failure that is worse than a crash. If a preset names an input
field that its panel does not actually expose, the dashboard would print
"Amur tiger vs African lion (real, Ensembl TRPV3)" under the picker while the
module quietly ran on its cached synthetic fixture. The screen would be lying
about where the figures came from, which is the one thing this project claims
it never does. A missing file or a renamed textarea must break a test, not a
demonstration.
"""
import re
from pathlib import Path

import pytest

import server

ROOT = Path(__file__).resolve().parent.parent


def _panel_field_names(feature: str) -> set[str]:
    """Names the panel actually puts on an input the preset loader can find."""
    src = (ROOT / "features" / feature / "panel.js").read_text(encoding="utf-8")
    names = set(re.findall(r'\.name\s*=\s*"([^"]+)"', src))
    names |= set(re.findall(r'\.id\s*=\s*"([^"]+)"', src))
    names |= set(re.findall(r'fastaBox\(\s*(?:host|pair)\s*,\s*"([^"]+)"', src))
    names |= set(re.findall(r'data-field="([^"]+)"', src))
    return names


@pytest.mark.parametrize("feature", sorted(server.PRESETS))
def test_preset_feature_is_registered(feature):
    assert feature in server.FEATURES, (
        f"presets exist for {feature!r}, which is not a registered module"
    )


@pytest.mark.parametrize("feature", sorted(server.PRESETS))
def test_preset_has_a_panel(feature):
    assert (ROOT / "features" / feature / "panel.js").is_file()


def _all_presets():
    return [(f, p) for f, ps in server.PRESETS.items() for p in ps]


@pytest.mark.parametrize("feature,preset", _all_presets(),
                         ids=[f"{f}-{p['id']}" for f, p in _all_presets()])
def test_preset_files_exist_and_are_fasta(feature, preset):
    for field, rel in (preset.get("fields") or {}).items():
        f = ROOT / rel
        assert f.is_file(), f"{feature}/{preset['id']} points at a missing file: {rel}"
        head = f.read_text(encoding="utf-8")[:200].lstrip()
        assert head.startswith(">"), f"{rel} is not FASTA"


@pytest.mark.parametrize("feature,preset", _all_presets(),
                         ids=[f"{f}-{p['id']}" for f, p in _all_presets()])
def test_preset_fields_are_reachable_in_the_panel(feature, preset):
    """The bug this file exists for: a preset that fills nothing, silently."""
    exposed = _panel_field_names(feature)
    for field in (preset.get("fields") or {}):
        assert field in exposed, (
            f"preset {feature}/{preset['id']} says it fills {field!r}, but "
            f"features/{feature}/panel.js exposes no input with that name "
            f"(it exposes {sorted(exposed)}). The picker would claim this "
            f"dataset was loaded while the module ran on its cached fixture."
        )


@pytest.mark.parametrize("feature,preset", _all_presets(),
                         ids=[f"{f}-{p['id']}" for f, p in _all_presets()])
def test_preset_states_its_provenance(feature, preset):
    """A synthetic preset must say so; a real one must cite what it is."""
    note = preset.get("note", "")
    assert note.strip(), f"{feature}/{preset['id']} carries no provenance note"
    label = preset.get("label", "")
    if not preset.get("fields"):
        assert "SYNTHETIC" in note, (
            f"{feature}/{preset['id']} loads no real file, so its note must say "
            "SYNTHETIC in plain sight"
        )
    else:
        real = any(str(v).startswith("real_data/") for v in preset["fields"].values())
        if real:
            assert "real" in label.lower(), (
                f"{feature}/{preset['id']} serves real_data/ but its label does "
                "not say so"
            )
