from pathlib import Path

import pytest

from collector.rules import load_rules

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "fixtures"


def read(name: str) -> str:
    return (FIXTURES / name).read_text("utf-8")


@pytest.fixture
def R():
    return load_rules(ROOT / "config" / "rules.yml")
