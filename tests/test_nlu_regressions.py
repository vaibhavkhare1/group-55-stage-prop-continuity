"""Language failures found by the additional evaluation become explicit regressions."""
import pytest

from src.contracts import Clarification, Intent, ResolvedRequest
from src.data.db import get_engine
from src.nlu import parse
from tests.conftest import SM


@pytest.mark.parametrize("punctuation", [".", "?", "!", ",", ""])
def test_sentence_punctuation_after_scene_reference(db, punctuation):
    with get_engine(db).connect() as conn:
        result = parse(f"Switch the goblet to V1 from 3.4{punctuation}", SM, conn)
    assert isinstance(result, ResolvedRequest)
    assert result.scope.id == "S-3-4"


@pytest.mark.parametrize("question", [
    "Are there casting conflicts for Lady Macbeth in 5.1?",
    "Does Ross have overlapping roles in act 2?",
])
def test_performer_phrasings_are_not_general_continuity_checks(db, question):
    with get_engine(db).connect() as conn:
        result = parse(question, SM, conn)
    assert isinstance(result, ResolvedRequest) and result.intent == Intent.CHECK_PERFORMER


def test_long_decimal_sequence_is_not_truncated_to_a_scene(db):
    with get_engine(db).connect() as conn:
        result = parse("Switch the goblet to V1 from 3.4.5", SM, conn)
    assert isinstance(result, Clarification) and "scene" in result.missing_slots
