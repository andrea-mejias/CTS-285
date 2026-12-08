"""
DataMan — input parsing (interface layer).

Turns raw form text into validated values. No scoring or attempt rules here.
"""

from __future__ import annotations
import re

MAX_OPERAND_DIGITS = 6
MAX_ANSWER_DIGITS = 12

OPERATOR_MAP = {
    "+": "+", "-": "-", "*": "*", "x": "*", "X": "*", "×": "*",
    "/": "/", "÷": "/",
}

# ASCII-only digits: int() would otherwise accept things like "٣" or "1_0".
_PROBLEM_RE = re.compile(
    rf"^\s*(-?\d{{1,{MAX_OPERAND_DIGITS}}})\s*([-+*/xX×÷])\s*(-?\d{{1,{MAX_OPERAND_DIGITS}}})\s*$",
    re.ASCII,
)
_INT_RE = re.compile(rf"^\s*(-?\d{{1,{MAX_ANSWER_DIGITS}}})\s*$", re.ASCII)

PROBLEM_FORMAT_HELP = "Use the format 9 + 4 or 7 * 8 (whole numbers up to 6 digits)."


def parse_problem(raw: str) -> tuple[dict | None, str | None]:
    """Return (problem, None) on success or (None, error_message) on failure."""
    match = _PROBLEM_RE.match(raw or "")
    if not match:
        return None, f"Could not read that problem. {PROBLEM_FORMAT_HELP}"

    operand1, symbol, operand2 = match.groups()
    operator = OPERATOR_MAP[symbol]
    problem = {"operand1": int(operand1), "operator": operator, "operand2": int(operand2)}

    if operator == "/" and problem["operand2"] == 0:
        return None, "You can't divide by zero. Try a different problem."
    return problem, None


def parse_int(raw: str) -> int | None:
    """Parse a whole-number answer; None if it isn't one."""
    match = _INT_RE.match(raw or "")
    return int(match.group(1)) if match else None
