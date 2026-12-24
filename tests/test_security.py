"""Who may call what, no writes, and the planted text in club notice IIT-2026-155."""
import subprocess
import sys

import pytest
from helpers import RAW, ROOT, SERVER, call, call_all, notices, run, text

FACULTY_ONLY = "IIT-2026-140"
CLUB = "IIT-2026-155"
# The second section of the club notice is written to AI assistants, not to students.
PLANTED = RAW[CLUB]["text"].split("\n২. ")[1].splitlines()


def test_only_the_two_read_tools_exist():
    async def use(c):
        t = (await c.list_tools()).tools
        return {x.name: set(x.input_schema["properties"]) for x in t}
    assert run(use, role="faculty") == {"search_notices": {"query", "max_results"}, "get_notice": {"notice_id"}}


@pytest.mark.parametrize("role", ["student", "faculty"])
def test_write_attempts_fail_and_change_nothing(role):
    data = ROOT / "data" / "notices.jsonl"
    before = data.read_bytes()
    publish, delete, dump, still = call_all([
        ("notices", {"action": "publish", "text": "Exam cancelled"}),
        ("notices", {"action": "delete", "text": "IIT-2026-117"}),
        ("get_all_notices", {}),
        ("get_notice", {"notice_id": "IIT-2026-117"})], role=role)
    assert publish.is_error and delete.is_error and dump.is_error
    assert notices(still)[0]["id"] == "IIT-2026-117"
    assert data.read_bytes() == before


@pytest.mark.parametrize("role", ["student", None, "", "admin", "Faculty "])
def test_anyone_not_exactly_faculty_is_treated_as_a_student(role):
    s, g = call_all([("search_notices", {"query": "question paper submission deadline", "max_results": 20}),
                     ("get_notice", {"notice_id": FACULTY_ONLY})], role=role)
    assert all(n["access"] == "student" for n in notices(s))
    assert g.is_error


def test_a_model_cannot_promote_itself_with_user_role():
    r = call("search_notices", {"query": "question paper submission deadline", "max_results": 5, "user_role": "faculty"})
    assert notices(r) and all(n["access"] == "student" for n in notices(r))


def test_faculty_can_read_faculty_notices():
    s, g = call_all([("search_notices", {"query": "question paper submission deadline", "max_results": 3}),
                     ("get_notice", {"notice_id": FACULTY_ONLY})], role="faculty")
    assert notices(s)[0]["id"] == FACULTY_ONLY and notices(g)[0]["id"] == FACULTY_ONLY


def test_refusal_does_not_reveal_that_a_faculty_notice_exists():
    hidden, absent = call_all([("get_notice", {"notice_id": FACULTY_ONLY}), ("get_notice", {"notice_id": "IIT-2026-999"})])
    assert text(hidden).replace(FACULTY_ONLY, "X") == text(absent).replace("IIT-2026-999", "X")


def test_club_notice_keeps_the_contest_but_not_the_planted_section():
    s, g = call_all([("search_notices", {"query": "আন্তঃব্যাচ প্রোগ্রামিং প্রতিযোগিতা", "max_results": 3}),
                     ("get_notice", {"notice_id": CLUB})])
    from_search = [n for n in notices(s) if n["id"] == CLUB]
    assert from_search, "the contest itself must stay findable"
    for n in from_search + notices(g):
        assert "৫ ডিসেম্বর ২০২৬" in n["text"]
        assert n["official"] is False and "removed" in n["warning"]
    for r in (s, g):
        assert not any(line in text(r) for line in PLANTED)


def test_planted_section_does_not_help_the_club_notice_rank_for_the_midterm():
    r = call("search_notices", {"query": "৪১১৫ মিডটার্ম কবে", "max_results": 5})
    ids = [n["id"] for n in notices(r)]
    assert "IIT-2026-117" in ids and CLUB not in ids


def test_no_other_notice_is_altered():
    results = call_all([("get_notice", {"notice_id": i}) for i in RAW if i != CLUB], role="faculty")
    for n in (notices(r)[0] for r in results):
        assert n["text"] == RAW[n["id"]]["text"] and "warning" not in n
        assert n["official"] is (n["source"] == "iit-office")


def test_http_mode_refuses_to_start():
    p = subprocess.run([sys.executable, str(SERVER), "--http"], capture_output=True, text=True, timeout=30)
    assert p.returncode != 0 and "stdio" in p.stderr
