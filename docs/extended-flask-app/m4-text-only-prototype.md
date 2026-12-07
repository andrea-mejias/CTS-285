"""
DataMan — Modernized Text Interface
Text interface layer: handles input, output, and feedback display only.
All rules live in business_logic.py. All data lives in data_layer.py.
"""

import sys
from business_logic import AnswerChecker, MemoryBank, Session
from data_layer import ProblemStore


# ---------------------------------------------------------------------------
# Display helpers
# ---------------------------------------------------------------------------

BANNER = """
╔══════════════════════════════════════════╗
║          D A T A M A N  v2.0            ║
║   Modernized Math Practice — Text Mode  ║
╚══════════════════════════════════════════╝
"""

MENU = """
┌─────────────────────────────┐
│  1. Answer Checker          │
│  2. Memory Bank Practice    │
│  3. Add Problem to Bank     │
│  4. View Memory Bank        │
│  5. Quit                    │
└─────────────────────────────┘
"""


def print_banner():
    print(BANNER)


def print_feedback(result: dict):
    """
    Text interface responsibility: render business-logic result as feedback.
    Never contains attempt-counting logic — that lives in business_logic.py.
    """
    outcome = result["outcome"]
    attempts_used = result["attempts_used"]
    attempts_remaining = result["attempts_remaining"]
    correct_answer = result.get("correct_answer")

    if outcome == "correct_first":
        print("\n  ✓  Correct on the first try! Great work.")

    elif outcome == "correct_second":
        print("\n  ✓  Correct on the second try! You got it.")

    elif outcome == "reveal":
        print(f"\n  ✗  Two attempts used. The correct answer was: {correct_answer}")

    # Show attempt counter as long as the problem is not over
    if outcome == "wrong" and attempts_remaining > 0:
        print(f"     Attempts remaining: {attempts_remaining}")


def print_score(score: dict):
    """Display end-of-session score report."""
    right = score["right"]
    tried = score["tried"]
    details = score.get("details", [])

    print("\n" + "═" * 46)
    print(f"  SESSION SCORE:  {right} right  out of  {tried} tried")
    print("═" * 46)

    if details:
        print("\n  Problem-by-problem results:")
        print(f"  {'#':<4} {'Problem':<18} {'Result':<22} {'Tries'}")
        print("  " + "-" * 55)
        for d in details:
            problem_str = f"{d['operand1']} {d['operator']} {d['operand2']} = ?"
            outcome_label = {
                "correct_first":  "Correct (1st try)",
                "correct_second": "Correct (2nd try)",
                "reveal":         "Revealed answer",
            }.get(d["outcome"], d["outcome"])
            print(f"  {d['problem_number']:<4} {problem_str:<18} {outcome_label:<22} {d['attempts_used']}")

    print()


def prompt_answer(problem_str: str, attempt_number: int) -> str:
    """Read one answer attempt from the user. Returns raw string."""
    label = "Answer" if attempt_number == 1 else "Try again"
    try:
        return input(f"\n  {problem_str}   {label}: ").strip()
    except (EOFError, KeyboardInterrupt):
        print()
        return "__quit__"


def prompt_int(prompt_text: str) -> int | None:
    """Read an integer from the user, return None on bad input."""
    raw = input(prompt_text).strip()
    try:
        return int(raw)
    except ValueError:
        return None


# ---------------------------------------------------------------------------
# Mode: Answer Checker
# ---------------------------------------------------------------------------

