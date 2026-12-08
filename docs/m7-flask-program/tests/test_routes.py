import re
from app import create_app


# ---------------------------------------------------------------- basics

def test_every_page_renders(b):
    for path in ["/", "/checker", "/practice", "/bank/add", "/bank", "/electro"]:
        r = b.get(path)
        assert r.status_code == 200, path
        assert "DataMan" in r.get_data(as_text=True)


def test_home_lists_all_modes(b):          # regression: home used to 500
    html = b.page("/")
    for text in ("Answer Checker", "Memory Bank Practice", "Add Problem", "View Bank", "Electro Flash"):
        assert text in html


def test_healthz_and_static(b):
    assert b.get("/healthz").get_json() == {"status": "ok"}
    assert b.get("/static/css/dataman.css").status_code == 200
    assert b.get("/static/css/electro.css").status_code == 200


def test_404_page(b):
    r = b.get("/nope")
    assert r.status_code == 404 and "Not Found" in r.get_data(as_text=True)


def test_405_page(b):
    assert b.get("/checker/submit").status_code == 405


def test_security_headers(b):
    r = b.get("/")
    assert "script-src 'self'" in r.headers["Content-Security-Policy"]
    assert r.headers["X-Content-Type-Options"] == "nosniff"
    assert r.headers["X-Frame-Options"] == "DENY"


def test_no_inline_script_or_style_for_csp(b):
    for path in ["/", "/checker", "/practice", "/bank/add", "/bank", "/electro"]:
        html = b.page(path)
        assert "<script" not in html and "<style" not in html and ' style="' not in html, path


# ---------------------------------------------------------------- CSRF

def test_post_without_csrf_token_rejected(b):
    b.get("/checker")
    r = b.post("/checker/load", {"problem": "1 + 1"}, csrf=False)
    assert r.status_code == 400
    assert b.get("/checker").get_data(as_text=True).count("1 + 1 = ?") == 0


def test_post_with_wrong_csrf_token_rejected(b):
    b.get("/checker")
    r = b.c.post("/checker/load", data={"problem": "1 + 1", "csrf_token": "forged"})
    assert r.status_code == 400


def test_post_with_no_session_rejected(app):
    r = app.test_client().post("/bank/clear", data={"csrf_token": "x"})
    assert r.status_code == 400


# ---------------------------------------------------------------- Answer Checker

def test_checker_first_try(b):
    b.post("/checker/load", {"problem": "9 + 4"})
    assert "9 + 4 = ?" in b.page("/checker")
    html = b.post("/checker/submit", {"answer": "13", "step": b.step("/checker")}).get_data(as_text=True)
    assert "Correct on the first try" in html and "Problem complete" in html


def test_checker_second_try_and_reveal(b):
    b.post("/checker/load", {"problem": "6 * 7"})
    html = b.post("/checker/submit", {"answer": "1", "step": "0"}).get_data(as_text=True)
    assert "Attempts remaining: 1" in html
    html = b.post("/checker/submit", {"answer": "42", "step": "1"}).get_data(as_text=True)
    assert "second try" in html

    b.post("/checker/reset")
    b.post("/checker/load", {"problem": "6 * 7"})
    b.post("/checker/submit", {"answer": "1", "step": "0"})
    html = b.post("/checker/submit", {"answer": "2", "step": "1"}).get_data(as_text=True)
    assert "correct answer was" in html and "42" in html


def test_checker_answer_equal_to_old_sentinel(b):
    b.post("/checker/load", {"problem": "-999999 + 0"})
    b.post("/checker/submit", {"answer": "5", "step": "0"})
    html = b.post("/checker/submit", {"answer": "-999999", "step": "1"}).get_data(as_text=True)
    assert "second try" in html


def test_checker_divide_by_zero_is_a_friendly_error_not_a_500(b):   # regression
    r = b.post("/checker/load", {"problem": "5 / 0"})
    assert r.status_code == 200 and "divide by zero" in r.get_data(as_text=True)
    assert "= ?" not in b.page("/checker")        # nothing loaded


def test_checker_bad_input_messages(b):
    assert "Could not read" in b.post("/checker/load", {"problem": "hello"}).get_data(as_text=True)
    b.post("/checker/load", {"problem": "1 + 1"})
    assert "whole number" in b.post("/checker/submit", {"answer": "1.5", "step": "0"}).get_data(as_text=True)
    assert "whole number" in b.post("/checker/submit", {"answer": "abc", "step": "0"}).get_data(as_text=True)


