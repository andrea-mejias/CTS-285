"""
DataMan — Business Logic Layer
Two-attempt rule, three distinguishable outcomes, session scoring.
Ported from m4-text-only-prototype into the Flask application.
"""

from __future__ import annotations


OPERATORS = ("+", "-", "*", "/")


def compute_answer(problem: dict) -> int:
    """
    The single place where a problem is evaluated.
    Division is integer (floor) division, per the m4 design record.
    """
    op1, op2, op = problem["operand1"], problem["operand2"], problem["operator"]
    if op == "+":
        return op1 + op2
    if op == "-":
        return op1 - op2
    if op == "*":
        return op1 * op2
    if op == "/":
        if op2 == 0:
            raise ValueError("Division by zero.")
        return op1 // op2          # exact floor division, no float rounding
    raise ValueError(f"Unknown operator: {op}")


# ---------------------------------------------------------------------------
# AnswerChecker — single-problem state machine (two-attempt rule)
# ---------------------------------------------------------------------------

class AnswerChecker:
    """
    Tracks state for one problem.
    Rule: learner gets exactly two attempts before the answer is revealed.
    """

    MAX_ATTEMPTS = 2

    def __init__(self):
        self._problem: dict | None = None
        self._attempt_number: int = 0
        self._done: bool = False
        self._outcome: str | None = None
        self._attempts_log: list[dict] = []

    def load_problem(self, problem: dict):
        """Bind a new problem; reset attempt state."""
        self._problem = problem
        self._attempt_number = 0
        self._done = False
        self._outcome = None
        self._attempts_log = []

    def current_attempt_number(self) -> int:
        return self._attempt_number + 1

    def is_done(self) -> bool:
        return self._done

    def submit_answer(self, answer: int) -> dict:
        if self._done:
            raise RuntimeError("Problem already finished — load a new one.")
        if self._problem is None:
            raise RuntimeError("No problem loaded.")

        self._attempt_number += 1
        correct = compute_answer(self._problem)
        is_right = (answer == correct)

        if is_right and self._attempt_number == 1:
            outcome = "correct_first"
            self._done = True
        elif is_right and self._attempt_number == 2:
            outcome = "correct_second"
            self._done = True
        elif not is_right and self._attempt_number >= self.MAX_ATTEMPTS:
            outcome = "reveal"
            self._done = True
        else:
            outcome = "wrong"

        self._outcome = outcome if self._done else None

        evidence = {
            "attempt_number": self._attempt_number,
            "submitted_answer": answer,
            "correct_answer": correct,
            "is_right": is_right,
            "outcome": outcome,
        }
        self._attempts_log.append(evidence)

        attempts_remaining = max(0, self.MAX_ATTEMPTS - self._attempt_number)

        return {
            "outcome": outcome,
            "attempts_used": self._attempt_number,
            "attempts_remaining": attempts_remaining,
            "submitted_answer": answer,
            "correct_answer": correct,
            "is_right": is_right,
            "problem": dict(self._problem),
            "attempts_log": list(self._attempts_log),
        }

    def final_outcome(self) -> str | None:
        return self._outcome

    # ---- read access / persistence ----

    @property
    def problem(self) -> dict | None:
        return dict(self._problem) if self._problem else None

    @property
    def attempts_used(self) -> int:
        return self._attempt_number

    def to_dict(self) -> dict:
        """JSON-safe snapshot so state can live in the browser session."""
        return {
            "problem": self.problem,
            "attempt_number": self._attempt_number,
            "done": self._done,
            "outcome": self._outcome,
            "attempts_log": list(self._attempts_log),
        }

    @classmethod
    def from_dict(cls, data: dict) -> "AnswerChecker":
        obj = cls()
        problem = data["problem"]
        if problem is not None:
            compute_answer(problem)            # validates shape and operator
            obj._problem = {k: problem[k] for k in ("operand1", "operator", "operand2")}
        obj._attempt_number = int(data["attempt_number"])
        obj._done = bool(data["done"])
        obj._outcome = data["outcome"]
        obj._attempts_log = list(data.get("attempts_log", []))
        if not 0 <= obj._attempt_number <= cls.MAX_ATTEMPTS:
            raise ValueError("attempt_number out of range")
        return obj


# ---------------------------------------------------------------------------
# MemoryBank — sequences stored problems
# ---------------------------------------------------------------------------

class MemoryBank:
    def __init__(self, problems: list[dict]):
        self._problems = list(problems)
        self._index = 0

    def has_next(self) -> bool:
        return self._index < len(self._problems)

    def next_problem(self) -> dict:
        if not self.has_next():
            raise StopIteration("No more problems in Memory Bank.")
        p = self._problems[self._index]
        self._index += 1
        return p

    def total(self) -> int:
        return len(self._problems)

    def current_position(self) -> int:
        return self._index


# ---------------------------------------------------------------------------
# ElectroFlash — timed math-table drill (all facts for one number + operation)
# ---------------------------------------------------------------------------

