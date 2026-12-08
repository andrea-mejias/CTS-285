import pytest
from parsing import parse_problem, parse_int
from data_store import ProblemStore


class TestParseProblem:
    @pytest.mark.parametrize("raw,expected", [
        ("9 + 4", (9, "+", 4)), ("7*8", (7, "*", 8)), ("7 x 8", (7, "*", 8)),
        ("7 × 8", (7, "*", 8)), ("8 ÷ 2", (8, "/", 2)), ("  5 - 3  ", (5, "-", 3)),
        ("5-3", (5, "-", 3)), ("-5 - -3", (-5, "-", -3)), ("5 -3", (5, "-", 3)),
    ])
    def test_valid(self, raw, expected):
        p, err = parse_problem(raw)
        assert err is None and (p["operand1"], p["operator"], p["operand2"]) == expected

    @pytest.mark.parametrize("raw", [
        "", "abc", "5 +", "5 5", "5 % 2", "1.5 + 2", "1_0 + 2", "٣ + ٤",
        "1 + 2 + 3", "1234567 + 1", "5 / / 2",
    ])
    def test_invalid(self, raw):
        p, err = parse_problem(raw)
        assert p is None and err

    def test_divide_by_zero_rejected_with_clear_message(self):
        p, err = parse_problem("5 / 0")
        assert p is None and "zero" in err.lower()
        assert parse_problem("0 / 5")[0] is not None


class TestParseInt:
    @pytest.mark.parametrize("raw,expected", [("12", 12), (" -7 ", -7), ("0", 0)])
    def test_valid(self, raw, expected):
        assert parse_int(raw) == expected

    @pytest.mark.parametrize("raw", ["", "1.5", "1e3", "abc", "1_0", "٣", "9" * 13, None])
    def test_invalid(self, raw):
        assert parse_int(raw) is None


class TestProblemStore:
    def full(self, n):
        s = ProblemStore()
        for i in range(n):
            s.add_problem({"operand1": i, "operator": "+", "operand2": 1})
        return s

    def test_ceiling(self):
        s = self.full(10)
        ok, msg = s.add_problem({"operand1": 1, "operator": "+", "operand2": 1})
        assert not ok and "full" in msg.lower() and s.count() == 10 and s.is_full()

    def test_remove_clear(self):
        s = self.full(3)
        pid = s.get_all()[0]["id"]
        assert s.remove_problem(pid) and s.count() == 2
        assert not s.remove_problem("nope")
        s.clear()
        assert s.is_empty()

    def test_ids_unique(self):
        ids = [p["id"] for p in self.full(10).get_all()]
        assert len(set(ids)) == 10

    def test_roundtrip_and_cap_on_load(self):
        s = self.full(5)
        assert ProblemStore(s.to_list()).count() == 5
        assert ProblemStore(self.full(10).to_list() * 2).count() == 10
