"""
DataMan — Flask Application
Routes coordinate between the browser interface, business logic, and data layer.
No business rules live here: all logic is in business_logic.py.
"""

import math
from flask import Flask, render_template, request, redirect, url_for, session

import time
from business_logic import AnswerChecker, MemoryBank, Session, ElectroFlash
from data_store import (
    get_problem_store,
    get_checker_state, reset_checker_state,
    get_practice_state, reset_practice_state,
    get_electro_state, reset_electro_state,
)

app = Flask(__name__)
app.secret_key = "dataman-dev-key"   # required for flash-style state; swap in prod


# ---------------------------------------------------------------------------
# Parsing helpers (interface layer only)
# ---------------------------------------------------------------------------

OPERATOR_MAP = {"+": "+", "-": "-", "*": "*", "x": "*", "×": "*", "/": "/", "÷": "/"}


def _parse_problem(raw: str) -> dict | None:
    tokens = raw.strip().split()
    if len(tokens) != 3:
        return None
    try:
        op1 = int(tokens[0])
        operator = OPERATOR_MAP.get(tokens[1])
        op2 = int(tokens[2])
    except (ValueError, KeyError):
        return None
    if operator is None:
        return None
    return {"operand1": op1, "operator": operator, "operand2": op2}


def _parse_int(raw: str) -> int | None:
    try:
        return int(raw.strip())
    except ValueError:
        return None


def _problem_label(p: dict) -> str:
    return f"{p['operand1']} {p['operator']} {p['operand2']} = ?"


def _correct_answer(p: dict) -> int:
    op1, op2, op = p["operand1"], p["operand2"], p["operator"]
    if op == "+":   return op1 + op2
    if op == "-":   return op1 - op2
    if op == "*":   return op1 * op2
    if op == "/":   return math.floor(op1 / op2)
    raise ValueError(f"Unknown operator: {op}")


# ---------------------------------------------------------------------------
# Home / menu
# ---------------------------------------------------------------------------

@app.route("/")
def index():
    return render_template("index.html")


# ---------------------------------------------------------------------------
# Mode 1: Answer Checker (free-play, one problem at a time)
# ---------------------------------------------------------------------------

@app.route("/checker", methods=["GET"])
def checker():
    state = get_checker_state()
    return render_template("checker.html", state=state, error=None)


@app.route("/checker/load", methods=["POST"])
def checker_load():
    raw = request.form.get("problem", "")
    problem = _parse_problem(raw)
    if problem is None:
        state = get_checker_state()
        return render_template(
            "checker.html", state=state,
            error="Could not parse. Use format: 9 + 4  or  7 * 8"
        )
    state = get_checker_state()
    state["problem"] = problem
    state["attempt_number"] = 0
    state["done"] = False
    state["last_result"] = None
    return redirect(url_for("checker"))


@app.route("/checker/submit", methods=["POST"])
def checker_submit():
    state = get_checker_state()
    if state["problem"] is None or state["done"]:
        return redirect(url_for("checker"))

    raw_ans = request.form.get("answer", "")
    answer = _parse_int(raw_ans)
    if answer is None:
        return render_template(
            "checker.html", state=state,
            error="Please enter a whole number."
        )

    # Reconstruct AnswerChecker at current attempt position
    checker_obj = AnswerChecker()
    checker_obj.load_problem(state["problem"])
    # Fast-forward to the right attempt number by replaying dummy wrong answers
    for _ in range(state["attempt_number"]):
        checker_obj.submit_answer(-999999)   # guaranteed wrong, advances counter

    result = checker_obj.submit_answer(answer)
    state["attempt_number"] = result["attempts_used"]
    state["done"] = checker_obj.is_done()
    state["last_result"] = result
    return redirect(url_for("checker"))


@app.route("/checker/reset", methods=["POST"])
def checker_reset():
    reset_checker_state()
    return redirect(url_for("checker"))


# ---------------------------------------------------------------------------
# Mode 2: Memory Bank Practice
# ---------------------------------------------------------------------------

@app.route("/practice", methods=["GET"])
def practice():
    pstate = get_practice_state()
    store = get_problem_store()
    return render_template("practice.html", pstate=pstate, store=store, error=None)


@app.route("/practice/start", methods=["POST"])
def practice_start():
    store = get_problem_store()
    if store.is_empty():
        pstate = get_practice_state()
        return render_template(
            "practice.html", pstate=pstate, store=store,
            error="Memory Bank is empty. Add problems first."
        )
    reset_practice_state()
    pstate = get_practice_state()
    pstate["problems"] = store.get_all()
    pstate["active"] = True
    return redirect(url_for("practice"))


@app.route("/practice/submit", methods=["POST"])
def practice_submit():
    pstate = get_practice_state()
    if not pstate["active"]:
        return redirect(url_for("practice"))

    problems = pstate["problems"]
    idx = pstate["index"]
    if idx >= len(problems):
        return redirect(url_for("practice"))

    current_problem = problems[idx]
    raw_ans = request.form.get("answer", "")
    answer = _parse_int(raw_ans)
    if answer is None:
        store = get_problem_store()
        return render_template(
            "practice.html", pstate=pstate, store=store,
            error="Please enter a whole number."
        )

    # Reconstruct checker at current attempt position
    checker_obj = AnswerChecker()
    checker_obj.load_problem(current_problem)
    for _ in range(pstate["checker_attempt"]):
        checker_obj.submit_answer(-999999)

    result = checker_obj.submit_answer(answer)
    pstate["checker_attempt"] = result["attempts_used"]
    pstate["last_result"] = result
    pstate["checker_done"] = checker_obj.is_done()

    if checker_obj.is_done():
        # Record this problem's result into session_records
        record = {
            "problem_number": idx + 1,
            "operand1": current_problem["operand1"],
            "operator": current_problem["operator"],
            "operand2": current_problem["operand2"],
            "outcome": result["outcome"],
            "attempts_used": result["attempts_used"],
        }
        pstate["session_records"].append(record)

    return redirect(url_for("practice"))


