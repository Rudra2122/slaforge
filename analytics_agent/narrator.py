"""Optional LLM narration of an investigation, with an evidence validator.

The LLM receives ONLY the structured findings + evidence values produced by deterministic
tools (never raw logs). Its output is rejected if it:
  * contains a number that does not appear in the findings/evidence (unsupported number), or
  * upgrades a POSSIBLE_CAUSE to a confirmed/definite root cause.
On rejection, the deterministic findings are returned as the narrative instead.
`complete` is injectable so the validator is testable without an API key.
"""
from __future__ import annotations

import json
import os
import re

import httpx

SYSTEM = ("You summarise a performance investigation for an engineer. Use ONLY numbers present in the "
          "JSON you are given. Keep the evidence classes exactly: OBSERVED, POSSIBLE_CAUSE, "
          "CONFIRMED_CAUSE, INSUFFICIENT_EVIDENCE. Never call a POSSIBLE_CAUSE confirmed. 5 sentences max.")
NUM = re.compile(r"-?\d+(?:\.\d+)?")


def _numbers(obj) -> set[str]:
    found = set()

    def walk(o):
        if isinstance(o, dict):
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
        elif isinstance(o, (int, float)) and not isinstance(o, bool):
            for nd in (0, 1, 2, 3):
                found.add(f"{round(float(o), nd):.{nd}f}")
            if isinstance(o, float) and abs(o) <= 10:
                for nd in (0, 1):
                    found.add(f"{round(o * 100, nd):.{nd}f}")  # percentages of ratios
        elif isinstance(o, str):
            found.update(NUM.findall(o))
    walk(obj)
    return found


def validate(text: str, report: dict) -> list[str]:
    allowed = _numbers(report)
    problems = []
    for n in NUM.findall(text):
        if n not in allowed and n.lstrip("-") not in allowed and n not in {"0", "1", "2", "3", "4", "5"}:
            problems.append(f"unsupported number {n}")
    kinds = {f["kind"] for f in report.get("findings", [])}
    if "CONFIRMED_CAUSE" not in kinds and re.search(r"\b(confirmed|definitely|proven|the root cause is)\b", text, re.I):
        problems.append("claims a confirmed cause that the evidence does not confirm")
    return problems


def _anthropic(prompt: str) -> str:
    key = os.environ["ANTHROPIC_API_KEY"]
    r = httpx.post("https://api.anthropic.com/v1/messages", timeout=60, headers={
        "x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
        json={"model": os.environ.get("INVESTIGATOR_MODEL", "claude-haiku-5-5"), "max_tokens": 400,
              "system": SYSTEM, "messages": [{"role": "user", "content": prompt}]})
    r.raise_for_status()
    return "".join(b.get("text", "") for b in r.json()["content"])


def deterministic_text(report: dict) -> str:
    return " ".join(f"[{f['kind']}] {f['statement']}" for f in report["findings"])


def narrate(report: dict, complete=None) -> dict:
    complete = complete or (_anthropic if os.environ.get("ANTHROPIC_API_KEY") else None)
    if complete is None:
        return {"source": "deterministic", "text": deterministic_text(report)}
    payload = {k: report[k] for k in ("question", "findings", "evidence", "top_cause", "status")}
    text = complete(json.dumps(payload, default=str))
    problems = validate(text, payload)
    if problems:
        return {"source": "deterministic", "text": deterministic_text(report), "llm_rejected": problems}
    return {"source": "llm", "text": text}
