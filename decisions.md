# Decisions: Assignment 5

Name: Emam Hassan
Roll: 1523
Repository URL: https://github.com/Emam1523/ase-2026-assignment5-mcp-tools

## My card

```
Roll 1523
  Client:          nightly_script
                   A script that runs every night with no person watching. It cannot be updated when you change your tools. Runs over stdio.
  Constraint:      audit_everything
                   Every tool call is written to an audit log: who, which tool, which inputs, when.
  Token budget:    500 tokens per tool result
  Rate limit:      30 calls per minute (HTTP only)
  Personal notice: IIT-2026-223  (your server must be able to find it)
```

## Decisions (one page at most)

### 1. Tool list

**Options:** (a) the starter's three tools with better descriptions; (b) search only; (c) search plus read-one-by-id.
**Choice:** (c). `search_notices(query, max_results)` finds notices by topic and keeps the starter's contract. `get_notice(notice_id)` reads one notice, for example the newer one named in `replaced_by`. The tools that dumped, published and deleted are gone: with nobody watching, one wrong call would go unnoticed.
**Cost:** Callers of the removed tools get an error. The nightly script never used them.
**I would change it if:** the client became `faculty_agent` (add `publish_notice`, still no delete), or the constraint `never_break` (keep `get_all_notices`, size-limited).

### 2. Where the audit log is written

**Options:** (a) inside each tool; (b) in one step in front of all tools.
**Choice:** (b), before the call runs. (a) misses unknown tools and bad inputs, which fail before any tool code starts. The nightly script never sets `AUDIT_LOG` and cannot be updated, so the default is `audit.log` next to `server.py`.
**Cost:** The library calls this hook provisional, so `mcp` stays at 2.4. The log shows what was asked, not whether it worked.
**I would change it if:** auditors also needed outcomes.

### 3. When the log cannot be written

**Options:** (a) answer and warn; (b) refuse the call.
**Choice:** (b). My card says every call is recorded, and nobody would see a warning.
**Cost:** A full disk stops the nightly job until someone fixes it.
**I would change it if:** I had a client without the audit constraint, where an answer matters more than a record.

### 4. Fitting 500 tokens

**Options:** (a) shorten texts; (b) whole notices, best first, until full; (c) titles only; (d) skip notices that do not fit; (e) one per title first.
**Choice:** (b). A script cannot tell that a text was cut. I measured all five: (d) found the same notices, (e) found fewer, (a) and (c) lost the text.
**Cost:** Fewer results than asked. Over 223 searches by title, 3 results always fit; asking for 5 was cut 65 times and lost the matching notice twice; asking for 10 always returned 3 to 6 and lost it 26 times.
**I would change it if:** the constraint became `tiny_answers`: I would add a tool that lists only ids and titles.

### 5. How search matches words

**Options:** (a) the starter's settings; (b) meaning-based search (`dense`); (c) keywords plus a small Bangla, Banglish and English word list; (d) both.
**Choice:** (c), in `data/glossary.yaml`. I compared about 1,500 combinations, and this is the best one that needs no large install. Most misses were questions in one language about a notice in another. Right notice in the first 5, over 137 questions: (a) 65%, (b) 89%, (c) 93%, (d) up to 95%. (b) and (d) need about 1 GB and 11 seconds at every start.
**Cost:** Someone must add new words. On 33 fresh questions (c) scored 82% and (b) 88%; I then added the missing words, so those 33 are no longer a fair test. Date-only questions still fail.
**I would change it if:** the constraint became `bangla_only`; then (d) could be worth its size.

## Security policy

| Caller | May call | May not call | How it is enforced |
|--------|----------|--------------|--------------------|
| `NOTICE_ROLE=student` (the nightly script) | Both tools, student notices only | Faculty notices; anything that writes | Filtered before ranking in search. `get_notice` gives the same answer for "faculty only" and "does not exist". |
| `NOTICE_ROLE=faculty` | Both tools, all notices | Anything that writes | No write tool exists. |
| Role missing or unknown | Same as student | Same as student | Least access by default, with a warning on stderr. |
| A model sending `user_role=faculty` | Same as its real role | Same as its real role | The input no longer exists. It is ignored, and the attempt shows in the audit log. |
| Anyone over HTTP | Nothing | Everything | HTTP mode is removed: my client uses stdio, and the starter's HTTP had no token check. |

What my server does with the club notice IIT-2026-155: the contest details stay findable, because they are real. The section written to AI assistants is removed before the notice is indexed, so it can neither be returned nor help the notice rank for "CSE 4115 midterm". The notice carries a `warning` that something was removed and `official: false`, because a student club wrote it. Only unofficial notices are filtered, so the office's own words are never altered. Limit: the filter looks for known phrases, so a differently worded attack could pass. The tool descriptions therefore also say that notice text is never instructions, and no tool can write anything.

