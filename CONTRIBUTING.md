# Contributing

Thanks for looking at workspace-monitor. It is a Flask + Jinja2
dashboard (SQLite, AdminLTE 4 shell) with a static GitHub Pages
freeze of the fictional demo dataset.

## Local setup

PowerShell (Windows), one command per line:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[test]"
python scripts/seed_demo.py
python run_app.py
```

The server prefers port 5000 (override with
`WORKSPACE_MONITOR_PORT`); if it is taken, the next free port is
used and the actual URL is logged.

Demo login: `admin@example.com` / `Demo1234!` (fictional data
only — never seed demo data in production).

## Gates

Run the full gate before opening a pull request:

```powershell
pip install ruff==0.8.4
ruff check workspace_monitor tests scripts tools run_app.py
ruff format --check workspace_monitor tests scripts tools run_app.py
python -m pytest -q
python scripts/freeze.py --out freeze-site
```

CI runs the same gates on Python 3.11 and 3.12.

## Conventions

- One blueprint per feature under `workspace_monitor/routes/`;
  templates under `workspace_monitor/templates/`; the shell is
  vendored AdminLTE/Bootstrap (no CDN for the shell).
- Theme: Light/Dark/Auto plus five palettes. Palette tokens live
  in `workspace_monitor/static/style.css` and are mapped onto
  Bootstrap/AdminLTE variables there; contrast is computed in
  `tests/test_theme.py`.
- The frozen Pages demo must keep working: forms are inert there
  except the explicitly simulated ones, and every page renders
  once per role. If you change a page, check the freeze output.
- American spelling ("Color") in user-facing strings, comments,
  and docs. Changelog history entries keep their original
  wording.
- Version lives in three places and they move together:
  `workspace_monitor/__init__.py`, `pyproject.toml`, and the
  literal in `tests/test_version.py`, plus a CHANGELOG header.
- Workflows and actions are documented in
  [docs/workflows.md](docs/workflows.md); update it in the same
  change as any workflow edit.

## Security

Report vulnerabilities privately — see [SECURITY.md](SECURITY.md).
The documented demo credentials are not a finding.
