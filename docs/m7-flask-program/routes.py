"""
DataMan — routes.

Routes only coordinate: parse input, call business logic / data layer, flash a
message, redirect (Post/Redirect/Get), or render a template. No rules live here.
"""

from __future__ import annotations
import time

from flask import Blueprint, flash, redirect, render_template, request, url_for

from business_logic import AnswerChecker, ElectroFlash, OPERATORS
from data_store import (
    get_problem_store, save_problem_store,
    get_checker_state, save_checker_state, reset_checker_state,
    get_practice_state, save_practice_state, reset_practice_state,
    get_electro_state, save_electro_state, reset_electro_state,
)
from parsing import parse_int, parse_problem

bp = Blueprint("main", __name__)

OPERATOR_DISPLAY = {"+": "+", "-": "−", "*": "×", "/": "÷"}
SUCCESS_OUTCOMES = ("correct_first", "correct_second")


def _slim(result: dict) -> dict:
    """Keep only what templates show — keeps the session cookie small."""
    return {
        "outcome": result["outcome"],
        "attempts_used": result["attempts_used"],
        "attempts_remaining": result.get("attempts_remaining", 0),
        "correct_answer": result["correct_answer"],
    }


def _stale(expected: str):
    """
    Guard against double-clicks, back-button and duplicate-tab resubmits: the form
    carries the position it was rendered at, and a mismatch is ignored, not scored.
    """
    if request.form.get("step", "") != expected:
        flash("That answer was already handled — here is where you are now.", "info")
        return True
    return False


# ---------------------------------------------------------------------------
# Template helpers
# ---------------------------------------------------------------------------

@bp.app_context_processor
def _helpers():
    def score_from_records(records):
        return {
            "tried": len(records),
            "right": sum(1 for r in records if r["outcome"] in SUCCESS_OUTCOMES),
        }

    def outcome_label(outcome):
        return {
            "correct_first":  "Correct (1st try)",
            "correct_second": "Correct (2nd try)",
            "reveal":         "Revealed answer",
            "wrong":          "Wrong",
        }.get(outcome, outcome)

    def problem_text(p):
        return f"{p['operand1']} {OPERATOR_DISPLAY[p['operator']]} {p['operand2']}"

    return dict(
        score_from_records=score_from_records,
        outcome_label=outcome_label,
        problem_text=problem_text,
        OPERATOR_DISPLAY=OPERATOR_DISPLAY,
    )


# ---------------------------------------------------------------------------
# Home / health
# ---------------------------------------------------------------------------

@bp.get("/")
def index():
    store = get_problem_store()
    return render_template("index.html", bank_count=store.count(), bank_max=store.MAX_PROBLEMS)


@bp.get("/healthz")
def healthz():
    return {"status": "ok"}


# ---------------------------------------------------------------------------
# Mode 1: Answer Checker (free-play, one problem at a time)
# ---------------------------------------------------------------------------

@bp.get("/checker")
def checker():
    state = get_checker_state()
    c = state["checker"]
    return render_template(
        "checker.html",
        problem=c.problem if c else None,
        attempts_used=c.attempts_used if c else 0,
        done=c.is_done() if c else False,
        result=state["last_result"],
    )


@bp.post("/checker/load")
def checker_load():
    problem, error = parse_problem(request.form.get("problem", ""))
    if error:
        flash(error, "error")
        return redirect(url_for("main.checker"))
    c = AnswerChecker()
    c.load_problem(problem)
    save_checker_state({"checker": c, "last_result": None})
    return redirect(url_for("main.checker"))


@bp.post("/checker/submit")
def checker_submit():
    state = get_checker_state()
    c = state["checker"]
    if c is None or c.is_done():
        return redirect(url_for("main.checker"))
    if _stale(str(c.attempts_used)):
        return redirect(url_for("main.checker"))

    answer = parse_int(request.form.get("answer", ""))
    if answer is None:
        flash("Please enter a whole number.", "error")
        return redirect(url_for("main.checker"))

    result = c.submit_answer(answer)
    save_checker_state({"checker": c, "last_result": _slim(result)})
    return redirect(url_for("main.checker"))