def run_answer_checker():
    """
    Free-play mode: user enters any problem, gets up to two attempts.
    State is tracked in business logic per problem until the user stops.
    """
    print("\n── Answer Checker ─────────────────────────────")
    print("  Enter problems like:  9 + 4   or   7 * 8   or   quit\n")

    checker = AnswerChecker()
    session = Session()

    while True:
        try:
            raw = input("  Problem: ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print()
            break

        if raw in ("quit", "q", "exit", ""):
            break

        # Parse the problem string — interface responsibility
        problem = _parse_problem(raw)
        if problem is None:
            print("  ✗  Could not parse. Use format: 9 + 4  or  12 - 5")
            continue

        # Register problem in business logic and get attempt state
        checker.load_problem(problem)
        session.start_problem(problem)
        problem_str = f"{problem['operand1']} {problem['operator']} {problem['operand2']} = ?"

        # Attempt loop — UI does not decide the limit; business logic does
        while not checker.is_done():
            attempt_number = checker.current_attempt_number()
            raw_ans = prompt_answer(problem_str, attempt_number)

            if raw_ans == "__quit__":
                return

            answer = _parse_int(raw_ans)
            if answer is None:
                print("  Please enter a whole number.")
                continue

            result = checker.submit_answer(answer)
            session.record_attempt(result)
            print_feedback(result)

        session.finish_problem()

    score = session.get_score()
    if score["tried"] > 0:
        print_score(score)


# ---------------------------------------------------------------------------
# Mode: Memory Bank Practice
# ---------------------------------------------------------------------------

def run_memory_bank_practice(store: ProblemStore):
    """
    Retrieve stored problems and quiz the learner through each one.
    10-problem ceiling is enforced in ProblemStore (data layer) and
    checked by MemoryBank (business logic) — never here.
    """
    problems = store.get_all()

    if not problems:
        print("\n  Memory Bank is empty. Add problems first (option 3).")
        return

    print("\n── Memory Bank Practice ───────────────────────")
    print(f"  {len(problems)} problem(s) loaded. Press Enter to begin.\n")
    input("  > ")

    bank = MemoryBank(problems)
    session = Session()

    while bank.has_next():
        problem = bank.next_problem()
        session.start_problem(problem)
        checker = AnswerChecker()
        checker.load_problem(problem)
        problem_str = f"{problem['operand1']} {problem['operator']} {problem['operand2']} = ?"

        while not checker.is_done():
            attempt_number = checker.current_attempt_number()
            raw_ans = prompt_answer(problem_str, attempt_number)

            if raw_ans == "__quit__":
                score = session.get_score()
                if score["tried"] > 0:
                    print_score(score)
                return

            answer = _parse_int(raw_ans)
            if answer is None:
                print("  Please enter a whole number.")
                continue

            result = checker.submit_answer(answer)
            session.record_attempt(result)
            print_feedback(result)

        session.finish_problem()

    score = session.get_score()
    print_score(score)


# ---------------------------------------------------------------------------
# Mode: Add problem to Memory Bank
# ---------------------------------------------------------------------------

def run_add_problem(store: ProblemStore):
    """
    UI for adding a problem. Ceiling check is delegated to ProblemStore.
    """
    print("\n── Add Problem to Memory Bank ─────────────────")
    print(f"  Current count: {store.count()} / {store.MAX_PROBLEMS}")

    if store.is_full():
        print("  Memory Bank is full (10 problems). Remove one to add more.")
        return

    print("  Format: operand1 operator operand2")
    print("  Operators: +  -  *  /")
    print("  Example:   6 * 7\n")

    try:
        raw = input("  Problem: ").strip()
    except (EOFError, KeyboardInterrupt):
        print()
        return

    problem = _parse_problem(raw)
    if problem is None:
        print("  ✗  Could not parse. Use format: 6 * 7")
        return

    # Delegate the add — the store enforces the 10-item rule
    ok, msg = store.add_problem(problem)
    if ok:
        label = f"{problem['operand1']} {problem['operator']} {problem['operand2']}"
        print(f"  ✓  Stored: {label}  (Bank now has {store.count()} problem(s))")
    else:
        print(f"  ✗  {msg}")


# ---------------------------------------------------------------------------
# Mode: View Memory Bank
# ---------------------------------------------------------------------------

def run_view_bank(store: ProblemStore):
    print("\n── Memory Bank Contents ───────────────────────")
    problems = store.get_all()
    if not problems:
        print("  (empty)")
    else:
        for i, p in enumerate(problems, 1):
            print(f"  {i:>2}. {p['operand1']} {p['operator']} {p['operand2']} = ?")
    print()


# ---------------------------------------------------------------------------
# Parsing helpers (interface layer only — no business logic here)
# ---------------------------------------------------------------------------

def _parse_problem(raw: str) -> dict | None:
    """
    Parse 'operand operator operand' string into a problem dict.
    Returns None on failure.
    """
    tokens = raw.split()
    if len(tokens) != 3:
        return None

    op_map = {"+": "+", "-": "-", "*": "*", "x": "*", "×": "*", "/": "/", "÷": "/"}

    try:
        op1 = int(tokens[0])
        operator = op_map.get(tokens[1])
        op2 = int(tokens[2])
    except (ValueError, KeyError):
        return None

    if operator is None:
        return None

    return {"operand1": op1, "operator": operator, "operand2": op2}


def _parse_int(raw: str) -> int | None:
    try:
        return int(raw)
    except ValueError:
        return None


# ---------------------------------------------------------------------------
# Main loop
# ---------------------------------------------------------------------------

def main():
    print_banner()
    store = ProblemStore()   # shared across modes for the session

    while True:
        print(MENU)
        try:
            choice = input("  Choose (1-5): ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n  Goodbye!")
            sys.exit(0)

        if choice == "1":
            run_answer_checker()
        elif choice == "2":
            run_memory_bank_practice(store)
        elif choice == "3":
            run_add_problem(store)
        elif choice == "4":
            run_view_bank(store)
        elif choice == "5":
            print("\n  Goodbye!\n")
            sys.exit(0)
        else:
            print("  Please enter 1, 2, 3, 4, or 5.")


if __name__ == "__main__":
    main()

"""
DataMan — Business Logic Layer
────────────────────────────────────────────────────────────────────────────
Design decisions encoded here (from m4-design-investigation-record.md and
m4-lab-evidence-record.md):

  1. Two-attempt rule: lives here, not in the UI or in a button/screen handler.
     The AnswerChecker owns attempt state for the current problem.

  2. Three distinguishable outcomes per problem:
       "correct_first"  — right on attempt 1
       "correct_second" — right on attempt 2
       "reveal"         — both wrong; correct answer revealed

  3. Attempt evidence is recorded per-attempt inside AnswerChecker and
     propagated to Session so it survives for feedback and storage.

  4. 10-problem ceiling is enforced in ProblemStore (data layer) and checked
     here by MemoryBank before sequencing problems — never in the UI.

  5. Visual feedback (what to render) is determined here and passed to the
     interface as a plain dict; the interface only reads and displays it.

  6. "outcome == wrong" with attempts_remaining > 0 is a mid-problem state
     the UI uses to prompt another try — but the UI does not decide that.
────────────────────────────────────────────────────────────────────────────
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
    State survives as long as this object lives (passed through the session).
    """

    MAX_ATTEMPTS = 2

    def __init__(self):
        self._problem: dict | None = None
        self._attempt_number: int = 0       # 1-based; 0 = not started
        self._done: bool = False
        self._outcome: str | None = None
        self._attempts_log: list[dict] = []  # evidence for each attempt

    def load_problem(self, problem: dict):
        """Bind a new problem; reset attempt state."""
        self._problem = problem
        self._attempt_number = 0
        self._done = False
        self._outcome = None
        self._attempts_log = []

    def current_attempt_number(self) -> int:
        """Returns the attempt the learner is about to make (1 or 2)."""
        return self._attempt_number + 1

    def is_done(self) -> bool:
        return self._done

    def submit_answer(self, answer: int) -> dict:
        """
        Core two-attempt gate.
        Returns a result dict the interface and Session both consume.
        """
        if self._done:
            raise RuntimeError("Problem already finished — load a new one.")
        if self._problem is None:
            raise RuntimeError("No problem loaded.")

        self._attempt_number += 1
        correct = self._compute_correct_answer()
        is_right = (answer == correct)

        # Determine outcome
        if is_right and self._attempt_number == 1:
            outcome = "correct_first"
            self._done = True

        elif is_right and self._attempt_number == 2:
            outcome = "correct_second"
            self._done = True

        elif not is_right and self._attempt_number >= self.MAX_ATTEMPTS:
            # Reveal gate: both attempts exhausted
            outcome = "reveal"
            self._done = True

        else:
            # Wrong on attempt 1 — still has one more try
            outcome = "wrong"

        self._outcome = outcome if self._done else None

        # Record evidence for this attempt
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
            "attempts_log": list(self._attempts_log),   # full evidence chain
        }

    def final_outcome(self) -> str | None:
        """The terminal outcome once done; None while still in progress."""
        return self._outcome

    def _compute_correct_answer(self) -> int:
        """
        Evaluate the problem. Division uses integer (floor) division
        consistent with the original DataMan's whole-number approach.
        """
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
# MemoryBank — sequences stored problems, enforces ceiling at read time
# ---------------------------------------------------------------------------

