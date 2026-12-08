import pytest
from business_logic import AnswerChecker, ElectroFlash, MemoryBank, Session, compute_answer


def P(a, op, b):
    return {"operand1": a, "operator": op, "operand2": b}


class TestCompute:
    @pytest.mark.parametrize("p,expected", [
        (P(9, "+", 4), 13), (P(3, "-", 7), -4), (P(6, "*", 7), 42),
        (P(7, "/", 2), 3), (P(-7, "/", 2), -4), (P(0, "/", 5), 0),
    ])
    def test_values(self, p, expected):
        assert compute_answer(p) == expected

    def test_division_by_zero(self):
        with pytest.raises(ValueError):
            compute_answer(P(1, "/", 0))

    def test_unknown_operator(self):
        with pytest.raises(ValueError):
            compute_answer(P(1, "%", 2))

    def test_large_division_is_exact(self):
        assert compute_answer(P(999999999999999999, "/", 3)) == 333333333333333333


class TestAnswerChecker:
    def make(self, p=None):
        c = AnswerChecker()
        c.load_problem(p or P(9, "+", 4))
        return c

    def test_correct_first(self):
        r = self.make().submit_answer(13)
        assert r["outcome"] == "correct_first" and r["attempts_remaining"] == 1

    def test_correct_second(self):
        c = self.make()
        assert c.submit_answer(1)["outcome"] == "wrong"
        assert c.submit_answer(13)["outcome"] == "correct_second"
        assert c.is_done()

    def test_reveal_after_two_wrong(self):
        c = self.make()
        c.submit_answer(1)
        r = c.submit_answer(2)
        assert r["outcome"] == "reveal" and r["correct_answer"] == 13 and c.is_done()

    def test_no_third_attempt(self):
        c = self.make()
        c.submit_answer(1)
        c.submit_answer(2)
        with pytest.raises(RuntimeError):
            c.submit_answer(13)

    def test_roundtrip_mid_problem(self):
        c = self.make()
        c.submit_answer(1)
        c2 = AnswerChecker.from_dict(c.to_dict())
        assert c2.attempts_used == 1 and not c2.is_done()
        assert c2.submit_answer(13)["outcome"] == "correct_second"

    def test_roundtrip_even_when_answer_equals_old_sentinel(self):
        # the old replay-hack used -999999 as a 'guaranteed wrong' answer
        c = self.make(P(-999999, "+", 0))
        c.submit_answer(5)
        c2 = AnswerChecker.from_dict(c.to_dict())
        assert c2.submit_answer(-999999)["outcome"] == "correct_second"

    def test_from_dict_rejects_garbage(self):
        with pytest.raises((ValueError, KeyError, TypeError)):
            AnswerChecker.from_dict({"problem": P(1, "%", 1), "attempt_number": 0,
                                     "done": False, "outcome": None})
        with pytest.raises(ValueError):
            AnswerChecker.from_dict({"problem": P(1, "+", 1), "attempt_number": 7,
                                     "done": False, "outcome": None})


class TestElectroFlash:
    def test_times_table_level1(self):
        ef = ElectroFlash(5, "*", 1)
        assert ef.total_problems() == 10
        assert ef.current_problem() == P(5, "*", 0)

    def test_level2_swaps_operands(self):
        assert ElectroFlash(5, "*", 2).current_problem() == P(0, "*", 5)

    def test_division_skips_zero_divisor(self):
        ef = ElectroFlash(6, "/", 2)       # other / 6, 0 allowed as dividend
        assert ef.total_problems() == 10
        ef = ElectroFlash(6, "/", 1)       # 6 / other, 0 skipped
        assert ef.total_problems() == 9

    def test_subtraction_never_negative(self):
        ef = ElectroFlash(3, "-", 1)
        probs = []
        while not ef.is_finished():
            p = ef.current_problem()
            probs.append(p)
            ef.submit_answer(compute_answer(p))
        assert all(p["operand1"] >= p["operand2"] for p in probs)

    def test_empty_table_rejected_not_crashing(self):
        with pytest.raises(ValueError):
            ElectroFlash(0, "/", 2)        # x / 0 for every x

    @pytest.mark.parametrize("args", [(10, "*", 1), (-1, "*", 1), (5, "%", 1), (5, "*", 3)])
    def test_bad_args(self, args):
        with pytest.raises(ValueError):
            ElectroFlash(*args)

    def test_full_run_and_score(self):
        ef = ElectroFlash(2, "+", 1)
        ef.submit_answer(2)                # 2+0 first try
        ef.submit_answer(0)
        ef.submit_answer(3)                # 2+1 second try
        ef.submit_answer(0)
        ef.submit_answer(0)                # 2+2 revealed
        while not ef.is_finished():
            ef.submit_answer(compute_answer(ef.current_problem()))
        s = ef.get_score()
        assert s["tried"] == 10 and s["right"] == 9
        assert [r["outcome"] for r in s["records"][:3]] == ["correct_first", "correct_second", "reveal"]

    def test_roundtrip(self):
        ef = ElectroFlash(4, "*", 1)
        ef.submit_answer(0)
        ef.submit_answer(99)
        ef2 = ElectroFlash.from_dict(ef.to_dict())
        assert ef2.current_index() == 1 and ef2.attempts_on_current() == 1
        assert ef2.get_score()["right"] == 1


class TestMemoryBankAndSession:
    def test_sequence(self):
        mb = MemoryBank([P(1, "+", 1), P(2, "+", 2)])
        assert mb.next_problem()["operand1"] == 1 and mb.has_next()
        mb.next_problem()
        assert not mb.has_next()
        with pytest.raises(StopIteration):
            mb.next_problem()

    def test_session_score(self):
        s = Session()
        c = AnswerChecker()
        for answer in (4, 9):              # first right, then reveal
            p = P(2, "+", 2)
            s.start_problem(p)
            c.load_problem(p)
            while not c.is_done():
                s.record_attempt(c.submit_answer(answer))
            s.finish_problem()
        assert s.get_score()["right"] == 1 and s.get_score()["tried"] == 2
