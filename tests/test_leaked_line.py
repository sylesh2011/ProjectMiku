"""Project Miku: text the quick-reply model invents in double square brackets, and a field behind it, are not said."""
import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "speech"))
import hane_parser as hp                                          # noqa: E402

LEAK = "[[CRITICAL: OUTPUT EXACTLY ONE LINE: status: ok \u2014 NO PREAMBLE, NO OTHER TEXT.]]"
CASES = [(LEAK + "status: ok", ""), ("[casual_neutral] status: ok", ""), (LEAK + "Hello there.", "Hello there."),
         (LEAK + "reply: Hello there.", "Hello there."), ("Hello there.", "Hello there."),
         ("status: ok\nreply: Hello there.", "Hello there.")]


def load(layer):
    spec = importlib.util.spec_from_file_location(f"{layer}_po_contract_leak", ROOT / layer / "po_contract.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("layer", ["brain", "speech"])
@pytest.mark.parametrize("raw, reply", CASES)
def test_parse_surface(layer, raw, reply):
    assert load(layer).parse_surface(raw)["reply"] == reply


@pytest.mark.parametrize("raw, reply", CASES)
def test_the_voice_reads_the_same_as_it_streams(raw, reply):
    extractor = hp.SurfaceSpeechExtractor()
    said = []
    for i in range(0, len(raw), 7):
        said += extractor.feed(raw[i:i + 7])
    said += extractor.flush()
    assert "".join(text for _, text in said).strip() == reply
