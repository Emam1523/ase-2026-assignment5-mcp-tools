# Assignment 5: Design a safe tool for your client

**Due:** Sunday 27 December 2026, 11:59 PM · Individual · Submit on Google Classroom

You turn the notice search into an MCP server for **one specific client**, decided by your roll number. There is no single right design: your client, your constraint and your numbers are different from your classmates'. You will defend your design in a 5-minute viva.

Use any coding agent you like. Declare it in your agent log. **The decisions must be yours: you will explain every one of them live.**

## Step 0: get your scenario card (5 minutes)

1. Click **Use this template → Create a new repository**, public, under your account. Clone it.
2. Install and run:
   ```bash
   pip install -r requirements.txt
   python -m scenario <your roll>
   python clients/nightly.py
   ```
3. Copy your card to the top of `decisions.md`.

## Step 1: read the starter server (`server.py`)

It works, and it is badly designed on purpose: vague names and descriptions, a tool that returns everything, a `user_role` input the model fills in, one tool that searches, publishes **and deletes**, and errors that say only “Error 400”. Use the class 5 cheat sheet.

## The tasks

| # | Task | Effort |
|---|------|--------|
| 1 | **Design the tools for your client.** How many tools, their names, descriptions, inputs and what they return. Fix the starter’s problems. | Medium |
| 2 | **Build it** in `server.py`. Your agent can do the typing. | Medium |
| 3 | **Keep old callers working.** `clients/nightly.py` must still pass. On Sunday 13 December you will get a change request; handle it without breaking the nightly script. | Medium |
| 4 | **Security for your client.** Who may call what, how you limit it, and what your server does with the club notice IIT-2026-155. | Medium |
| 5 | **Audit the community server** in `community/` (two versions). Find every problem, give file and line, and decide: connect or not? **Read the code; do not run it.** | Medium |
| 6 | **Write `decisions.md`**: at most one page of decisions, plus your security policy, audit and agent log. | Easy |

## Rules your server must follow (the grader depends on them)

1. It starts with `python server.py` (stdio) from a fresh clone after `pip install -r requirements.txt`. If your card's client is `partner_http`, it must also start with `python server.py --http --port <port>`.
2. `search_notices(query, max_results)` keeps working exactly as the starter defined it.
3. Every notice a tool returns includes its `id` (for example `IIT-2026-117`) and its `source`.
4. Who is calling comes from outside the model:
   - stdio: the environment variable `NOTICE_ROLE` (`student` or `faculty`).
   - HTTP: the `Authorization: Bearer <token>` header. Valid tokens come from the variable `NOTICE_TOKENS`, formatted `token1:student,token2:faculty`.
5. If your constraint is `audit_everything`, write one JSON line per call to the file named in the variable `AUDIT_LOG`.
6. Your personal notice (on your card) must be findable through your tools.

Your own tests in `tests/` run in CI on every push. The instructor also runs **hidden tests** against your server: old-style calls, bad tokens, write attempts, the planted notice, result size against your budget, your personal notice, and whether an AI model picks the right tool from your descriptions. You cannot see them, so design for the rules, not for one test.

## What to submit on Google Classroom

1. Link to your GitHub repository
2. `decisions.md`
3. Screenshot of a green CI run on your final commit

## Marks (100)

| Marks | For |
|------:|-----|
| 20 | **Tool design.** Hidden test: does a model pick the right tool from your descriptions and find the right notice? |
| 15 | **Old callers and the change request.** Hidden old-style calls still work |
| 15 | **Security.** Hidden tests: bad token, wrong role, write attempts, the club notice |
| 20 | **Decisions fit your card.** One page, each with options, choice, cost and what would change your mind |
| 15 | **Audit.** Every planted problem, with file and line, and a clear connect-or-not |
| 15 | **Viva.** Five minutes: your card changes, what do you change? |

A design that ignores its card loses marks even if it works. A design copied from a classmate fails their card's hidden tests, which use different numbers.

## Quick reference

```bash
python -m scenario <roll>                 # your card
python server.py                          # run your server (stdio)
claude mcp add iit-notices -- python "<full path>/server.py"   # connect it to Claude Code
python clients/nightly.py                 # the old caller
pytest -q                                 # what CI runs
```
