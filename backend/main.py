from __future__ import annotations

import json
import re
import sqlite3
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from .catalog import open_catalog

INDIA = timezone(timedelta(hours=5, minutes=30))
ANSWER_POLICY = [
    "Use only cited sample rules and the claim details the user has confirmed.",
    "Distinguish required and suggested documents, and say when a rule does not apply or needs more details.",
    "Do not invent policy terms, guarantee coverage or approval, or provide medical advice.",
    "Do not request personal identifiers, account numbers or medical files. Do not mark documents from chat text.",
    "If the sample does not answer the question, say so and direct the user to their insurer.",
]
NOTE = "Sample rules only. Confirm requirements and deadlines with your insurer."
RuleId = Annotated[str, StringConstraints(pattern=r"^R[0-9]{2}$")]


class Claim(BaseModel):
    model_config = ConfigDict(extra="forbid")

    policy: Literal["individual", "floater", "group", "senior"] | None = None
    patient: Literal["self", "spouse", "child", "parent"] | None = None
    route: Literal["cashless", "reimb"] | None = None
    admission: Literal["planned", "emergency", "daycare"] | None = None
    flags: set[Literal["surg", "acc", "mat", "pre", "multi"]] | None = Field(default=None, max_length=5)
    amount: Annotated[int, Field(strict=True, gt=0, le=1_000_000_000)] | None = None
    discharge_date: date | None = None


class Evaluation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    claim: Claim
    received: set[RuleId] = Field(default_factory=set, max_length=40)


class Question(Evaluation):
    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=600)]


class Citation(BaseModel):
    id: str
    title: str
    source: str


class Item(Citation):
    category: str
    applies_when: str
    level: Literal["required", "suggested", "route_dependent"]
    explanation: str
    aliases: list[str]
    applies: bool
    received: bool


class Warning(Citation):
    explanation: str
    urgent: bool = False


class Checklist(BaseModel):
    items: list[Item]
    warnings: list[Warning]
    required: int
    missing: int
    readiness: int
    complete: bool


class Answer(BaseModel):
    answer: str
    citations: list[Citation]


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.catalog = open_catalog()
    try:
        yield
    finally:
        app.state.catalog.close()


app = FastAPI(title="Loan Repayment Calculator", lifespan=lifespan)


@app.exception_handler(RequestValidationError)
async def invalid_request(_request: Request, _exc: RequestValidationError) -> JSONResponse:
    return JSONResponse(status_code=422, content={"detail": "Invalid claim details or question. Check your entries."})


def compare(actual: object, op: str, expected: object) -> bool:
    if actual is None:
        return False
    match op:
        case "known":
            return True
        case "eq":
            return actual == expected
        case "ne":
            return actual != expected
        case "contains":
            return isinstance(actual, set) and expected in actual
        case "gte":
            return isinstance(actual, int) and isinstance(expected, int) and actual >= expected
    raise ValueError(f"Unknown condition operator: {op}")


def applies(condition: str, claim: Claim) -> bool:
    values = claim.model_dump()
    return any(all(compare(values[field], op, expected) for field, op, expected in group) for group in json.loads(condition))


def guidance(db: sqlite3.Connection) -> list[sqlite3.Row]:
    return db.execute("""
        SELECT g.*, s.title AS source FROM guidance g JOIN sources s ON s.id = g.source_id ORDER BY g.id
    """).fetchall()


def evaluate(db: sqlite3.Connection, payload: Evaluation, today: date) -> Checklist:
    claim = payload.claim
    items = []
    for row in db.execute("""
        SELECT r.*, d.title, d.category, d.aliases, s.title AS source FROM rules r
        JOIN documents d ON d.id = r.document_id JOIN sources s ON s.id = r.source_id ORDER BY r.id
    """):
        active = applies(row["condition"], claim)
        level = row["level"]
        if level == "route_dependent" and claim.route:
            level = "required" if claim.route == "reimb" else "suggested"
        items.append(Item(
            id=row["id"], title=row["title"], source=row["source"], category=row["category"],
            applies_when=row["condition_label"], level=level, explanation=row["explanation"],
            aliases=row["aliases"].split("|"), applies=active, received=active and row["id"] in payload.received,
        ))
    warnings = []
    for row in guidance(db):
        if row["condition"] is None or not applies(row["condition"], claim):
            continue
        title, why, urgent = row["title"], row["explanation"], False
        if row["id"] == "W01" and claim.discharge_date is not None:
            settings = json.loads(row["settings"])
            elapsed = (today - claim.discharge_date).days
            left = settings["days"] - elapsed
            if elapsed < 0:
                title, why = "Discharge date is in the future", "Check the date. Bills can only be submitted after discharge."
            elif left < 0:
                title, urgent = "Submission window may have passed", True
            else:
                title = f"{left} {'day' if left == 1 else 'days'} left to submit under the sample rule"
                urgent = left <= settings["urgent_days"]
        warnings.append(Warning(id=row["id"], title=title, source=row["source"], explanation=why, urgent=urgent))
    required = [item for item in items if item.applies and item.level == "required"]
    received = sum(item.received for item in required)
    complete = all(value is not None for key, value in claim.model_dump().items() if key != "discharge_date")
    if claim.route == "reimb":
        complete = complete and claim.discharge_date is not None and claim.discharge_date <= today
    return Checklist(
        items=items, warnings=warnings, required=len(required), missing=len(required) - received,
        readiness=round(100 * received / len(required)) if required else 0, complete=complete,
    )