def test_checker_stale_double_submit_not_scored(b):
    b.post("/checker/load", {"problem": "2 + 2"})
    b.post("/checker/submit", {"answer": "9", "step": "0"})            # wrong, attempt 1
    html = b.post("/checker/submit", {"answer": "9", "step": "0"}).get_data(as_text=True)   # replay
    assert "already handled" in html and "attempt 2 of 2" in html      # still on attempt 2


def test_checker_submit_after_done_is_harmless(b):
    b.post("/checker/load", {"problem": "2 + 2"})
    b.post("/checker/submit", {"answer": "4", "step": "0"})
    assert b.post("/checker/submit", {"answer": "4", "step": "1"}).status_code == 200


def test_checker_submit_with_nothing_loaded(b):
    assert b.post("/checker/submit", {"answer": "1", "step": "0"}).status_code == 200


# ---------------------------------------------------------------- Memory Bank

def add(b, text):
    return b.post("/bank/add", {"problem": text}).get_data(as_text=True)


def test_bank_add_view_remove_clear(b):
    assert "Stored: 6 × 7" in add(b, "6 * 7")
    add(b, "8 / 2")
    html = b.page("/bank")
    assert "6 × 7 = ?" in html and "8 ÷ 2 = ?" in html and "2 / 10" in html
    pid = re.search(r'name="problem_id" value="([^"]+)"', html).group(1)
    assert "Problem removed" in b.post("/bank/remove", {"problem_id": pid}).get_data(as_text=True)
    assert "Problem not found" in b.post("/bank/remove", {"problem_id": "zzz"}).get_data(as_text=True)
    assert "Memory Bank cleared" in b.post("/bank/clear").get_data(as_text=True)
    assert "Bank is empty" in b.page("/bank")


def test_bank_ceiling_enforced_end_to_end(b):
    for i in range(10):
        add(b, f"{i} + 1")
    html = add(b, "99 + 1")
    assert "full" in html.lower() and "10 / 10" in html
    assert b.page("/bank").count("= ?") == 10


def test_bank_add_is_post_redirect_get(b):       # refresh must not double-add
    r = b.post("/bank/add", {"problem": "1 + 1"}, follow=False)
    assert r.status_code == 302
    b.get("/bank/add"); b.get("/bank/add")
    assert "1 / 10" in b.page("/bank")


def test_bank_rejects_divide_by_zero_and_junk(b):
    assert "zero" in add(b, "5 / 0")
    assert "Could not read" in add(b, "x y z")
    assert "0 / 10" in b.page("/bank/add")


def test_each_visitor_has_their_own_bank(app):
    from tests.helpers import Browser
    one, two = Browser(app.test_client()), Browser(app.test_client())
    add(one, "1 + 1")
    assert "1 / 10" in one.page("/bank/add")
    assert "0 / 10" in two.page("/bank/add")


def test_bank_survives_new_requests_via_cookie(b):
    add(b, "3 * 3")
    assert "3 × 3" in b.page("/bank")


# ---------------------------------------------------------------- Practice

def test_practice_requires_problems(b):
    html = b.post("/practice/start").get_data(as_text=True)
    assert "Memory Bank is empty" in html


def test_practice_full_session(b):
    add(b, "2 + 2"); add(b, "3 * 3"); add(b, "9 - 4")
    assert "Problem 1 of 3" in b.post("/practice/start").get_data(as_text=True)

    # 1: right first try
    b.post("/practice/submit", {"answer": "4", "step": b.step("/practice")})
    html = b.post("/practice/next", {"step": b.step("/practice")}).get_data(as_text=True)
    assert "Problem 2 of 3" in html
    # 2: wrong, then right
    b.post("/practice/submit", {"answer": "1", "step": b.step("/practice")})
    b.post("/practice/submit", {"answer": "9", "step": b.step("/practice")})
    b.post("/practice/next", {"step": b.step("/practice")})
    # 3: both wrong -> reveal, then results
    b.post("/practice/submit", {"answer": "0", "step": b.step("/practice")})
    b.post("/practice/submit", {"answer": "0", "step": b.step("/practice")})
    html = b.post("/practice/next", {"step": b.step("/practice")}).get_data(as_text=True)

    assert "Session complete" in html and "2 right out of 3 tried" in html
    assert "Correct (1st try)" in html and "Correct (2nd try)" in html and "Revealed answer" in html
    assert "Begin Practice" in b.post("/practice/reset").get_data(as_text=True)


