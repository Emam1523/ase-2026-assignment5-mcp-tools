"""Does search find the right notice? questions.jsonl: 83 questions, each with every notice that answers it."""
import json
from unittest.mock import patch

import pytest
from helpers import RAW, ROOT

import server
from retrieval.text import TOKENIZERS

QUESTIONS = [q for q in map(json.loads, (ROOT / "tests" / "questions.jsonl").read_text(encoding="utf-8").splitlines()) if q["relevant"]]


def delivered(q):
    """Ids the client really gets for 5 results, after the size limit."""
    with patch.object(server, "ROLE", q["user_role"]):
        return [n["id"] for n in server.search_notices(q["query"], 5)]


def share_found(questions):
    return sum(bool(set(delivered(q)) & set(q["relevant"])) for q in questions) / len(questions)


def test_right_notice_is_found_for_nine_in_ten_questions():
    assert share_found(QUESTIONS) >= 0.90


@pytest.mark.parametrize("kind", ["bangla-english", "english-bangla", "banglish"])
def test_questions_in_another_language_than_the_notice_are_found(kind):
    assert share_found([q for q in QUESTIONS if q["slice"] == kind]) >= 0.75


def test_same_word_in_three_spellings_becomes_one():
    tok = TOKENIZERS["bilingual"]
    assert tok("সেমিস্টার ফির তারিখ") == tok("semester fees tarikh") == ["semester", "fee", "date"]
    assert tok("ল্যাবে") == tok("Labs") == ["lab"]


def test_course_code_matches_with_or_without_a_space():
    tok = TOKENIZERS["bilingual"]
    assert tok("CSE4115") == tok("cse-4115") == tok("CSE ৪১১৫") == ["cse", "4115"]


def test_a_replaced_notice_names_its_replacement():
    replaced = {n["id"]: n["replaced_by"] for n in server.NOTICES if "replaced_by" in n}
    assert replaced == {n["supersedes"]: i for i, n in RAW.items() if n["supersedes"]}
