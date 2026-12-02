"""Optional, provider-independent language-model layer for the report narrative.

Off by default. When enabled it may only *summarise statements that already exist* in the report:

* the prompt contains the deterministic statements with account ids replaced by aliases and transaction ids replaced by evidence ids;
  raw transactions, profile fields and analyst notes are never sent;
* the reply must cite evidence ids in square brackets, may only use numbers that appear in the input, and may not claim wrongdoing is proven;
* anything that fails validation is discarded and the deterministic template narrative is used instead.

Providers implement `LLMProvider`. `OpenAICompatibleProvider` talks to any chat-completions style HTTP endpoint using only the
standard library. It is tested here against a local stub server, not against a live service. Sending data to an external provider is the
operator's decision; see docs/reports.md.
"""
from __future__ import annotations

import json
import logging
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Protocol

logger = logging.getLogger(__name__)

EV_REF = re.compile(r"\[(EV-[A-Za-z0-9_\-:.]+)\]")
NUMBER = re.compile(r"\d[\d,]*\.?\d*")
FORBIDDEN = re.compile(
    r"\b(proven|proves|proof of|guilty|convicted|is a money launderer|confirmed (money )?laundering|definitely|certainly (a )?(mule|criminal)|"
    r"should be (blocked|frozen)|freeze (the )?(account|funds)|block (the )?account)\b", re.I)

SYSTEM_PROMPT = (
    "You summarise findings for a financial-crime analyst. Use ONLY the numbered statements provided. Do not add facts, numbers, accounts or "
    "transactions. Every sentence must end with the evidence ids it relies on in square brackets, for example [EV-RULE-FAN_IN]. Separate what the data shows "
    "from interpretation, say that human review is required, and never state or imply that wrongdoing is proven or recommend blocking accounts or freezing funds."
)


class LLMProvider(Protocol):
    name: str

    def complete(self, system: str, prompt: str) -> str: ...


class LLMError(RuntimeError):
    pass


@dataclass
class OpenAICompatibleProvider:
    base_url: str
    model: str
    api_key: str = ""
    timeout: float = 30.0
    name: str = "openai-compatible"

    def complete(self, system: str, prompt: str) -> str:
        body = json.dumps({"model": self.model, "temperature": 0, "messages": [
            {"role": "system", "content": system}, {"role": "user", "content": prompt}]}).encode()
        req = urllib.request.Request(self.base_url.rstrip("/") + "/chat/completions", data=body, method="POST",
                                     headers={"Content-Type": "application/json", **({"Authorization": f"Bearer {self.api_key}"} if self.api_key else {})})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:  # noqa: S310 - URL is operator configuration
                data = json.loads(resp.read())
            return str(data["choices"][0]["message"]["content"])
        except (urllib.error.URLError, TimeoutError, KeyError, IndexError, ValueError) as exc:
            raise LLMError(f"Language model request failed: {type(exc).__name__}") from exc


def provider_from_env() -> LLMProvider | None:
    """A provider when MULE_LLM_ENABLED is true and endpoint settings are present; otherwise None (the default)."""
    if os.getenv("MULE_LLM_ENABLED", "false").strip().lower() not in {"1", "true", "yes"}:
        return None
    base, model = os.getenv("MULE_LLM_BASE_URL", ""), os.getenv("MULE_LLM_MODEL", "")
    if not base or not model:
        logger.warning("MULE_LLM_ENABLED is set but MULE_LLM_BASE_URL or MULE_LLM_MODEL is missing; language model stays off.")
        return None
    return OpenAICompatibleProvider(base, model, os.getenv("MULE_LLM_API_KEY", ""))


def redact(text: str, aliases: dict[str, str]) -> str:
    for real in sorted(aliases, key=len, reverse=True):
        text = text.replace(real, aliases[real])
    return text


def build_prompt(statements: list[dict[str, Any]], evidence: list[dict[str, Any]]) -> tuple[str, dict[str, str]]:
    """Prompt text and the alias map. Account and transaction ids never leave this process."""
    aliases: dict[str, str] = {}
    for e in evidence:
        for key in ("source_account_id", "destination_account_id", "account_id", "source", "target"):
            val = e["data"].get(key)
            if isinstance(val, str) and val not in aliases:
                aliases[val] = f"ACCOUNT_{len(aliases) + 1}"
        for acct in e["data"].get("related_accounts", []) or []:
            aliases.setdefault(acct, f"ACCOUNT_{len(aliases) + 1}")
        for tid in e["transaction_ids"]:
            aliases.setdefault(tid, f"TX_{len(aliases) + 1}")
    lines = [f"{i}. {redact(s['text'], aliases)} (evidence: {', '.join(s['evidence_ids'])})" for i, s in enumerate(statements, 1) if s["evidence_ids"]]
    return "Statements:\n" + "\n".join(lines) + "\n\nWrite a short summary (at most 5 sentences).", aliases


def validate_output(text: str, allowed_ids: set[str], source_text: str) -> tuple[list[dict[str, Any]] | None, str]:
    """Statements parsed from the model reply, or (None, reason) if the reply breaks any rule."""
    text = text.strip()
    if not text:
        return None, "empty reply"
    if FORBIDDEN.search(text):
        return None, "reply claims or implies proof of wrongdoing or recommends action against an account"
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+(?=[A-Z])|\n+", text) if s.strip()]
    allowed_numbers = {n.rstrip(".,") for n in NUMBER.findall(source_text)}
    statements = []
    for s in sentences:
        refs = EV_REF.findall(s)
        bare = EV_REF.sub("", s)
        if not refs and "human review" in bare.lower():
            statements.append({"text": bare.strip(), "kind": "limitation", "evidence_ids": []})
            continue
        if not refs:
            return None, f"sentence without evidence reference: {s[:50]}"
        unknown = [r for r in refs if r not in allowed_ids]
        if unknown:
            return None, f"unknown evidence id {unknown[0]}"
        extra = {n.rstrip(".,") for n in NUMBER.findall(bare)} - allowed_numbers
        if extra:
            return None, f"number not present in the evidence: {sorted(extra)[0]}"
        statements.append({"text": bare.strip(), "kind": "interpretation" if re.search(r"\b(consistent|suggest|may|might|could|indicat)", bare, re.I) else "fact",
                           "evidence_ids": sorted(set(refs))})
    if not any(s["evidence_ids"] for s in statements):
        return None, "no evidence-backed sentence"
    return statements, ""


def llm_narrative(provider: LLMProvider, statements: list[dict[str, Any]], evidence: list[dict[str, Any]]) -> tuple[list[dict[str, Any]] | None, dict[str, Any]]:
    """Ask the provider for a summary and validate it. Returns (statements or None, info for the report)."""
    prompt, aliases = build_prompt(statements, evidence)
    info = {"used": False, "provider": provider.name, "sent_account_ids": False}
    try:
        reply = provider.complete(SYSTEM_PROMPT, prompt)
    except LLMError as exc:
        return None, {**info, "reason": str(exc)}
    reverse = {v: k for k, v in aliases.items()}
    for alias in sorted(reverse, key=len, reverse=True):
        reply = reply.replace(alias, reverse[alias])
    allowed = {e["evidence_id"] for e in evidence}
    # Numbers are checked against the unredacted statement text plus alias numerals (ACCOUNT_1 is not a fact).
    source = " ".join(s["text"] for s in statements)
    parsed, reason = validate_output(reply, allowed, source)
    if parsed is None:
        logger.warning("Rejected language-model narrative: %s", reason)
        return None, {**info, "reason": f"Rejected: {reason}"}
    return parsed, {**info, "used": True, "reason": None}
