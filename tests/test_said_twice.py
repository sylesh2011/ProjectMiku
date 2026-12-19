"""Project Miku: a sentence the model wrote more than once in one reply is written and remembered once."""
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
LINE = "Neko says it's been running for about two hours and twenty minutes."


def load(layer):
    spec = importlib.util.spec_from_file_location(f"{layer}_po_contract_twice", ROOT / layer / "po_contract.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(params=["brain", "speech"])
def po(request):
    return load(request.param)


def parsed(po, raw, **kw):
    return po.extract_deep(raw, **kw)


def test_the_same_line_four_times_is_one(po):
    raw = "".join(f'[casual_neutral]"{LINE}"\n' for _ in range(4))
    got = parsed(po, raw, repeat_filter=True)
    assert got["speech"] == LINE and len(got["segments"]) == 1


def test_repeats_inside_one_segment_go_and_new_sentences_stay(po):
    raw = f'[casual_happy]"{LINE} {LINE} That is not long at all. {LINE}"'
    assert parsed(po, raw, repeat_filter=True)["speech"] == f"{LINE} That is not long at all."


def test_short_repeats_are_meant(po):
    assert parsed(po, '[casual_happy]"No. No. No."', repeat_filter=True)["speech"] == "No. No. No."


def test_a_decimal_point_does_not_split_a_sentence(po):
    line = "You have 3.5 gigabytes free."
    assert parsed(po, f'[casual_happy]"{line}"', repeat_filter=True)["speech"] == line


def test_with_the_repeat_filter_off_nothing_is_dropped(po):
    raw = f'[casual_neutral]"{LINE} {LINE}"'
    assert parsed(po, raw, repeat_filter=False)["speech"] == f"{LINE} {LINE}"
