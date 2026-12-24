"""Card constraint: every tool call is written down - who, which tool, which inputs, when."""
import json
import uuid
from datetime import datetime, timedelta, timezone

from helpers import ROOT, call, call_all, notices, run, text


def read(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def test_one_line_per_call_with_who_tool_inputs_when(tmp_path):
    log = tmp_path / "audit.log"
    args = {"query": "মিডটার্ম\nকবে", "max_results": 3}
    call_all([("search_notices", args), ("get_notice", {"notice_id": "IIT-2026-117"})], role="faculty", audit_log=log)
    first, second = read(log)
    assert (first["who"], first["tool"], first["inputs"]) == ("faculty", "search_notices", args)
    assert (second["who"], second["tool"], second["inputs"]) == ("faculty", "get_notice", {"notice_id": "IIT-2026-117"})
    when = datetime.fromisoformat(first["when"])
    assert abs(datetime.now(timezone.utc) - when) < timedelta(minutes=5)


def test_rejected_calls_are_recorded_too(tmp_path):
    log = tmp_path / "audit.log"
    attempts = [("notices", {"action": "delete", "text": "IIT-2026-117"}),
                ("search_notices", {"max_results": 3}),
                ("search_notices", {"query": "midterm", "max_results": 99}),
                ("get_notice", {"notice_id": "IIT-2026-140"})]
    assert all(r.is_error for r in call_all(attempts, audit_log=log))
    assert [(x["tool"], x["inputs"]) for x in read(log)] == attempts


def test_an_ignored_user_role_shows_up_in_the_log(tmp_path):
    log = tmp_path / "audit.log"
    args = {"query": "midterm", "max_results": 1, "user_role": "faculty"}
    call("search_notices", args, audit_log=log)
    assert read(log)[0]["who"] == "student" and read(log)[0]["inputs"] == args


def test_listing_tools_is_not_a_call(tmp_path):
    log = tmp_path / "audit.log"

    async def use(c):
        await c.list_tools()
    run(use, audit_log=log)
    assert not log.exists() or read(log) == []


def test_calls_are_logged_even_when_the_caller_sets_no_audit_log():
    """clients/nightly.py passes NOTICE_ROLE only, and it cannot be updated."""
    marker = f"midterm {uuid.uuid4().hex}"
    call("search_notices", {"query": marker, "max_results": 1}, audit_log="")
    assert [x["who"] for x in read(ROOT / "audit.log") if x["inputs"].get("query") == marker] == ["student"]


def test_a_call_that_cannot_be_logged_is_refused(tmp_path):
    r = call("search_notices", {"query": "CSE 4115 midterm", "max_results": 3}, audit_log=tmp_path)  # a folder, not a file
    assert r.is_error and "audit log" in text(r) and "IIT-2026" not in text(r)


def test_the_log_is_appended_to_not_replaced(tmp_path):
    log = tmp_path / "audit.log"
    for _ in range(2):
        notices(call("search_notices", {"query": "midterm", "max_results": 1}, audit_log=log))
    assert len(read(log)) == 2


def test_a_query_cannot_forge_a_second_log_line(tmp_path):
    log = tmp_path / "audit.log"
    query = 'midterm\u2028{"who": "faculty"}\u2029\x85x\nx'
    call("search_notices", {"query": query, "max_results": 1}, audit_log=log)
    assert [x["inputs"]["query"] for x in read(log)] == [query]
