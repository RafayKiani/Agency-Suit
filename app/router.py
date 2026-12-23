"""Intent-first router: task in, ordered agent team out. No API key needed.

One clear intent is detected before agents are chosen, which prevents
keyword accidents: "Find a person on LinkedIn" is Researcher + QA, never
Content + Editor, while "Write a LinkedIn post" is Content. Deactivated
agents are never assigned. QA Checker always runs last when active.
"""

from __future__ import annotations

import re

from .agents import AGENTS, BY_ID


def _has(low: str, words: tuple[str, ...]) -> bool:
    return any(word in low for word in words)


def flags_of(task: str) -> dict:
    """Classify the task by topic flags."""
    low = " " + task.lower() + " "
    return {
        "low": low,
        "job": _has(
            low,
            (
                " job",
                " jobs",
                "hiring",
                "career",
                "vacancy",
                "apply",
                "application",
                "relocate",
                "relocation",
                "visa",
                "work permit",
                "careers page",
                "portal",
            ),
        ),
        "resume": _has(low, ("resume", " cv", "cover letter")),
        "outreach": _has(
            low,
            (
                "email",
                " dm",
                "message",
                "outreach",
                "recruiter",
                "follow-up",
                "follow up",
                "send",
                "pitch",
                "contact",
                "cold email",
            ),
        ),
        # Spaces around ux/ui so "recruiter"/"building" cannot trigger design.
        "design": _has(
            low,
            (
                "design",
                " ux ",
                " ui ",
                "ui/",
                "/ux",
                "figma",
                "portfolio",
                "case study",
                "audit",
                "redesign",
                "website",
                "landing",
                "theme",
                "brand",
                "logo",
                "accessibility",
            ),
        ),
        "build": _has(
            low,
            (
                "python",
                "code",
                "build",
                " app ",
                " app,",
                "ai product",
                "prototype",
                "automation",
                " bot",
                " api",
                "tool",
                "software",
                "script",
                "bug",
                "debug",
            ),
        ),
        # LinkedIn alone is not content. A LinkedIn post is content;
        # finding a person on LinkedIn is research.
        "content": _has(
            low,
            (
                "linkedin post",
                "write a post",
                "design a post",
                "social post",
                " post ",
                "reel",
                "instagram post",
                "content",
                "caption",
                "hook",
                "newsletter",
                "blog post",
            ),
        ),
        "learn": _has(
            low,
            (
                "learn",
                "concept",
                "explain",
                "understand",
                "course",
                "study",
                "what is",
                "trend",
                "direction",
                "teach",
            ),
        ),
        "research": _has(
            low,
            (
                "find",
                "search",
                "research",
                "about",
                "information",
                "market",
                "company",
                "competitor",
                "profile",
                "who is",
                "investigate",
            ),
        ),
        "meeting": _has(
            low,
            (
                "meeting",
                "transcript",
                "agenda",
                "action items",
                "minutes",
                "call notes",
            ),
        ),
        "client": _has(
            low,
            (
                "client",
                "clinic",
                "sprint",
                "lead",
                "leads",
                "customer",
                "sell",
                "business",
            ),
        ),
        "chief": _has(
            low,
            (
                "today's priorities",
                "priorities for today",
                "priorities",
                "daily",
                "plan my day",
                "pending",
                "this week",
                "status report",
            ),
        ),
        "sales": _has(
            low,
            (
                "proposal",
                "pricing",
                "objection",
                "quote",
                "campaign",
                "launch campaign",
                "deal",
                "package price",
                "offer",
            ),
        ),
        "finance": _has(
            low,
            (
                "budget",
                "invoice",
                "payment",
                "billing",
                "expense",
                "salary negotiation",
                "cost",
            ),
        ),
        "security": _has(
            low,
            (
                "api key",
                ".env",
                "password",
                "leak",
                "privacy",
                "security",
                "secret",
                "consent",
                "credentials",
                "revoke",
                "vulnerability",
            ),
        ),
        "devops": _has(
            low,
            (
                "deploy",
                "github",
                "docker",
                "release",
                "server error",
                "hosting",
                "ci pipeline",
                "rollback",
                "production",
            ),
        ),
        "media": _has(
            low,
            (
                "kids",
                "children",
                "episode",
                "moral story",
                "cartoon",
                "youtube channel",
                "animation",
            ),
        ),
        "data": _has(
            low,
            (
                "data",
                "sheet",
                "metrics",
                "kpi",
                "funnel",
                "analytics",
                "experiment",
                "weekly report",
                "dashboard",
                "conversion",
            ),
        ),
        "prompt": _has(
            low,
            (
                "prompt",
                "eval",
                "optimize",
                "optimise",
                "efficient",
                "token",
                "agent system",
                "system prompt",
            ),
        ),
        "studio": _has(
            low,
            (
                "letterhead",
                "invoice",
                "brand kit",
                "business card",
                "flyer",
                "brochure",
                "client-finder",
                "outreach script",
            ),
        ),
    }


