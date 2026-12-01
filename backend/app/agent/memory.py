"""Auto-learned memory: durable facts about the user, extracted after each task.

Only text the *user* wrote is considered (the task prompt, steering instructions and follow-ups) — never
tool output or web content, so a malicious page cannot plant "memories". With a model connected, the model
extracts facts; offline, a conservative pattern matcher catches explicit statements ("I prefer…",
"always…", "my name is…"). Facts are de-duplicated against existing memory and can be reviewed, edited or
switched off in Memory → Facts; auto-learning itself can be disabled in Settings.
"""

from __future__ import annotations

import json
import re
from datetime import datetime
from typing import Any

from ..schemas import MemoryFact, Task
from ..store import store

CATEGORIES = ("Preference", "Profile", "Project", "Contact", "Workflow")
EXTRACT_SYSTEM = (
    "You maintain the long-term memory of an AI assistant. From the USER MESSAGES below, extract at most 3 "
    "durable facts worth remembering for future tasks: stable preferences (format, tone, tools, language), "
    "profile facts (name, role, company, location), ongoing projects, contacts, or recurring workflows. "
    "Ignore one-off task details. Do not invent anything. Reply with JSON only: "
    '{"facts": [{"text": "third-person sentence, e.g. Prefers reports as PDF.", "category": one of '
    f'{list(CATEGORIES)}, "confidence": 0..1}}]}}. Return {{"facts": []}} if nothing qualifies.'
)

PATTERNS: list[tuple[str, str, str]] = [
    (r"\b[Mm]y name is ([A-Z][\w'-]+(?: [A-Z][\w'-]+)?)", "Profile", "The user's name is {0}."),
    (r"\b[Ii](?:'m| am) (?:a|an|the) ([a-z][\w -]{2,40}?)(?: at ([A-Z][\w&.-]+(?: [A-Z][\w&.-]+)*))?(?:[.,;!]|$)", "Profile", "The user is a {0}{1}."),
    (r"\b[Ii] (?:work|am working) (?:at|for) ([A-Z][\w&.-]+(?: [A-Z][\w&.-]+)*)", "Profile", "Works at {0}."),
    (r"\b[Ii](?:'m| am) based in ([A-Z][\w-]+(?:,? [A-Z][\w-]+)*)", "Profile", "Based in {0}."),
    (
        r"\bi (?:prefer|like|want) ((?:reports?|answers?|summaries|results?|outputs?|documents?|emails?|slides?|decks?|code|charts?)\b[^.!?\n]{3,80})",
        "Preference",
        "Prefers {0}.",
    ),
    (r"\b(?:please )?always ([a-z][^.!?\n]{5,90})", "Workflow", "Always {0}."),
    (r"\bnever ([a-z][^.!?\n]{5,90})", "Preference", "Never {0}."),
    (r"\b(?:use|write in|answer in|reply in) (British|American|US|UK) (?:English|spelling)", "Preference", "Uses {0} English."),
    (r"\b[Mm]y (?:company|startup|business) (?:is|is called) ([A-Z][\w&.-]+(?: [A-Z][\w&.-]+)*)", "Profile", "The user's company is {0}."),
]


def auto_learn_enabled() -> bool:
    return (store.preferences.get("memorySettings") or {}).get("autoLearn", True) is not False


def user_texts(t: Task) -> list[str]:
    if t.kind == "subagent":
        return []  # written by the lead agent, not the user
    texts = [t.prompt.split("\n\nAttached files", 1)[0]] if t.kind != "automation" else []
    texts += [m.content for m in t.thread if m.role == "user"]
    return [x for x in texts if x and x.strip()]


def heuristic_facts(texts: list[str]) -> list[dict[str, Any]]:
    out = []
    for text in texts:
        for pat, cat, tpl in PATTERNS:
            for m in re.finditer(pat, text, flags=re.I if cat != "Profile" else 0):
                groups = [g.strip().rstrip(".,;") if g else "" for g in m.groups()]
                if len(groups) > 1 and tpl.count("{1}"):
                    groups[1] = f" at {groups[1]}" if groups[1] else ""
                fact = tpl.format(*groups)
                fact = fact[0].upper() + fact[1:]
                out.append({"text": fact, "category": cat, "confidence": 0.75})
    return out


def _norm(s: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", s.lower()) if len(w) > 2 and w not in {"the", "user", "and", "prefers", "with"}}


def is_duplicate(text: str, existing: list[str]) -> bool:
    a = _norm(text)
    if not a:
        return True
    for e in existing:
        b = _norm(e)
        if b and len(a & b) / len(a | b) >= 0.6:
            return True
    return False


# Never store credentials, even if the model proposes them.
SENSITIVE = re.compile(
    r"(password|passcode|passwd|api[ _-]?key|secret|token|private key|ssn|social security|credit card|card number|cvv|iban|pin code"
    r"|\b(sk|pk|rk)-[A-Za-z0-9]{8,}|ghp_[A-Za-z0-9]{10,}|xox[abp]-|AKIA[0-9A-Z]{12,}|ABSK[A-Za-z0-9+/=]{8,}|\b(?:\d[ -]?){12,18}\d\b)",
    re.I,
)


def is_sensitive(text: str) -> bool:
    return bool(SENSITIVE.search(text))


async def model_facts(provider: Any, texts: list[str]) -> list[dict[str, Any]]:
    if not hasattr(provider, "complete") or getattr(provider, "name", "") == "demo":
        return []
    joined = "\n\n".join(f"- {x[:2000]}" for x in texts)[:6000]
    turn = await provider.complete([{"role": "system", "content": EXTRACT_SYSTEM}, {"role": "user", "content": f"USER MESSAGES:\n{joined}"}], max_tokens=500)
    m = re.search(r"\{.*\}", turn.content or "", re.S)
    if not m:
        return []
    try:
        facts = json.loads(m.group(0)).get("facts") or []
    except json.JSONDecodeError:
        return []
    return [f for f in facts if isinstance(f, dict) and str(f.get("text", "")).strip()]


async def learn(t: Task, provider: Any) -> list[MemoryFact]:
    """Extract and store new facts from a finished task. Never raises."""
    if not auto_learn_enabled():
        return []
    texts = user_texts(t)
    if not texts:
        return []
    try:
        found = await model_facts(provider, texts)
    except Exception:  # noqa: BLE001 — learning is best effort
        found = []
    found = found or heuristic_facts(texts)
    existing = [m.text for m in store.memory if store.owned(m, t.owner)]
    added: list[MemoryFact] = []
    for f in found[:3]:
        text = str(f["text"]).strip()[:300]
        if is_sensitive(text) or is_duplicate(text, existing):
            continue
        cat = f.get("category") if f.get("category") in CATEGORIES else "Preference"
        try:
            conf = max(0.3, min(1.0, float(f.get("confidence", 0.8))))
        except (TypeError, ValueError):
            conf = 0.8
        fact = MemoryFact(
            id=store.next_id("mf"),
            text=text,
            category=cat,  # type: ignore[arg-type]
            source=f"Learned from {t.id} · {datetime.now().strftime('%b %d')}",
            confidence=round(conf, 2),
            updated="just now",
            owner=t.owner,
        )
        store.memory.insert(0, fact)
        existing.append(text)
        added.append(fact)
    return added