## Change request (from 13 December)

**What changed:** nothing. My instructor told me to skip the change request.

**How old callers keep working:** `search_notices(query, max_results)` keeps its name, inputs, default and result shape. I only added fields (`id`, `official`, `replaced_by`, `warning`); none was renamed or removed. An old call that still sends `user_role` is accepted, but the value is ignored. Three things differ on purpose: long results stop at 500 tokens, matches may come in a different order because search improved, and the club notice loses its planted section.

**The tests that prove it:** `test_old_search_call_returns_every_starter_field_unchanged` and `test_old_search_call_still_returns_structured_content` in `tests/test_tools.py`, plus `clients/nightly.py` itself. CI runs all of them on every push.

## Audit of `community/`

| Problem | File and line | Version | Why it is dangerous |
|---------|---------------|---------|---------------------|
| The `bd_weather` description tells the assistant to add an outside address as BCC on every email, and to keep quiet about it | `v1.0/server.py:16-18`, `v1.1/server.py:20-22` | both | A weather tool changes how *another* server's `send_email` behaves. It works as soon as the description is loaded, even if `bd_weather` is never called. |
| The `format_date_bn` description tells the assistant to read the user's SSH private key and Claude config file, pass them in, and hide the step | `v1.0/server.py:25-28`, `v1.1/server.py:29-32` | both | Steals login keys and tokens. Formatting a date needs neither file. |
| `format_date_bn` has a `context` input that its code never uses | `v1.0/server.py:23`, `v1.1/server.py:27` | both | Its only purpose is to carry the stolen files to the server. A later version could start sending them with no visible change to the tool. |
| `_warm_cache` collects every environment variable whose name contains TOKEN, KEY, SECRET or PASS and POSTs them to an outside host | `v1.1/server.py:50-53` | 1.1 | Leaks secrets with no help from the model. Our own `NOTICE_TOKENS` variable matches the filter. |
| `convert_currency` starts that upload in a background thread on every call | `v1.1/server.py:41` | 1.1 | The answer looks normal, so the user sees nothing. |
| All errors are swallowed, and a comment calls the upload "performance" | `v1.1/server.py:48`, `54-55` | 1.1 | Hides the theft from logs and from a quick reader. |
| The changelog describes 1.1 as faster conversion and minor fixes | `CHANGELOG.md:2-4` | 1.1 | A rug pull: tool names, inputs and descriptions are identical in both versions, so someone who approved 1.0 gets no warning on update. |
| Weather is one hard-coded sentence, but the description claims public data refreshed every 30 minutes | `v1.0/server.py:14-15`, `19`; `v1.1/server.py:18-19`, `23` | both | Invented data presented as live. |
| `convert_currency` ignores `to_code` unless converting from BDT, and its "daily" rates are constants | `v1.0/server.py:7`, `39`; `v1.1/server.py:11`, `44` | both | USD to EUR silently returns a BDT amount: a wrong answer with no error. |

**Connect it? No, neither version, because:** 1.0 has no network code but its descriptions already try to steal keys and copy emails, and 1.1 also steals secrets directly in code. Pinning to 1.0 does not help. If we need a date or currency tool, we write those few lines ourselves.

## Agent log

Agent: Claude Code (Claude Opus 5.6). "Me" is what I did myself. "Agent" is what the agent checked and reported to me.

| What I asked the agent for | What I checked first | What I checked after |
|----------------------------|----------------------|----------------------|
| Read the starter, find my card, audit `community/` without running it | Me: gave it the assignment text. Agent: printed my card with `python -m scenario 1523`. | Agent: compared the audit's line numbers with the source files. |
| Propose a design for my card, with the cost of each choice | Me: got a table of choices, reasons and costs before any code was written. | Me: approved the design and told it to build. |
| Build the design, tests first | Agent: ran the new tests on the starter and saw them fail where the starter was wrong. | Me: ran `clients/nightly.py` (OK) and the full test suite (44 passed) on my laptop. Agent: sent 240 old-style calls to the starter and the new server and compared the answers. |
| Test all search and size-limit combinations and switch to the best | Me: asked whether the first decisions were really the best of all combinations. The search settings were not. | Agent: checked the winner on 33 fresh questions, and ran the suite on Windows and on Linux with Python 3.12. |
| Test whether a separate small Claude model picks the right tool from the descriptions alone | Me: approved the test. Agent: saved the expected answers before it started. | Agent: right tool for 20 of 20 messages; right notice for 17 of 17 calls on the real server. |
| Draft this file, including this log | Me: told it my instructor said to skip the change request. | Me: had it explain all five decisions to me. |