def intent_of(task: str) -> dict:
    """Detect one clear intent before choosing agents."""
    low = " " + task.lower().strip() + " "
    flags = flags_of(task)
    no_profile = any(
        x in low
        for x in (
            "do not use my profile",
            "don't use my profile",
            "without my profile",
            "ignore my profile",
        )
    )
    people_words = any(
        x in low
        for x in (
            "find ",
            "search ",
            "who is",
            "profile",
            "working in",
            "working at",
            "works at",
            "employee",
            "person",
        )
    )
    linkedin_people = (
        "linkedin" in low
        and people_words
        and not any(
            x in low
            for x in (
                "linkedin post",
                "linkedin job",
                "jobs on linkedin",
                "resume",
                "apply",
            )
        )
    )
    named_person_company = (
        people_words
        and any(x in low for x in ("working in", "working at", "works at"))
        and not flags["job"]
    )
    short_name_search = bool(
        re.match(
            r"^\s*(please\s+)?(find|search)\s+(?!about\b)[a-z]+\s+[a-z]+"
            r"\s*[.!?]*\s*$",
            task.lower(),
        )
    )
    if linkedin_people or named_person_company or short_name_search:
        # A name alone is not enough to identify one person safely.
        has_context = any(
            x in low
            for x in (
                " at ",
                " in ",
                " company",
                "recruiter",
                "engineer",
                "designer",
                "manager",
                "doctor",
                "city",
                "linkedin",
            )
        )
        question = (
            ""
            if has_context
            else (
                "Which company, city, or role is this person in? "
                "A name alone can match many people."
            )
        )
        return {
            "intent": "people_search",
            "label": "Find a person",
            "reason": "Exact person or profile search, so only "
            "Researcher + QA Checker. Content, Editor and "
            "your profile stay out of this task.",
            "needs_profile": False,
            "no_profile": True,
            "clarifying_question": question,
        }
    if flags["media"]:
        intent, label = "media", "Video / episode"
    elif flags["security"]:
        intent, label = "security", "Security / privacy"
    elif flags["meeting"]:
        intent, label = "meeting", "Meeting"
    elif flags["job"]:
        intent, label = "job_application", "Job application"
    elif flags["resume"]:
        intent, label = "resume", "Resume / cover letter"
    elif flags["studio"]:
        intent, label = "deliverable", "Deliverable / Studio"
    elif flags["design"] and flags["content"]:
        intent, label = "design_content", "Design + content"
    elif flags["content"]:
        intent, label = "content", "Content"
    elif flags["sales"] or (flags["client"] and flags["finance"]):
        intent, label = "sales", "Sales / proposal"
    elif flags["devops"]:
        intent, label = "devops", "DevOps / release"
    elif flags["data"]:
        intent, label = "data", "Data / analytics"
    elif flags["finance"] and not flags["job"]:
        intent, label = "finance", "Finance / billing"
    elif flags["learn"] or "roadmap" in low:
        intent, label = "learning", "Learning / roadmap"
    elif flags["outreach"]:
        intent, label = "outreach", "Outreach draft"
    elif flags["build"]:
        intent, label = "build_product", "Build a product"
    elif flags["design"]:
        intent, label = "design", "Design"
    elif flags["research"]:
        intent, label = "research", "Research"
    else:
        intent, label = "general", "General task"
    matched_signals = [k for k, v in flags.items() if k != "low" and v]
    confidence = "high" if len(matched_signals) >= 2 else ("medium" if matched_signals else "low")
    return {
        "intent": intent,
        "label": label,
        "reason": f"Intent detected: {label}. Only the agents "
        "needed for this intent were selected.",
        "confidence": confidence,
        "matched_signals": matched_signals,
        "needs_profile": not no_profile,
        "no_profile": no_profile,
        "clarifying_question": "",
    }


def topic_of(task: str) -> str:
    """Extract the core topic so agents speak about the right thing."""
    topic = re.sub(r"^\[[^\]]+\]\s*", "", task.strip())
    topic = re.sub(
        r"^(please\s+)?(find|search|research|tell me|explain|check)\s+"
        r"(about|on|for)?\s*",
        "",
        topic,
        flags=re.IGNORECASE,
    )
    topic = re.sub(r"\s+", " ", topic).strip(" .")
    if len(topic) > 90:
        topic = topic[:90] + "..."
    return topic or task.strip()


