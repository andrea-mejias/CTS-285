# DataMan v2.0 — Flask Application

Modernized math practice tool built from the Module 5 Flask starter, with all
Module 4 business logic (AnswerChecker, MemoryBank, Session, ProblemStore) ported in.

## Files

| File | Responsibility |
|---|---|
| `app.py` | Flask routes — interface coordination only |
| `business_logic.py` | AnswerChecker, MemoryBank, Session (from m4 prototype) |
| `data_store.py` | ProblemStore (10-problem ceiling) + in-memory app state |
| `templates/base.html` | Shared layout / nav |
| `templates/index.html` | Home / menu |
| `templates/checker.html` | Mode 1: Answer Checker |
| `templates/practice.html` | Mode 2: Memory Bank Practice |
| `templates/bank_add.html` | Mode 3: Add Problem |
| `templates/bank_view.html` | Mode 4: View / manage bank |

## Run (Codespaces / local)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m flask --app app run --debug --host=0.0.0.0
```

A fresh terminal needs `source .venv/bin/activate` before anything else.

## Modes

1. **Answer Checker** — enter any arithmetic problem; two attempts before reveal
2. **Memory Bank Practice** — work through saved problems; session score at end
3. **Add Problem** — save problems to the in-memory bank (max 10)
4. **View Bank** — inspect, remove, or clear saved problems

## Design decisions carried from m4

- Two-attempt rule lives in `AnswerChecker` (business_logic.py), never in a route or template
- Three distinguishable outcomes: `correct_first`, `correct_second`, `reveal`
- 10-problem ceiling enforced in `ProblemStore` (data_store.py), not in any route
- Session evidence is written per-attempt, not at session end
- Routes only coordinate: they read results dicts from business logic and pass them to templates