@bp.post("/checker/reset")
def checker_reset():
    reset_checker_state()
    return redirect(url_for("main.checker"))


# ---------------------------------------------------------------------------
# Mode 2: Memory Bank Practice
# ---------------------------------------------------------------------------

def _new_checker_for(problem: dict) -> AnswerChecker:
    c = AnswerChecker()
    c.load_problem(problem)
    return c


@bp.get("/practice")
def practice():
    pstate = get_practice_state()
    store = get_problem_store()
    current = None
    if pstate["active"] and pstate["index"] < len(pstate["problems"]):
        current = pstate["problems"][pstate["index"]]
    c = pstate["checker"]
    return render_template(
        "practice.html",
        pstate=pstate, store=store, current=current,
        total=len(pstate["problems"]),
        attempts_used=c.attempts_used if c else 0,
        checker_done=c.is_done() if c else False,
        finished=pstate["active"] and current is None,
    )


@bp.post("/practice/start")
def practice_start():
    store = get_problem_store()
    if store.is_empty():
        flash("Memory Bank is empty. Add problems first.", "error")
        return redirect(url_for("main.practice"))
    problems = [
        {k: p[k] for k in ("operand1", "operator", "operand2")} for p in store.get_all()
    ]
    pstate = {
        "active": True, "problems": problems, "index": 0,
        "checker": _new_checker_for(problems[0]),
        "last_result": None, "records": [], "ended_early": False,
    }
    save_practice_state(pstate)
    return redirect(url_for("main.practice"))


@bp.post("/practice/submit")
def practice_submit():
    pstate = get_practice_state()
    c = pstate["checker"]
    if not pstate["active"] or c is None or c.is_done():
        return redirect(url_for("main.practice"))
    if _stale(f"{pstate['index']}:{c.attempts_used}"):
        return redirect(url_for("main.practice"))

    answer = parse_int(request.form.get("answer", ""))
    if answer is None:
        flash("Please enter a whole number.", "error")
        return redirect(url_for("main.practice"))

    result = c.submit_answer(answer)
    pstate["last_result"] = _slim(result)
    if c.is_done():
        problem = pstate["problems"][pstate["index"]]
        pstate["records"].append({
            "problem_number": pstate["index"] + 1,
            **problem,
            "outcome": result["outcome"],
            "attempts_used": result["attempts_used"],
        })
    save_practice_state(pstate)
    return redirect(url_for("main.practice"))


@bp.post("/practice/next")
def practice_next():
    pstate = get_practice_state()
    c = pstate["checker"]
    # Only advance once the current problem is finished (can't skip unscored).
    if not pstate["active"] or c is None or not c.is_done():
        return redirect(url_for("main.practice"))
    if _stale(f"{pstate['index']}:{c.attempts_used}"):
        return redirect(url_for("main.practice"))

    pstate["index"] += 1
    pstate["last_result"] = None
    pstate["checker"] = (
        _new_checker_for(pstate["problems"][pstate["index"]])
        if pstate["index"] < len(pstate["problems"]) else None
    )
    save_practice_state(pstate)
    return redirect(url_for("main.practice"))


@bp.post("/practice/quit")
def practice_quit():
    """End early: show the partial score if anything was finished, else just reset."""
    pstate = get_practice_state()
    if pstate["active"] and pstate["records"]:
        pstate.update(index=len(pstate["problems"]), checker=None,
                      last_result=None, ended_early=True)
        save_practice_state(pstate)
    else:
        reset_practice_state()
    return redirect(url_for("main.practice"))


@bp.post("/practice/reset")
def practice_reset():
    reset_practice_state()
    return redirect(url_for("main.practice"))


# ---------------------------------------------------------------------------
# Mode 3: Add Problem to Memory Bank
# ---------------------------------------------------------------------------

