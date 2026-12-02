"""
DataMan — Business Logic Layer
Two-attempt rule, three distinguishable outcomes, session scoring.
Ported from m4-text-only-prototype into the Flask application.
"""

from __future__ import annotations
import math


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
        correct = self._compute_correct_answer()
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

    def _compute_correct_answer(self) -> int:
        op1 = self._problem["operand1"]
        op2 = self._problem["operand2"]
        op  = self._problem["operator"]

        if op == "+":
            return op1 + op2
        elif op == "-":
            return op1 - op2
        elif op == "*":
            return op1 * op2
        elif op == "/":
            if op2 == 0:
                raise ValueError("Division by zero.")
            return math.floor(op1 / op2)
        else:
            raise ValueError(f"Unknown operator: {op}")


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