def route(
    task: str, limit: int = 5, disabled: list[str] | tuple[str, ...] | None = None
) -> list[dict]:
    """Pick the right active agents, in order. QA Checker runs last."""
    off = {d for d in (disabled or []) if d in BY_ID}
    flags = flags_of(task)
    intent = intent_of(task)["intent"]
    picked: list[str] = []

    def add(agent_id: str) -> None:
        if agent_id not in BY_ID:
            return  # legacy/unknown id from an old install: skip, never crash
        if agent_id not in picked and agent_id not in off and len(picked) < 6:
            picked.append(agent_id)

    # A named agent, e.g. "[Editor] tailor this resume", is always included.
    for agent in AGENTS:
        if f"[{agent['name'].lower()}]" in flags["low"]:
            add(agent["id"])

    if intent == "people_search":
        for agent_id in ("researcher", "qa"):
            add(agent_id)
    elif intent == "design_content":
        for agent_id in ("designer", "editor", "content", "qa"):
            add(agent_id)
    elif intent == "content":
        for agent_id in ("content", "editor", "qa"):
            add(agent_id)
    elif intent == "resume":
        for agent_id in ("analyst", "editor", "qa"):
            add(agent_id)
    elif intent == "learning":
        for agent_id in ("researcher", "analyst", "coach", "qa"):
            add(agent_id)
    elif flags["security"]:
        for agent_id in ("security", "devops", "qa"):
            add(agent_id)
    elif flags["media"]:
        for agent_id in ("media", "editor", "content", "qa"):
            add(agent_id)
    elif flags["studio"]:
        add("designer")
        if flags["sales"] or flags["finance"] or "invoice" in flags["low"] or "proposal" in flags["low"]:
            add("sales")
        if flags["outreach"] or "outreach" in flags["low"]:
            add("outreach")
        add("editor")
        add("content")
        add("qa")
    elif flags["meeting"]:
        for agent_id in ("meeting", "pm", "outreach", "qa"):
            add(agent_id)
    elif flags["sales"] or (flags["client"] and flags["finance"]):
        for agent_id in ("researcher", "sales", "finance", "pm", "qa"):
            add(agent_id)
    elif flags["finance"] and not flags["job"]:
        for agent_id in ("finance", "analyst", "chief", "qa"):
            add(agent_id)
    elif flags["devops"]:
        for agent_id in ("devops", "builder", "security", "qa"):
            add(agent_id)
    elif flags["prompt"]:
        for agent_id in ("prompt", "builder", "data", "qa"):
            add(agent_id)
    elif flags["data"]:
        for agent_id in ("data", "analyst", "chief", "qa"):
            add(agent_id)
    elif flags["chief"]:
        for agent_id in ("chief", "data", "qa"):
            add(agent_id)
    elif flags["job"]:
        add("career")
        add("researcher")
        add("analyst")
        add("editor")
        if flags["outreach"]:
            add("outreach")
        add("qa")
    elif flags["client"] and not flags["build"]:
        for agent_id in ("researcher", "analyst", "outreach", "pm", "qa"):
            add(agent_id)
    elif flags["build"]:
        if flags["research"] or flags["client"]:
            add("researcher")
        add("pm")
        if flags["design"]:
            add("designer")
        add("builder")
        add("qa")
    elif intent == "outreach":
        add("researcher")
        if flags["resume"]:
            add("editor")
        add("outreach")
        add("qa")
    elif flags["design"]:
        add("designer")
        add("editor")
        if flags["content"]:
            add("content")
        add("qa")
    elif flags["research"] or flags["learn"]:
        for agent_id in ("researcher", "analyst", "coach", "qa"):
            add(agent_id)

    # Specialist-first: the 40 agency specialists (proposal writer,
    # WhatsApp support, contract review, ...) join at the front when
    # their specific phrases match, instead of a generic team only.
    _core20 = {
        "researcher", "analyst", "qa", "career", "editor", "outreach",
        "sales", "designer", "pm", "data", "builder", "coach", "devops",
        "prompt", "content", "media", "chief", "finance", "security",
        "meeting",
    }
    _scored = []
    for _agent in AGENTS:
        if _agent["id"] in _core20 or _agent["id"] in off or _agent["id"] in picked:
            continue
        _score = 0
        for _key in _agent.get("keys", []):
            if re.search(r"(?<![a-z0-9])" + re.escape(_key.lower()) + r"(?![a-z0-9])", flags["low"]):
                _score += 3 if " " in _key else 2
        if _score >= 2:
            _scored.append((_score, _agent["id"]))
    for _score, _agent_id in sorted(_scored, reverse=True)[:2]:
        if len(picked) >= limit:
            # make room: drop the last non-QA generic pick
            for _i in range(len(picked) - 1, -1, -1):
                if picked[_i] != "qa":
                    picked.pop(_i)
                    break
        picked.insert(0, _agent_id)

    active = [a for a in AGENTS if a["id"] not in off]
    if len(picked) < 3 and intent != "people_search" and len(active) >= 3:
        scored = []
        for agent in active:
            score = sum(
                2 if len(k) > 4 else 1 for k in agent["keywords"] if k in flags["low"]
            )
            if score:
                scored.append((score, agent["id"]))
        for _score, agent_id in sorted(scored, reverse=True):
            if len(picked) >= 3:
                break
            add(agent_id)
    if len(picked) < 3 and intent != "people_search" and len(active) >= 3:
        for agent_id in ("researcher", "analyst", "qa"):
            add(agent_id)
            if len(picked) >= 3:
                break
    if not picked and active:
        picked.append(active[0]["id"])
    # QA Checker always runs last when active, even on fallback teams.
    if "qa" not in off and "qa" not in picked and intent != "people_search":
        if len(picked) >= limit:
            picked[-1] = "qa"
        else:
            picked.append("qa")

    picked.sort(key=lambda agent_id: 1 if agent_id == "qa" else 0)
    return [BY_ID[i] for i in picked[:limit] if i in BY_ID]