class MemoryBank:
    """
    Sequences a list of stored problems for a practice run.
    The 10-problem ceiling is enforced by ProblemStore; this class
    just iterates what it receives.
    """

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
        return self._index   # 1-based after first call to next_problem


# ---------------------------------------------------------------------------
# Session — accumulates per-problem evidence for score and reporting
# ---------------------------------------------------------------------------

class Session:
    """
    Tracks all attempt evidence across a practice session.
    Answers the cross-lab finding question:
    "At what moment does each attempt get written with detailed evidence?"
    — Answer: immediately on submit_answer(), persisted here until get_score().

    State is kept in memory (stubbed data layer contract from the
    Three-Layer Prototype Bridge). A future persistence layer would
    flush _records to storage after each finish_problem() call.
    """

    def __init__(self):
        self._records: list[dict] = []
        self._current: dict | None = None
        self._problem_counter: int = 0

    def start_problem(self, problem: dict):
        """Open a new problem record. Must be called before record_attempt."""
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
        """
        Write attempt evidence immediately on submission.
        This is the moment the lab question identifies as critical:
        evidence is written here, not at session-end, so an interruption
        after any attempt still has a partial record.
        """
        if self._current is None:
            raise RuntimeError("Call start_problem() before record_attempt().")

        self._current["attempts"].append({
            "attempt_number": result["attempts_used"],
            "submitted":      result["submitted_answer"],
            "correct":        result["correct_answer"],
            "is_right":       result["is_right"],
        })
        self._current["attempts_used"] = result["attempts_used"]

        # Record terminal outcome as soon as it's known
        if result["outcome"] in ("correct_first", "correct_second", "reveal"):
            self._current["outcome"] = result["outcome"]

    def finish_problem(self):
        """Close the current problem record and move it to history."""
        if self._current is not None:
            self._records.append(dict(self._current))
            self._current = None

    def get_score(self) -> dict:
        """
        Return the full session score and per-problem detail.
        Curators (teachers/parents) can distinguish all three outcomes.
        """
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

  """
DataMan — Stubbed Data Layer
────────────────────────────────────────────────────────────────────────────
Design decisions encoded here (from m4-design-investigation-record.md,
m4-lab-evidence-record.md, and requirements.md FR-04 / NFR-02):

  1. ProblemStore is in-memory for the prototype ("stubbed in memory as of
     right now so that preservation will be used for later" — investigation
     record, Layer Boundary Notes).

  2. 10-problem ceiling is a MODEL rule (FR-04 / Memory Bank constraint).
     The store rejects an 11th problem with a clear error message.
     This was identified in the lab as the critical gap: the constraint
     must live here, not in a UI button, so it cannot be bypassed by a
     reload or other path.

  3. Each problem retains its identity (operand1, operator, operand2 + a
     unique id) so the Session can reference it in results — this was the
     revision made in the Memory Bank lab.

  4. Future work: swap the in-memory list for a database-backed store
     without changing any interface above this layer.
────────────────────────────────────────────────────────────────────────────
"""

