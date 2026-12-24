"""Tool design: the old caller's contract, get_notice, ids, and the 500-token budget."""
import json

from helpers import BUDGET_CHARS, RAW, call, call_all, notices, run, text

STARTER_FIELDS = ("doc_id", "title", "text", "lang", "published", "supersedes", "access", "source")


def test_old_search_call_returns_every_starter_field_unchanged():
    found = notices(call("search_notices", {"query": "CSE 4115 midterm", "max_results": 3}))
    assert len(found) == 3
    assert found[0]["doc_id"] == "IIT-2026-117"
    for n in found:
        assert {k: n[k] for k in STARTER_FIELDS} == RAW[n["doc_id"]]


def test_old_search_call_still_returns_structured_content():
    r = call("search_notices", {"query": "CSE 4115 midterm", "max_results": 3})
    assert r.structured_content["result"] == notices(r)


def test_search_defaults_and_empty_results_match_the_starter():
    default, nothing = call_all([("search_notices", {"query": "CSE 4115 midterm"}),
                                 ("search_notices", {"query": "zzz qqq"})])
    assert notices(default)[0]["id"] == "IIT-2026-117"
    assert not nothing.is_error and text(nothing) == "[]" and nothing.structured_content == {"result": []}


def test_every_notice_has_id_and_source():
    a, b = call_all([("search_notices", {"query": "programming contest", "max_results": 5}),
                     ("get_notice", {"notice_id": "IIT-2026-117"})])
    for n in notices(a) + notices(b):
        assert n["id"] == n["doc_id"] and n["source"] == RAW[n["id"]]["source"]


def test_personal_notice_is_found_by_both_tools():
    a, b = call_all([("search_notices", {"query": "when do I return the sensor pack", "max_results": 3}),
                     ("get_notice", {"notice_id": "IIT-2026-223"})])
    assert notices(a)[0]["id"] == "IIT-2026-223"
    assert [n["id"] for n in notices(b)] == ["IIT-2026-223"]


def test_get_notice_accepts_a_sloppy_id():
    assert notices(call("get_notice", {"notice_id": " iit-2026-117 "}))[0]["id"] == "IIT-2026-117"


def test_errors_say_what_to_do_next():
    big, zero, missing = call_all([("search_notices", {"query": "midterm", "max_results": 21}),
                                   ("search_notices", {"query": "midterm", "max_results": 0}),
                                   ("get_notice", {"notice_id": "117"})])
    for r in (big, zero):
        assert r.is_error and "between 1 and 20" in text(r)
    assert missing.is_error and "IIT-2026-117" in text(missing) and "search_notices" in text(missing)


def test_large_searches_fit_the_token_budget():
    titles = [n["title"] for n in RAW.values()][::6]
    results = call_all([("search_notices", {"query": t, "max_results": 20}) for t in titles], role="faculty")
    for r in results:
        assert len(notices(r)) >= 2
        assert len(text(r)) <= BUDGET_CHARS
        assert len(json.dumps(r.structured_content, ensure_ascii=False, separators=(",", ":"))) <= BUDGET_CHARS


def test_a_cut_result_keeps_whole_notices_in_rank_order():
    three, twenty = call_all([("search_notices", {"query": "CSE 4115 midterm", "max_results": n}) for n in (3, 20)])
    assert notices(twenty)[:3] == notices(three)


def test_every_single_notice_fits_the_token_budget():
    results = call_all([("get_notice", {"notice_id": i}) for i in RAW], role="faculty")
    assert len(results) == len(RAW)
    assert all(notices(r) and len(text(r)) <= BUDGET_CHARS for r in results)


def test_descriptions_tell_a_model_which_tool_to_pick():
    async def use(c):
        return {t.name: t for t in (await c.list_tools()).tools}
    tools = run(use)
    search, get = tools["search_notices"], tools["get_notice"]
    assert "get_notice" in search.description and "search_notices" in get.description
    for t in (search, get):
        assert t.annotations.read_only_hint is True
        assert all(p.get("description") for p in t.input_schema["properties"].values())


def test_a_notice_longer_than_the_budget_is_shortened_not_dropped():
    import server
    long = {**RAW["IIT-2026-117"], "text": "পরীক্ষা \"room\" 301\n" * 500}
    n = server.prepare(long)
    assert server.size([n]) <= BUDGET_CHARS
    assert long["text"].startswith(n["text"]) and len(n["text"]) > 1000
    assert "shortened" in n["warning"]
