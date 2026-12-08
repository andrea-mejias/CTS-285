# DataMan v2.0

A math-practice web app built on Flask. Five modes, a two-attempt rule on every
problem, and per-visitor progress with no database or accounts.

| Mode | What it does |
|---|---|
| **1. Answer Checker** | Enter any arithmetic problem; two attempts before the answer is revealed |
| **2. Memory Bank Practice** | Work through your saved problems; score and breakdown at the end (you can end early and keep the partial score) |
| **3. Add Problem** | Save a problem to your Memory Bank (10-problem maximum) |
| **4. View Bank** | Review, remove, or clear saved problems |
| **5. ⚡ Electro Flash** | Timed drill of a full 0–9 table for `+ − × ÷`, two difficulty levels, time recorded |

Problems are typed as `9 + 4`, `7 * 8`, `7 x 8`, `8 ÷ 2` (whole numbers up to 6 digits).
Division is integer (floor) division, as in the m4 design record.

## Quick start

```bash
python3 -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
flask --app app run --debug          # http://127.0.0.1:5000
```

In Codespaces / a container, add `--host=0.0.0.0` (development only).
A fresh terminal needs `source .venv/bin/activate` again.

## Tests

```bash
pytest
```

113 tests: business rules, parsing, the Memory Bank ceiling, and every route
end-to-end (including CSRF, double-submit handling, cookie size and corrupt-state recovery).

## Running in production

```bash
pip install -r requirements.txt
export DATAMAN_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_hex(32))')"
export DATAMAN_COOKIE_SECURE=true    # when served over HTTPS
gunicorn "app:create_app()" --workers 3 --bind 0.0.0.0:8000
```

Put it behind a TLS-terminating reverse proxy (nginx, Caddy, your host's load balancer).
`/healthz` returns `{"status": "ok"}` for health checks.

### Configuration (environment variables)

| Variable | Default | Purpose |
|---|---|---|
| `DATAMAN_SECRET_KEY` | auto-generated into `instance/secret_key` | Signs the session cookie. **Set explicitly** on hosts with a read-only or ephemeral filesystem, and keep it identical across workers/servers |
| `DATAMAN_COOKIE_SECURE` | `false` | `true` adds the `Secure` cookie flag and HSTS header |
| `DATAMAN_DEBUG` | `false` | Only affects `python app.py`. Never enable on a public server |
| `HOST`, `PORT` | `127.0.0.1`, `5000` | Only for `python app.py` |
| `DATAMAN_LOG_LEVEL` | `INFO` | Python logging level |

See `.env.example`.

## How state works

There is no database. Each visitor's Memory Bank, in-progress drills and scores live in
Flask's **signed session cookie** (30-day lifetime). That means:

- every visitor has their own bank and progress (nothing is shared between users);
- any number of gunicorn workers or servers can run the app, because no state is held in server memory;
- progress is tied to the browser, and is lost if the visitor clears cookies or switches browsers;
- the cookie is signed, not encrypted, so it is tamper-proof but readable by the visitor (it holds nothing sensitive).

Worst case (full bank + every mode mid-run) is about 1 KB, far under the 4 KB browser limit; a test guards this.
If you later need accounts or cross-device history, replace the accessors in `data_store.py` with a database —
routes and business logic won't need to change.

## Layout

| File | Responsibility |
|---|---|
| `app.py` | App factory: config, secret key, CSRF protection, security headers, error pages |
| `routes.py` | Routes — coordination only (parse → logic → flash → redirect) |
| `parsing.py` | Text → validated problem / integer. Rejects `5 / 0`, junk, oversized input |
| `business_logic.py` | `compute_answer`, `AnswerChecker`, `ElectroFlash`, `MemoryBank`, `Session` |
| `data_store.py` | `ProblemStore` (10-problem ceiling) + session-backed state accessors |
| `templates/`, `static/css/` | UI. No inline scripts or styles, so a strict Content-Security-Policy applies |
| `tests/` | Unit and route tests |
| `docs/m4-text-only-prototype.md` | Original Module 4 text prototype, for reference |

## Design decisions carried from m4

- The two-attempt rule lives in `AnswerChecker` / `ElectroFlash`, never in a route or template.
- Three distinguishable outcomes: `correct_first`, `correct_second`, `reveal`.
- The 10-problem ceiling is enforced in `ProblemStore`, not in any route.
- Evidence is recorded per attempt, not at session end.
- Routes only coordinate; templates only display.

## Security notes

- CSRF token required on every POST.
- Session cookie: `HttpOnly`, `SameSite=Lax`, optional `Secure`.
- CSP (`script-src 'self'; style-src 'self'`), `X-Frame-Options: DENY`, `nosniff`, `Referrer-Policy`.
- No secret in source; request bodies capped at 16 KB; all numeric input length-limited.
- Forms use Post/Redirect/Get, and each answer form carries its position so double-clicks,
  back-button replays and duplicate tabs are ignored instead of being scored twice.