def test_practice_cannot_skip_an_unanswered_problem(b):
    add(b, "2 + 2"); add(b, "3 * 3")
    b.post("/practice/start")
    html = b.post("/practice/next", {"step": "0:0"}).get_data(as_text=True)
    assert "Problem 1 of 2" in html


def test_practice_submit_after_done_is_harmless(b):   # old code replayed into a RuntimeError
    add(b, "2 + 2")
    b.post("/practice/start")
    b.post("/practice/submit", {"answer": "4", "step": "0:0"})
    r = b.post("/practice/submit", {"answer": "4", "step": "0:1"})
    assert r.status_code == 200


def test_practice_end_early_shows_partial_score(b):
    add(b, "2 + 2"); add(b, "3 * 3")
    b.post("/practice/start")
    b.post("/practice/submit", {"answer": "4", "step": "0:0"})
    b.post("/practice/next", {"step": "0:1"})
    html = b.post("/practice/quit").get_data(as_text=True)
    assert "ended early" in html and "1 right out of 1 tried" in html


def test_practice_end_with_nothing_done_just_resets(b):
    add(b, "2 + 2")
    b.post("/practice/start")
    assert "Begin Practice" in b.post("/practice/quit").get_data(as_text=True)


def test_practice_uses_snapshot_of_bank(b):
    add(b, "2 + 2")
    b.post("/practice/start")
    b.post("/bank/clear")
    html = b.page("/practice")             # bank is now empty, but the run in progress is intact
    assert "Problem 1 of 1" in html and "2 + 2 = ?" in html


# ---------------------------------------------------------------- Electro Flash

def start(b, table=5, op="*", level="1"):
    return b.post("/electro/start", {"table": str(table), "operator": op, "level": level}).get_data(as_text=True)


def test_electro_setup_form_has_all_operators_without_js(b):
    html = b.page("/electro")
    for sym in ("*", "+", "-", "/"):
        assert f'name="operator" value="{sym}"' in html


def test_electro_full_drill(b):
    html = start(b, 3, "*")
    assert "Problem 1 of 10" in html and "3 × 0 = ?" in html
    for i in range(10):
        html = b.post("/electro/submit", {"answer": str(3 * i), "step": f"{i}:0"}).get_data(as_text=True)
    assert "DRILL COMPLETE" in html and "10</span>" in html and "Perfect score" in html
    assert "time taken" in html
    assert "Configure your drill".upper() in b.post("/electro/reset").get_data(as_text=True)


def test_electro_correct_so_far_counts_correct_not_completed(b):   # regression: label lied
    start(b, 3, "*")
    b.post("/electro/submit", {"answer": "99", "step": "0:0"})
    html = b.post("/electro/submit", {"answer": "98", "step": "0:1"}).get_data(as_text=True)   # revealed
    assert "Problem 2 of 10" in html and "0 correct so far" in html


def test_electro_second_try_and_reveal_feedback(b):
    start(b, 2, "+")
    assert "try again" in b.post("/electro/submit", {"answer": "9", "step": "0:0"}).get_data(as_text=True).lower()
    assert "second try" in b.post("/electro/submit", {"answer": "2", "step": "0:1"}).get_data(as_text=True)
    b.post("/electro/submit", {"answer": "0", "step": "1:0"})
    assert "Answer was 3" in b.post("/electro/submit", {"answer": "0", "step": "1:1"}).get_data(as_text=True)


def test_electro_empty_drill_is_friendly_error_not_500(b):          # regression
    html = start(b, 0, "/", "2")
    assert "no problems" in html.lower() and "CONFIGURE YOUR DRILL" in html
    assert b.get("/electro").status_code == 200


def test_electro_validation(b):
    assert "0 to 9" in start(b, 10, "*")
    assert "0 to 9" in b.post("/electro/start", {"table": "abc", "operator": "*"}).get_data(as_text=True)
    assert "valid operation" in start(b, 5, "%")


def test_electro_stale_submit_ignored(b):
    start(b, 3, "*")
    b.post("/electro/submit", {"answer": "0", "step": "0:0"})
    html = b.post("/electro/submit", {"answer": "0", "step": "0:0"}).get_data(as_text=True)   # double-click
    assert "already handled" in html and "Problem 2 of 10" in html and "attempt 1 of 2" in html


def test_electro_non_integer_answer_rejected(b):
    start(b, 3, "*")
    assert "whole number" in b.post("/electro/submit", {"answer": "1.5", "step": "0:0"}).get_data(as_text=True)


