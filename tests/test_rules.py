\
import os
from pathlib import Path
import pytest

from core.rules import CARules

RULES_PATH = Path(__file__).resolve().parents[1] / "data" / "ca_rules.yaml"
rules = CARules.from_file(str(RULES_PATH))

def has_placeholders() -> bool:
    text = Path(RULES_PATH).read_text(encoding="utf-8")
    return "FILL FROM DOC" in text

@pytest.mark.skipif(has_placeholders(), reason="Fill actions from CA doc in data/ca_rules.yaml before running tests.")
def test_example_low_ph():
    # Example assertion; update thresholds after filling YAML
    res = rules.advise_ph(6.0)
    assert res["parameter"] == "pH"
    assert "LOW" in res["band"].upper()
    assert isinstance(res["action"], str) and len(res["action"]) > 0

@pytest.mark.skipif(has_placeholders(), reason="Fill actions from CA doc in data/ca_rules.yaml before running tests.")
def test_example_high_ph():
    res = rules.advise_ph(9.5)
    assert "HIGH" in res["band"].upper()
    assert isinstance(res["action"], str) and len(res["action"]) > 0

def test_unrealistic_ph_rejected():
    with pytest.raises(ValueError):
        rules.advise_ph(20.0)
