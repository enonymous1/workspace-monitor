# Workflows

Every GitHub Actions workflow in this repo, and every action or
reusable workflow they use, with vendor, where to find it, and
typical usage.

## Workflows

| Workflow | File | Trigger | Purpose |
| --- | --- | --- | --- |
| CI | `.github/workflows/ci.yml` | Push to `main`, pull requests | Python 3.11/3.12 matrix: install, ruff check, ruff format check, pytest, freeze check. |
| Deploy to GitHub Pages | `.github/workflows/pages.yml` | Push to `main`, manual dispatch | Freeze the demo dataset to static HTML and deploy it to GitHub Pages through the shared `gh-actions` reusable workflow (split build/deploy jobs). |
| Screenshots | `.github/workflows/screenshots.yml` | After a successful Pages deploy, manual dispatch | Shoot five frozen pages (home, attendance, schedule week/month, users) at desktop/mobile viewports in light/dark, uploaded as a `screenshots` artifact with a manifest. |
| Dependabot | `.github/dependabot.yml` | Monthly schedule | Grouped update PRs for GitHub Actions and pip dependencies — one PR per ecosystem per month. |

## Actions and reusable workflows used

| Action / workflow | Vendor | Link | Typical usage |
| --- | --- | --- | --- |
| `actions/checkout@v7` | GitHub | https://github.com/actions/checkout | Check out the repository onto the runner. First step of the CI job. |
| `actions/setup-python@v7` | GitHub | https://github.com/actions/setup-python | Install a specific Python version (3.11 and 3.12 here) and put it on PATH. |
| `enonymous1/gh-actions/.github/workflows/pages-deploy.yml@v1` | enonymous1 | https://github.com/enonymous1/gh-actions | Reusable Pages build + deploy: separate build and deploy jobs so a failed deploy can be re-run without re-uploading the artifact. This repo passes the Python runtime, install command, freeze build command, and artifact path. |
| `enonymous1/gh-actions/.github/workflows/screenshot.yml@v1` | enonymous1 | https://github.com/enonymous1/gh-actions | Reusable screenshot shoot of a deployed Pages site (desktop/mobile × light/dark, full page), uploaded as an artifact. This repo passes the site URL and the five shots. |

The two reusable workflows run their own pinned actions inside
`gh-actions` (checkout, setup-node, setup-python, configure-pages,
upload-pages-artifact + deploy-pages as a pair, upload-artifact);
those pins are documented and maintained in that repo, and this
repo consumes them through the `@v1` tag.

## Notes

- Pages build and deploy are deliberately separate jobs (inside
  the reusable workflow): uploading and deploying in one job
  intermittently fails with "Found 0 artifact(s)", and re-running
  a combined job can upload a second `github-pages` artifact.
  With the split, a failed deploy job can simply be re-run.
- The calling job in `pages.yml` grants `pages: write` and
  `id-token: write` because a reusable workflow's jobs can only
  use permissions the caller grants.
- Screenshots run on `workflow_run` after the deploy succeeds,
  never in the deploy job itself, so they shoot the live site.
- Dependabot updates are grouped and monthly for both ecosystems.
  It does not cover the vendored AdminLTE/Bootstrap/Leaflet
  assets under `static/vendor/` — those are bumped by hand.
