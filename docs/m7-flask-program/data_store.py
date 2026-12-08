"""
DataMan — Data Layer

ProblemStore: the Memory Bank, with its 10-problem ceiling (FR-04) enforced HERE.

Per-visitor state (bank, Answer Checker, Practice, Electro Flash) is kept in
Flask's signed session cookie, so every visitor gets their own data and the app
needs no shared globals or server-side storage. It also means any number of
worker processes can serve requests. Data lasts as long as the cookie
(PERMANENT_SESSION_LIFETIME) and is lost if the visitor clears their cookies.
"""

from __future__ import annotations
import logging
import secrets

from flask import session

from business_logic import AnswerChecker, ElectroFlash

log = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# ProblemStore — Memory Bank storage, enforces 10-problem ceiling
# ---------------------------------------------------------------------------

class ProblemStore:
    """The 10-problem ceiling is enforced HERE — not in the UI or business logic."""

    MAX_PROBLEMS = 10

    def __init__(self, problems: list[dict] | None = None):
        self._problems: list[dict] = [dict(p) for p in (problems or [])][: self.MAX_PROBLEMS]

    def add_problem(self, problem: dict) -> tuple[bool, str]:
        if len(self._problems) >= self.MAX_PROBLEMS:
            return (
                False,
                f"Memory Bank is full ({self.MAX_PROBLEMS} problems maximum). "
                "Remove a problem before adding another.",
            )
        self._problems.append({
            "id":       secrets.token_hex(4),
            "operand1": problem["operand1"],
            "operator": problem["operator"],
            "operand2": problem["operand2"],
        })
        return (True, "")

    def remove_problem(self, problem_id: str) -> bool:
        before = len(self._problems)
        self._problems = [p for p in self._problems if p["id"] != problem_id]
        return len(self._problems) < before

    def clear(self):
        self._problems.clear()

    def get_all(self) -> list[dict]:
        return [dict(p) for p in self._problems]

    def get_by_id(self, problem_id: str) -> dict | None:
        for p in self._problems:
            if p["id"] == problem_id:
                return dict(p)
        return None

    def count(self) -> int:
        return len(self._problems)

    def is_full(self) -> bool:
        return len(self._problems) >= self.MAX_PROBLEMS

    def is_empty(self) -> bool:
        return len(self._problems) == 0

    def to_list(self) -> list[dict]:
        return self.get_all()


# ---------------------------------------------------------------------------
# Session-backed accessors
# ---------------------------------------------------------------------------

_BANK = "bank"
_CHECKER = "checker"
_PRACTICE = "practice"
_ELECTRO = "electro"


def _discard_corrupt(key: str, exc: Exception):
    """A bad/stale payload must never take a page down — start that mode fresh."""
    log.warning("Discarding unreadable %r session state: %s", key, exc)
    session.pop(key, None)


# ---- Memory Bank ----

def get_problem_store() -> ProblemStore:
    try:
        return ProblemStore(session.get(_BANK))
    except (KeyError, TypeError, ValueError) as exc:
        _discard_corrupt(_BANK, exc)
        return ProblemStore()


def save_problem_store(store: ProblemStore):
    session[_BANK] = store.to_list()


# ---- Answer Checker (free play) ----

def _checker_default() -> dict:
    return {"checker": None, "last_result": None}


def get_checker_state() -> dict:
    raw = session.get(_CHECKER)
    if not raw:
        return _checker_default()
    try:
        checker = AnswerChecker.from_dict(raw["checker"]) if raw["checker"] else None
        return {"checker": checker, "last_result": raw["last_result"]}
    except (KeyError, TypeError, ValueError) as exc:
        _discard_corrupt(_CHECKER, exc)
        return _checker_default()


def save_checker_state(state: dict):
    checker = state["checker"]
    session[_CHECKER] = {
        "checker": checker.to_dict() if checker else None,
        "last_result": state["last_result"],
    }


def reset_checker_state():
    session.pop(_CHECKER, None)


# ---- Memory Bank practice ----

def _practice_default() -> dict:
    return {
        "active": False,
        "problems": [],        # snapshot of the bank taken when practice began
        "index": 0,
        "checker": None,       # AnswerChecker for the current problem
        "last_result": None,
        "records": [],         # one record per finished problem
        "ended_early": False,
    }


def get_practice_state() -> dict:
    raw = session.get(_PRACTICE)
    if not raw:
        return _practice_default()
    try:
        state = _practice_default()
        state.update(
            active=bool(raw["active"]),
            problems=list(raw["problems"]),
            index=int(raw["index"]),
            checker=AnswerChecker.from_dict(raw["checker"]) if raw["checker"] else None,
            last_result=raw["last_result"],
            records=list(raw["records"]),
            ended_early=bool(raw["ended_early"]),
        )
        if not 0 <= state["index"] <= len(state["problems"]):
            raise ValueError("index out of range")
        return state
    except (KeyError, TypeError, ValueError) as exc:
        _discard_corrupt(_PRACTICE, exc)
        return _practice_default()


def save_practice_state(state: dict):
    checker = state["checker"]
    session[_PRACTICE] = {
        "active": state["active"],
        "problems": state["problems"],
        "index": state["index"],
        "checker": checker.to_dict() if checker else None,
        "last_result": state["last_result"],
        "records": state["records"],
        "ended_early": state["ended_early"],
    }


def reset_practice_state():
    session.pop(_PRACTICE, None)


# ---- Electro Flash ----

def _electro_default() -> dict:
    return {"session": None, "start_time": None, "elapsed": None, "last_result": None}


def get_electro_state() -> dict:
    raw = session.get(_ELECTRO)
    if not raw:
        return _electro_default()
    try:
        return {
            "session": ElectroFlash.from_dict(raw["session"]) if raw["session"] else None,
            "start_time": raw["start_time"],
            "elapsed": raw["elapsed"],
            "last_result": raw["last_result"],
        }
    except (KeyError, TypeError, ValueError) as exc:
        _discard_corrupt(_ELECTRO, exc)
        return _electro_default()


def save_electro_state(state: dict):
    ef = state["session"]
    session[_ELECTRO] = {
        "session": ef.to_dict() if ef else None,
        "start_time": state["start_time"],
        "elapsed": state["elapsed"],
        "last_result": state["last_result"],
    }


def reset_electro_state():
    session.pop(_ELECTRO, None)
