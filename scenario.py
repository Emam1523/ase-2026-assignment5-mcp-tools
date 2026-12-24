"""Print your scenario card:  python -m scenario 1519"""
import sys
from pathlib import Path

import yaml

CLIENTS = {
    "whatsapp_bot": "A WhatsApp bot that answers students. Short messages, students only, runs your server over stdio.",
    "faculty_agent": "An agent used by teachers. It may publish a new notice. It must never delete one. Runs over stdio.",
    "nightly_script": "A script that runs every night with no person watching. It cannot be updated when you change your tools. Runs over stdio.",
    "partner_http": "Another university's agent, over HTTP. Needs a bearer token, read-only, rate-limited.",
    "bangla_voice": "A voice assistant. Questions arrive as spoken Bangla or Banglish turned into text. Runs over stdio.",
    "exam_office": "The exam office's agent. Faculty-only notices included, and every call must be recorded. Runs over stdio.",
}
CONSTRAINTS = {
    "tiny_answers": "Every tool result must fit in your token budget (count 4 characters as 1 token).",
    "never_break": "A caller written for the starter server must keep working after every change you make.",
    "read_only": "No tool may change any data. Not even for faculty.",
    "bangla_only": "Your tools must work when the question is in Bangla or Banglish.",
    "audit_everything": "Every tool call is written to an audit log: who, which tool, which inputs, when.",
}


def main():
    if len(sys.argv) != 2 or not sys.argv[1].isdigit():
        raise SystemExit("usage: python -m scenario <your roll, e.g. 1519>")
    cards = yaml.safe_load((Path(__file__).parent / "scenarios.yaml").read_text(encoding="utf-8"))
    card = cards.get(int(sys.argv[1]))
    if not card:
        raise SystemExit(f"No card for roll {sys.argv[1]}. Ask the instructor.")
    print(f"""
Roll {sys.argv[1]}
  Client:          {card['client']}
                   {CLIENTS[card['client']]}
  Constraint:      {card['constraint']}
                   {CONSTRAINTS[card['constraint']]}
  Token budget:    {card['token_budget']} tokens per tool result
  Rate limit:      {card['rate_limit_per_min']} calls per minute (HTTP only)
  Personal notice: {card['personal_notice']}  (your server must be able to find it)

Copy these lines to the top of decisions.md.
""")


if __name__ == "__main__":
    main()