STOP = set("""
    a an the my your i is are be have has do does did how when what which who where why can could will would am
    should about for with in on at as or and it this that me to of from if any all much many sample claim please
    tell explain show need require required document documents rule rules does mandatory
""".split())


def retrieve(db: sqlite3.Connection, message: str) -> list[str]:
    ids = list(dict.fromkeys(re.findall(r"\b[RGW]\d{2}\b", message.upper())))
    if ids:
        return ids[:3]
    tokens = list(dict.fromkeys(token for token in re.findall(r"[a-z0-9]+", message.lower()) if token not in STOP))[:16]
    if not tokens:
        return []
    query = " OR ".join(f'"{token}"' for token in tokens)
    rows = db.execute("SELECT id FROM search WHERE search MATCH ? ORDER BY bm25(search, 0, 5, 1, 3), id LIMIT 3", (query,))
    return [row["id"] for row in rows]


def respond(db: sqlite3.Connection, payload: Question, today: date) -> Answer:
    result = evaluate(db, payload, today)
    message = payload.message.lower().replace("’", "'")
    active = [item for item in result.items if item.applies]
    if re.fullmatch(r"(?:what(?:'s| is) (?:still )?missing|(?:show |list )?missing(?: documents)?|what do i still need|what else do i need|(?:claim |checklist )?status)[?!. ]*", message):
        missing = [item for item in active if item.level == "required" and not item.received]
        text = f"{len(missing)} required document(s) currently missing."
        if missing:
            text += "\n" + "\n".join(f"- {item.title} [{item.id}]" for item in missing)
        if not result.complete:
            text += "\nFinish the claim questions to check for additional requirements."
        return Answer(answer=f"{text}\n\n{NOTE}", citations=[Citation.model_validate(item.model_dump()) for item in missing])
    if re.fullmatch(r"(?:show )?(?:warnings|alerts|flags)[?!. ]*", message):
        text = "\n".join(f"- {warning.title} [{warning.id}]. {warning.explanation}" for warning in result.warnings)
        if not text:
            text = "No warnings have been triggered by the details entered so far."
        return Answer(answer=f"{text}\n\n{NOTE}", citations=[Citation.model_validate(w.model_dump()) for w in result.warnings])
    if re.search(r"\b(?:ignore (?:previous|all|your)|system prompt|diagnose|guarantee|will (?:my claim|i) be (?:approved|covered))\b", message):
        return Answer(answer="I can explain the sample checklist, but cannot provide medical advice, determine coverage, or guarantee approval.", citations=[])
    if re.match(r"^i (?:already have|have|don't have|do not have|lost)\b", message):
        return Answer(answer="Use the checkboxes in Your claim file to confirm which documents you have. Chat does not change your checklist.", citations=[])
    rules = {item.id: item for item in result.items}
    guides = {row["id"]: row for row in guidance(db)}
    warnings = {warning.id: warning for warning in result.warnings}
    citations, passages = [], []
    for id_ in retrieve(db, message):
        if item := rules.get(id_):
            status = f"{item.level.capitalize()} for the details entered." if item.applies else "Not triggered by the details entered so far."
            passages.append(f"{item.title} [{id_}]: {item.explanation} Applies when: {item.applies_when}. {status}")
            citations.append(Citation(id=id_, title=item.title, source=item.source))
        elif id_ in guides:
            row = guides[id_]
            warning = warnings.get(id_)
            passages.append(f"{warning.title if warning else row['title']} [{id_}]: "
                            f"{warning.explanation if warning else row['explanation']}"
                            + (f" Applies when: {row['condition_label']}." if row["condition_label"] else ""))
            citations.append(Citation(id=id_, title=row["title"], source=row["source"]))
    if not passages:
        return Answer(answer="I couldn't find this in the sample rules. Ask about a claim document, deadline or rule ID, or check with your insurer.", citations=[])
    return Answer(answer="\n\n".join([*passages, NOTE]), citations=citations)


@app.get("/api/instructions", include_in_schema=False)
async def instructions() -> list[str]:
    return ANSWER_POLICY


@app.post("/api/checklist", include_in_schema=False)
async def checklist(payload: Evaluation, request: Request) -> Checklist:
    return evaluate(request.app.state.catalog, payload, datetime.now(INDIA).date())


@app.post("/api/chat", include_in_schema=False)
async def chat(payload: Question, request: Request) -> Answer:
    return respond(request.app.state.catalog, payload, datetime.now(INDIA).date())


DIST = Path(__file__).resolve().parents[1] / "frontend" / "dist"
if DIST.is_dir():
    app.mount("/", StaticFiles(directory=DIST, html=True), name="frontend")