@bp.get("/bank/add")
def bank_add():
    return render_template("bank_add.html", store=get_problem_store())


@bp.post("/bank/add")
def bank_add_submit():
    problem, error = parse_problem(request.form.get("problem", ""))
    if error:
        flash(error, "error")
        return redirect(url_for("main.bank_add"))

    store = get_problem_store()
    ok, msg = store.add_problem(problem)         # the store enforces the 10-problem ceiling
    if ok:
        save_problem_store(store)
        text = f"{problem['operand1']} {OPERATOR_DISPLAY[problem['operator']]} {problem['operand2']}"
        flash(f"Stored: {text}  (Bank now has {store.count()} problem(s))", "success")
    else:
        flash(msg, "error")
    return redirect(url_for("main.bank_add"))


# ---------------------------------------------------------------------------
# Mode 4: View / Manage Memory Bank
# ---------------------------------------------------------------------------

@bp.get("/bank")
def bank_view():
    return render_template("bank_view.html", store=get_problem_store())


@bp.post("/bank/remove")
def bank_remove():
    store = get_problem_store()
    removed = store.remove_problem(request.form.get("problem_id", ""))
    if removed:
        save_problem_store(store)
    flash("Problem removed." if removed else "Problem not found.", "info")
    return redirect(url_for("main.bank_view"))


@bp.post("/bank/clear")
def bank_clear():
    store = get_problem_store()
    store.clear()
    save_problem_store(store)
    flash("Memory Bank cleared.", "info")
    return redirect(url_for("main.bank_view"))


# ---------------------------------------------------------------------------
# Mode 5: Electro Flash — timed math-table drill
# ---------------------------------------------------------------------------

@bp.get("/electro")
def electro():
    estate = get_electro_state()
    ef = estate["session"]
    ctx = dict(estate=estate, ef=ef, finished=bool(ef and ef.is_finished()))
    if ef and not ef.is_finished():
        total = ef.total_problems()
        ctx.update(
            prob=ef.current_problem(),
            done_count=ef.current_index(),
            total=total,
            correct_so_far=ef.get_score()["right"],
            attempts_used=ef.attempts_on_current(),
        )
    elif ef:
        ctx.update(score=ef.get_score(), elapsed=estate["elapsed"] or 0)
    return render_template("electro.html", **ctx)


@bp.post("/electro/start")
def electro_start():
    table = parse_int(request.form.get("table", ""))
    operator = request.form.get("operator", "").strip()
    level = 2 if request.form.get("level") == "2" else 1

    if table is None or not 0 <= table <= 9:
        flash("Table number must be 0 to 9.", "error")
        return redirect(url_for("main.electro"))
    if operator not in OPERATORS:
        flash("Choose a valid operation (+, −, ×, ÷).", "error")
        return redirect(url_for("main.electro"))
    try:
        ef = ElectroFlash(table=table, operator=operator, level=level)
    except ValueError as exc:
        flash(str(exc), "error")
        return redirect(url_for("main.electro"))

    save_electro_state({"session": ef, "start_time": time.time(),
                        "elapsed": None, "last_result": None})
    return redirect(url_for("main.electro"))


@bp.post("/electro/submit")
def electro_submit():
    estate = get_electro_state()
    ef = estate["session"]
    if ef is None or ef.is_finished():
        return redirect(url_for("main.electro"))
    if _stale(f"{ef.current_index()}:{ef.attempts_on_current()}"):
        return redirect(url_for("main.electro"))

    answer = parse_int(request.form.get("answer", ""))
    if answer is None:
        flash("Please enter a whole number.", "error")
        return redirect(url_for("main.electro"))

    estate["last_result"] = _slim(ef.submit_answer(answer))
    if ef.is_finished():
        estate["elapsed"] = max(0, round(time.time() - (estate["start_time"] or time.time())))
    save_electro_state(estate)
    return redirect(url_for("main.electro"))


@bp.post("/electro/reset")
def electro_reset():
    reset_electro_state()
    return redirect(url_for("main.electro"))
