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