def test_electro_elapsed_time_recorded(b, monkeypatch):
    import routes
    t = [1000.0]
    monkeypatch.setattr(routes.time, "time", lambda: t[0])
    start(b, 1, "+")
    t[0] = 1042.4
    for i in range(10):
        html = b.post("/electro/submit", {"answer": str(1 + i), "step": f"{i}:0"}).get_data(as_text=True)
    assert "42s" in html


# ---------------------------------------------------------------- Session robustness

def test_worst_case_session_cookie_fits_in_browser_limit(app):
    """Browsers silently drop cookies > 4096 bytes. Fill every mode to its maximum."""
    from tests.helpers import Browser
    b = Browser(app.test_client())
    for i in range(10):
        add(b, f"-999999 * -99999{i % 10}")
    b.post("/practice/start")
    for i in range(10):
        b.post("/practice/submit", {"answer": "1", "step": f"{i}:0"})
        b.post("/practice/submit", {"answer": "1", "step": f"{i}:1"})
        if i < 9:
            b.post("/practice/next", {"step": f"{i}:2"})
    b.post("/electro/start", {"table": "9", "operator": "*", "level": "1"})
    for i in range(9):
        b.post("/electro/submit", {"answer": "1", "step": f"{i}:0"})
        b.post("/electro/submit", {"answer": "1", "step": f"{i}:1"})
    b.post("/checker/load", {"problem": "999999 * 999999"})
    b.post("/checker/submit", {"answer": "1", "step": "0"})

    r = b.c.get("/")
    cookie = next(h for h in r.headers.getlist("Set-Cookie") if h.startswith("dataman_session"))
    value = cookie.split(";")[0]
    assert len(value) < 3800, f"session cookie is {len(value)} bytes"


def test_corrupt_state_recovers_instead_of_500(app):
    from tests.helpers import Browser
    b = Browser(app.test_client())
    with b.c.session_transaction() as s:
        s["electro"] = {"session": {"table": 99}, "start_time": 1, "elapsed": None, "last_result": None}
        s["practice"] = {"active": True, "problems": "nonsense"}
        s["checker"] = {"checker": {"problem": {"operand1": 1}}}
        s["bank"] = "garbage"
    for path in ["/", "/electro", "/practice", "/checker", "/bank"]:
        assert b.get(path).status_code == 200, path


def test_session_cookie_flags(app):
    r = app.test_client().get("/checker")
    cookie = next(h for h in r.headers.getlist("Set-Cookie") if h.startswith("dataman_session"))
    assert "HttpOnly" in cookie and "SameSite=Lax" in cookie and "Expires=" in cookie   # permanent


def test_secure_cookie_flag_and_hsts_when_enabled():
    app = create_app({"TESTING": True, "SECRET_KEY": "k", "SESSION_COOKIE_SECURE": True})
    r = app.test_client().get("/checker")
    assert "Secure" in next(h for h in r.headers.getlist("Set-Cookie"))
    assert "Strict-Transport-Security" in r.headers


def test_unhandled_exception_renders_500_page(app, monkeypatch):
    import routes
    app.config["PROPAGATE_EXCEPTIONS"] = False
    monkeypatch.setattr(routes, "get_problem_store", lambda: 1 / 0)
    r = app.test_client().get("/")
    assert r.status_code == 500 and "Internal Server Error" in r.get_data(as_text=True)


# ---------------------------------------------------------------- Secret key handling

def test_secret_key_from_env(monkeypatch, tmp_path):
    monkeypatch.setenv("DATAMAN_SECRET_KEY", "from-env")
    assert create_app({"TESTING": True}).config["SECRET_KEY"] == "from-env"


def test_secret_key_generated_once_and_persisted(monkeypatch, tmp_path):
    monkeypatch.delenv("DATAMAN_SECRET_KEY", raising=False)
    import app as appmod
    from flask import Flask
    fake = Flask("x", instance_path=str(tmp_path / "inst"))
    k1 = appmod._load_secret_key(fake)
    k2 = appmod._load_secret_key(fake)
    assert k1 == k2 and len(k1) == 64
    import os, stat
    assert stat.S_IMODE(os.stat(tmp_path / "inst" / "secret_key").st_mode) == 0o600


def test_no_hardcoded_secret_in_source():
    import pathlib
    src = (pathlib.Path(__file__).parent.parent / "app.py").read_text()
    assert "dataman-dev-key" not in src