class ElectroFlash:
    """
    Implements the Electro Flash mode from the DataMan manual.
    Generates all problems for a chosen multiplication/addition table (0–9),
    presents them in order, allows two attempts per problem, and tracks the
    total time taken (measured in elapsed seconds by the caller).

    Table number (0-9) + operator determines the problem set.
    E.g., table=5, operator=* → 5×0, 5×1, … 5×9 (order controlled by level).
    """

    MAX_ATTEMPTS = 2
    OPERATORS = OPERATORS

    def __init__(self, table: int, operator: str, level: int = 1):
        if operator not in self.OPERATORS:
            raise ValueError(f"Operator must be one of {self.OPERATORS}")
        if not (0 <= table <= 9):
            raise ValueError("Table number must be 0–9")
        if level not in (1, 2):
            raise ValueError("Level must be 1 or 2")
        self._table = table
        self._operator = operator
        self._level = level          # 1 = table number first, 2 = table number second
        self._problems = self._generate_problems()
        if not self._problems:
            raise ValueError(
                "That table has no problems for this operation and level "
                "(for example, nothing can be divided by 0). Try another combination."
            )
        self._index = 0
        self._records: list[dict] = []
        self._attempt_on_current = 0
        self._done = False

    # ---- public API ----

    def total_problems(self) -> int:
        return len(self._problems)

    def current_index(self) -> int:
        return self._index

    def is_finished(self) -> bool:
        return self._done

    def current_problem(self) -> dict | None:
        if self._done or self._index >= len(self._problems):
            return None
        return dict(self._problems[self._index])

    def attempts_on_current(self) -> int:
        return self._attempt_on_current

    def submit_answer(self, answer: int) -> dict:
        """Submit an answer for the current problem. Returns result dict."""
        if self._done:
            raise RuntimeError("Session already finished.")
        prob = self._problems[self._index]
        self._attempt_on_current += 1
        correct = compute_answer(prob)
        is_right = (answer == correct)

        if is_right and self._attempt_on_current == 1:
            outcome = "correct_first"
            advance = True
        elif is_right and self._attempt_on_current == 2:
            outcome = "correct_second"
            advance = True
        elif not is_right and self._attempt_on_current >= self.MAX_ATTEMPTS:
            outcome = "reveal"
            advance = True
        else:
            outcome = "wrong"
            advance = False

        result = {
            "outcome": outcome,
            "is_right": is_right,
            "submitted_answer": answer,
            "correct_answer": correct,
            "attempts_used": self._attempt_on_current,
            "problem": dict(prob),
            "advance": advance,
        }

        if advance:
            self._records.append({
                "problem_number": self._index + 1,
                "operand1": prob["operand1"],
                "operator": prob["operator"],
                "operand2": prob["operand2"],
                "outcome": outcome,
                "attempts_used": self._attempt_on_current,
            })
            self._index += 1
            self._attempt_on_current = 0
            if self._index >= len(self._problems):
                self._done = True

        return result

    def get_score(self) -> dict:
        tried = len(self._records)
        right = sum(
            1 for r in self._records
            if r["outcome"] in ("correct_first", "correct_second")
        )
        return {
            "right": right,
            "tried": tried,
            "records": list(self._records),
            "table": self._table,
            "operator": self._operator,
        }

    def records(self) -> list[dict]:
        return list(self._records)

    # ---- internals ----

    def _generate_problems(self) -> list[dict]:
        """Build the ordered list of problems for this table."""
        problems = []
        for other in range(10):
            if self._level == 1:
                op1, op2 = self._table, other
            else:
                op1, op2 = other, self._table

            # Skip division by zero
            if self._operator == "/" and op2 == 0:
                continue
            # Skip subtraction that would go negative
            if self._operator == "-" and op1 < op2:
                continue

            problems.append({
                "operand1": op1,
                "operator": self._operator,
                "operand2": op2,
            })
        return problems

    # ---- persistence ----

    def to_dict(self) -> dict:
        """JSON-safe snapshot so the drill can live in the browser session."""
        return {
            "table": self._table,
            "operator": self._operator,
            "level": self._level,
            "index": self._index,
            "attempt_on_current": self._attempt_on_current,
            "done": self._done,
            "records": list(self._records),
        }

    @classmethod
    def from_dict(cls, data: dict) -> "ElectroFlash":
        obj = cls(int(data["table"]), data["operator"], int(data["level"]))
        obj._index = int(data["index"])
        obj._attempt_on_current = int(data["attempt_on_current"])
        obj._done = bool(data["done"])
        obj._records = list(data["records"])
        if not 0 <= obj._index <= len(obj._problems):
            raise ValueError("index out of range")
        if not 0 <= obj._attempt_on_current < cls.MAX_ATTEMPTS:
            raise ValueError("attempt count out of range")
        return obj


# ---------------------------------------------------------------------------
# Session — accumulates per-problem evidence for score and reporting
# ---------------------------------------------------------------------------

class Session:
    def __init__(self):
        self._records: list[dict] = []
        self._current: dict | None = None
        self._problem_counter: int = 0

    def start_problem(self, problem: dict):
        self._problem_counter += 1
        self._current = {
            "problem_number": self._problem_counter,
            "operand1": problem["operand1"],
            "operator": problem["operator"],
            "operand2": problem["operand2"],
            "attempts": [],
            "outcome": None,
            "attempts_used": 0,
        }

    def record_attempt(self, result: dict):
        if self._current is None:
            raise RuntimeError("Call start_problem() before record_attempt().")
        self._current["attempts"].append({
            "attempt_number": result["attempts_used"],
            "submitted":      result["submitted_answer"],
            "correct":        result["correct_answer"],
            "is_right":       result["is_right"],
        })
        self._current["attempts_used"] = result["attempts_used"]
        if result["outcome"] in ("correct_first", "correct_second", "reveal"):
            self._current["outcome"] = result["outcome"]

    def finish_problem(self):
        if self._current is not None:
            self._records.append(dict(self._current))
            self._current = None

    def get_score(self) -> dict:
        tried = len(self._records)
        right = sum(
            1 for r in self._records
            if r["outcome"] in ("correct_first", "correct_second")
        )
        return {
            "right":   right,
            "tried":   tried,
            "details": list(self._records),
        }