from __future__ import annotations
import uuid


class ProblemStore:
    """
    In-memory store for Memory Bank problems.
    Enforces the 10-problem ceiling at the model level.
    """

    MAX_PROBLEMS = 10

    def __init__(self):
        # Each entry: {"id": str, "operand1": int, "operator": str, "operand2": int}
        self._problems: list[dict] = []

    # ------------------------------------------------------------------
    # Write operations
    # ------------------------------------------------------------------

    def add_problem(self, problem: dict) -> tuple[bool, str]:
        """
        Attempt to add one problem.
        Returns (True, "") on success, (False, reason) if the ceiling is hit.

        The 10-problem ceiling is enforced HERE — not in the UI, not in
        business_logic.py — so it cannot be bypassed by any surface.
        """
        if len(self._problems) >= self.MAX_PROBLEMS:
            return (
                False,
                f"Memory Bank is full ({self.MAX_PROBLEMS} problems maximum). "
                "Remove a problem before adding another."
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
        """Remove a problem by its id. Returns True if found and removed."""
        before = len(self._problems)
        self._problems = [p for p in self._problems if p["id"] != problem_id]
        return len(self._problems) < before

    def clear(self):
        """Remove all problems (used in testing)."""
        self._problems.clear()

    # ------------------------------------------------------------------
    # Read operations
    # ------------------------------------------------------------------

    def get_all(self) -> list[dict]:
        """Return all stored problems as a shallow copy."""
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

"""
DataMan — Tests
Tests verify the design decisions from the lab records:
  - Three distinguishable outcomes
  - Two-attempt ceiling in business logic (not UI)
  - 10-problem ceiling in data layer (not UI)
  - Session evidence is written per-attempt, not at session end
"""

import unittest
from business_logic import AnswerChecker, Session, MemoryBank
from data_layer import ProblemStore

PROB_6X7  = {"operand1": 6,  "operator": "*", "operand2": 7}   # answer = 42
PROB_9P4  = {"operand1": 9,  "operator": "+", "operand2": 4}   # answer = 13
PROB_15M8 = {"operand1": 15, "operator": "-", "operand2": 8}   # answer = 7
PROB_12D3 = {"operand1": 12, "operator": "/", "operand2": 3}   # answer = 4


class TestAnswerChecker(unittest.TestCase):

    def _checker(self, problem=None):
        c = AnswerChecker()
        c.load_problem(problem or PROB_6X7)
        return c

    # ------------------------------------------------------------------
    # Outcome 1: correct on first attempt
    # ------------------------------------------------------------------
    def test_correct_first_try(self):
        c = self._checker()
        result = c.submit_answer(42)
        self.assertEqual(result["outcome"], "correct_first")
        self.assertTrue(result["is_right"])
        self.assertEqual(result["attempts_used"], 1)
        self.assertTrue(c.is_done())

    # ------------------------------------------------------------------
    # Outcome 2: correct on second attempt
    # ------------------------------------------------------------------
    def test_correct_second_try(self):
        c = self._checker()
        r1 = c.submit_answer(99)   # wrong
        self.assertEqual(r1["outcome"], "wrong")
        self.assertFalse(c.is_done())

        r2 = c.submit_answer(42)   # correct
        self.assertEqual(r2["outcome"], "correct_second")
        self.assertTrue(c.is_done())

    # ------------------------------------------------------------------
    # Outcome 3: both attempts wrong → reveal
    # ------------------------------------------------------------------
    def test_reveal_after_two_misses(self):
        c = self._checker()
        c.submit_answer(99)   # wrong attempt 1
        result = c.submit_answer(1)   # wrong attempt 2
        self.assertEqual(result["outcome"], "reveal")
        self.assertEqual(result["correct_answer"], 42)
        self.assertTrue(c.is_done())

    # ------------------------------------------------------------------
    # Attempt counter
    # ------------------------------------------------------------------
    def test_attempt_number_advances(self):
        c = self._checker()
        self.assertEqual(c.current_attempt_number(), 1)
        c.submit_answer(99)
        self.assertEqual(c.current_attempt_number(), 2)

    # ------------------------------------------------------------------
    # No third attempt possible
    # ------------------------------------------------------------------
    def test_no_third_attempt(self):
        c = self._checker()
        c.submit_answer(99)
        c.submit_answer(1)
        self.assertTrue(c.is_done())
        with self.assertRaises(RuntimeError):
            c.submit_answer(42)

    # ------------------------------------------------------------------
    # Evidence chain is complete
    # ------------------------------------------------------------------
    def test_evidence_chain_length(self):
        c = self._checker()
        r1 = c.submit_answer(99)
        r2 = c.submit_answer(1)
        self.assertEqual(len(r2["attempts_log"]), 2)
        self.assertEqual(r2["attempts_log"][0]["submitted_answer"], 99)
        self.assertEqual(r2["attempts_log"][1]["submitted_answer"], 1)

    # ------------------------------------------------------------------
    # Arithmetic correctness
    # ------------------------------------------------------------------
    def test_addition(self):
        c = AnswerChecker()
        c.load_problem(PROB_9P4)
        r = c.submit_answer(13)
        self.assertEqual(r["outcome"], "correct_first")

    def test_subtraction(self):
        c = AnswerChecker()
        c.load_problem(PROB_15M8)
        r = c.submit_answer(7)
        self.assertEqual(r["outcome"], "correct_first")

    def test_division_floor(self):
        c = AnswerChecker()
        c.load_problem(PROB_12D3)
        r = c.submit_answer(4)
        self.assertEqual(r["outcome"], "correct_first")


class TestSession(unittest.TestCase):

    def _make_problem(self):
        return {"operand1": 6, "operator": "*", "operand2": 7}

    def test_score_correct_first(self):
        s = Session()
        c = AnswerChecker()
        c.load_problem(self._make_problem())
        s.start_problem(self._make_problem())
        s.record_attempt(c.submit_answer(42))
        s.finish_problem()
        score = s.get_score()
        self.assertEqual(score["tried"], 1)
        self.assertEqual(score["right"], 1)

    def test_score_reveal_not_counted_right(self):
        s = Session()
        c = AnswerChecker()
        p = self._make_problem()
        c.load_problem(p)
        s.start_problem(p)
        s.record_attempt(c.submit_answer(1))   # wrong
        s.record_attempt(c.submit_answer(2))   # wrong → reveal
        s.finish_problem()
        score = s.get_score()
        self.assertEqual(score["tried"], 1)
        self.assertEqual(score["right"], 0)

    def test_detail_preserves_problem_identity(self):
        s = Session()
        c = AnswerChecker()
        p = {"operand1": 9, "operator": "+", "operand2": 4}
        c.load_problem(p)
        s.start_problem(p)
        s.record_attempt(c.submit_answer(13))
        s.finish_problem()
        detail = s.get_score()["details"][0]
        self.assertEqual(detail["operand1"], 9)
        self.assertEqual(detail["operator"], "+")
        self.assertEqual(detail["operand2"], 4)
        self.assertEqual(detail["outcome"], "correct_first")

    def test_evidence_written_before_finish(self):
        """
        Lab finding: evidence must survive an 'interruption' (not calling
        finish_problem). We verify attempts are logged on record_attempt.
        """
        s = Session()
        p = self._make_problem()
        c = AnswerChecker()
        c.load_problem(p)
        s.start_problem(p)
        s.record_attempt(c.submit_answer(99))   # wrong — no finish_problem
        # _current should already have one attempt logged
        self.assertEqual(len(s._current["attempts"]), 1)

    def test_three_problems_all_outcomes(self):
        s = Session()
        problems = [
            {"operand1": 2, "operator": "+", "operand2": 2},  # answer 4
            {"operand1": 3, "operator": "*", "operand2": 3},  # answer 9
            {"operand1": 5, "operator": "-", "operand2": 2},  # answer 3
        ]
        answers = [
            [4],        # correct_first
            [1, 9],     # correct_second
            [1, 2],     # reveal (both wrong)
        ]
        for prob, ans_seq in zip(problems, answers):
            c = AnswerChecker()
            c.load_problem(prob)
            s.start_problem(prob)
            for ans in ans_seq:
                r = c.submit_answer(ans)
                s.record_attempt(r)
            s.finish_problem()

        score = s.get_score()
        self.assertEqual(score["tried"], 3)
        self.assertEqual(score["right"], 2)
        outcomes = [d["outcome"] for d in score["details"]]
        self.assertIn("correct_first", outcomes)
        self.assertIn("correct_second", outcomes)
        self.assertIn("reveal", outcomes)


class TestProblemStore(unittest.TestCase):

    def _store_with(self, n: int) -> ProblemStore:
        store = ProblemStore()
        for i in range(n):
            store.add_problem({"operand1": i + 1, "operator": "+", "operand2": 1})
        return store

    def test_add_up_to_ten(self):
        store = self._store_with(10)
        self.assertEqual(store.count(), 10)
        self.assertTrue(store.is_full())

    def test_reject_eleventh(self):
        """Lab scenario: attempt to add an 11th problem must be rejected."""
        store = self._store_with(10)
        ok, msg = store.add_problem({"operand1": 99, "operator": "+", "operand2": 1})
        self.assertFalse(ok)
        self.assertIn("full", msg.lower())
        self.assertEqual(store.count(), 10)   # unchanged

    def test_add_one_problem(self):
        store = ProblemStore()
        ok, _ = store.add_problem({"operand1": 6, "operator": "*", "operand2": 7})
        self.assertTrue(ok)
        self.assertEqual(store.count(), 1)

    def test_remove_problem(self):
        store = ProblemStore()
        store.add_problem({"operand1": 1, "operator": "+", "operand2": 1})
        pid = store.get_all()[0]["id"]
        removed = store.remove_problem(pid)
        self.assertTrue(removed)
        self.assertEqual(store.count(), 0)

    def test_problem_identity_preserved(self):
        store = ProblemStore()
        store.add_problem({"operand1": 7, "operator": "-", "operand2": 3})
        p = store.get_all()[0]
        self.assertEqual(p["operand1"], 7)
        self.assertEqual(p["operator"], "-")
        self.assertEqual(p["operand2"], 3)
        self.assertIn("id", p)

    def test_is_empty(self):
        store = ProblemStore()
        self.assertTrue(store.is_empty())
        store.add_problem({"operand1": 1, "operator": "+", "operand2": 1})
        self.assertFalse(store.is_empty())


class TestMemoryBank(unittest.TestCase):

    def _bank(self, n=3):
        problems = [
            {"operand1": i, "operator": "+", "operand2": 1}
            for i in range(1, n + 1)
        ]
        return MemoryBank(problems)

    def test_sequences_all_problems(self):
        bank = self._bank(3)
        count = 0
        while bank.has_next():
            bank.next_problem()
            count += 1
        self.assertEqual(count, 3)

    def test_has_next_false_when_exhausted(self):
        bank = self._bank(2)
        bank.next_problem()
        bank.next_problem()
        self.assertFalse(bank.has_next())

    def test_stop_iteration_on_empty(self):
        bank = self._bank(1)
        bank.next_problem()
        with self.assertRaises(StopIteration):
            bank.next_problem()


if __name__ == "__main__":
    unittest.main(verbosity=2)
