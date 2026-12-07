"""
DataMan — Data Layer
ProblemStore: in-memory Memory Bank with 10-problem ceiling (FR-04).
AppState: simple in-memory store for the Answer Checker session state.
"""

from __future__ import annotations
import uuid


# ---------------------------------------------------------------------------
# ProblemStore — Memory Bank storage, enforces 10-problem ceiling
# ---------------------------------------------------------------------------

class ProblemStore:
    """
    In-memory store for Memory Bank problems.
    The 10-problem ceiling is enforced HERE — not in the UI or business logic.
    """

    MAX_PROBLEMS = 10

    def __init__(self):
        self._problems: list[dict] = []

    def add_problem(self, problem: dict) -> tuple[bool, str]:
        if len(self._problems) >= self.MAX_PROBLEMS:
            return (
                False,
                f"Memory Bank is full ({self.MAX_PROBLEMS} problems maximum). "
                "Remove a problem before adding another.",
            )
        entry = {
            "id":       str(uuid.uuid4()),
            "operand1": problem["operand1"],
            "operator": problem["operator"],
            "operand2": problem["operand2"],
        }
        self._problems.append(entry)
        return (True, "")

    def remove_problem(self, problem_id: str) -> bool:
        before = len(self._problems)
        self._problems = [p for p in self._problems if p["id"] != problem_id]
        return len(self._problems) < before

    def clear(self):
        self._problems.clear()

    def get_all(self) -> list[dict]:
        return list(self._problems)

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


# ---------------------------------------------------------------------------
# Module-level singletons (in-memory for this prototype)
# ---------------------------------------------------------------------------

# Shared ProblemStore for Memory Bank across the session
_PROBLEM_STORE = ProblemStore()

# Answer Checker free-play state: tracks current problem + attempt for one
# user. Stored as a plain dict so it's easy to inspect and reset.
_CHECKER_STATE: dict = {
    "problem": None,       # dict with operand1, operator, operand2
    "attempt_number": 0,   # how many attempts used on current problem
    "done": False,
    "last_result": None,   # last result dict from AnswerChecker
}

# In-progress Memory Bank practice state
_PRACTICE_STATE: dict = {
    "problems": [],        # list of problem dicts loaded for this run
    "index": 0,            # which problem we're on
    "checker_attempt": 0,  # attempts on current problem
    "checker_done": False,
    "last_result": None,
    "session_records": [], # finished problem records for scoring
    "active": False,
}


# Electro Flash drill state — holds an ElectroFlash instance across requests
_ELECTRO_STATE: dict = {
    "session": None,       # ElectroFlash instance or None
    "start_time": None,    # epoch seconds when GO was pressed
    "elapsed": None,       # seconds taken once finished
    "last_result": None,   # last submit_answer() dict
}


def get_electro_state() -> dict:
    return _ELECTRO_STATE


def reset_electro_state():
    _ELECTRO_STATE.update({
        "session": None,
        "start_time": None,
        "elapsed": None,
        "last_result": None,
    })


def get_problem_store() -> ProblemStore:
    return _PROBLEM_STORE


def get_checker_state() -> dict:
    return _CHECKER_STATE


def reset_checker_state():
    _CHECKER_STATE.update({
        "problem": None,
        "attempt_number": 0,
        "done": False,
        "last_result": None,
    })


def get_practice_state() -> dict:
    return _PRACTICE_STATE


def reset_practice_state():
    _PRACTICE_STATE.update({
        "problems": [],
        "index": 0,
        "checker_attempt": 0,
        "checker_done": False,
        "last_result": None,
        "session_records": [],
        "active": False,
    })