@app.route("/practice/next", methods=["POST"])
def practice_next():
    pstate = get_practice_state()
    if not pstate["active"]:
        return redirect(url_for("practice"))
    pstate["index"] += 1
    pstate["checker_attempt"] = 0
    pstate["checker_done"] = False
    pstate["last_result"] = None
    return redirect(url_for("practice"))


@app.route("/practice/reset", methods=["POST"])
def practice_reset():
    reset_practice_state()
    return redirect(url_for("practice"))


# ---------------------------------------------------------------------------
# Mode 3: Add Problem to Memory Bank
# ---------------------------------------------------------------------------

@app.route("/bank/add", methods=["GET"])
def bank_add():
    store = get_problem_store()
    return render_template("bank_add.html", store=store, message=None, error=None)


@app.route("/bank/add", methods=["POST"])
def bank_add_submit():
    store = get_problem_store()
    raw = request.form.get("problem", "")
    problem = _parse_problem(raw)
    if problem is None:
        return render_template(
            "bank_add.html", store=store,
            error="Could not parse. Use format: 6 * 7", message=None
        )
    ok, msg = store.add_problem(problem)
    if ok:
        label = _problem_label(problem)
        message = f"Stored: {label}  (Bank now has {store.count()} problem(s))"
        return render_template("bank_add.html", store=store, message=message, error=None)
    else:
        return render_template("bank_add.html", store=store, error=msg, message=None)


# ---------------------------------------------------------------------------
# Mode 4: View / Manage Memory Bank
# ---------------------------------------------------------------------------

@app.route("/bank", methods=["GET"])
def bank_view():
    store = get_problem_store()
    return render_template("bank_view.html", store=store, message=None)


@app.route("/bank/remove", methods=["POST"])
def bank_remove():
    store = get_problem_store()
    problem_id = request.form.get("problem_id", "")
    removed = store.remove_problem(problem_id)
    message = "Problem removed." if removed else "Problem not found."
    return render_template("bank_view.html", store=store, message=message)


@app.route("/bank/clear", methods=["POST"])
def bank_clear():
    store = get_problem_store()
    store.clear()
    return render_template("bank_view.html", store=store, message="Memory Bank cleared.")


# ---------------------------------------------------------------------------
# Mode 5: Electro Flash — timed math-table drill
# ---------------------------------------------------------------------------

VALID_OPERATORS = {"+", "-", "*", "/"}
OPERATOR_DISPLAY = {"+": "+", "-": "−", "*": "×", "/": "÷"}


@app.route("/electro", methods=["GET"])
def electro():
    estate = get_electro_state()
    return render_template("electro.html", estate=estate, error=None)


@app.route("/electro/start", methods=["POST"])
def electro_start():
    table_raw = request.form.get("table", "").strip()
    operator = request.form.get("operator", "").strip()
    level_raw = request.form.get("level", "1").strip()

    # Validate
    try:
        table = int(table_raw)
        assert 0 <= table <= 9
    except (ValueError, AssertionError):
        estate = get_electro_state()
        return render_template("electro.html", estate=estate,
                               error="Table number must be 0 to 9.")

    if operator not in VALID_OPERATORS:
        estate = get_electro_state()
        return render_template("electro.html", estate=estate,
                               error="Choose a valid operation (+, −, ×, ÷).")

    level = 2 if level_raw == "2" else 1

    reset_electro_state()
    estate = get_electro_state()
    estate["session"] = ElectroFlash(table=table, operator=operator, level=level)
    estate["start_time"] = time.time()
    return redirect(url_for("electro"))


@app.route("/electro/submit", methods=["POST"])
def electro_submit():
    estate = get_electro_state()
    ef: ElectroFlash | None = estate["session"]
    if ef is None or ef.is_finished():
        return redirect(url_for("electro"))

    raw_ans = request.form.get("answer", "")
    answer = _parse_int(raw_ans)
    if answer is None:
        return render_template("electro.html", estate=estate,
                               error="Please enter a whole number.")

    result = ef.submit_answer(answer)
    estate["last_result"] = result

    if ef.is_finished():
        estate["elapsed"] = round(time.time() - estate["start_time"])

    return redirect(url_for("electro"))


@app.route("/electro/reset", methods=["POST"])
def electro_reset():
    reset_electro_state()
    return redirect(url_for("electro"))


# ---------------------------------------------------------------------------
# Score helper (used in practice template via context)
# ---------------------------------------------------------------------------

@app.context_processor
def utility_processor():
    def score_from_records(records):
        tried = len(records)
        right = sum(
            1 for r in records
            if r["outcome"] in ("correct_first", "correct_second")
        )
        return {"tried": tried, "right": right}

    def outcome_label(outcome):
        return {
            "correct_first":  "Correct (1st try)",
            "correct_second": "Correct (2nd try)",
            "reveal":         "Revealed answer",
            "wrong":          "Wrong",
        }.get(outcome, outcome)

    def problem_label(p):
        return _problem_label(p)

    return dict(
        score_from_records=score_from_records,
        outcome_label=outcome_label,
        problem_label=problem_label,
        OPERATOR_DISPLAY=OPERATOR_DISPLAY,
    )


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
