# Rename default branch master → main — 2026-11-29

**Project:** home-area-helper (homearea.info)   **Branch/commit:** main @ 9619d9a (PR #29)   **Status:** done

## Summary
Andrew asked to rename `master` to `main` locally and on GitHub to match modern repos. Done
end to end: GitHub, the local clone, the CI/deploy workflows, the docs and the Cloudflare Pages
production branch. The first deploy from `main` went to production, and homearea.info returns 200.

## What changed
- **GitHub:** `gh api -X POST repos/beveradb/home-area-helper/branches/master/rename -f new_name=main`.
  - `main` is the default branch, and GitHub redirects requests for `master`.
  - There were no open PRs to retarget.
  - `gh repo view` briefly still reported `master` (eventual consistency). `gh api repos/... --jq .default_branch` showed `main`.
- **Local clone:** ran `git branch -m master main`, `git fetch -p`, `git branch -u origin/main main` and `git remote set-head origin -a`.
- **PR #29 (squash-merged):**
  - `.github/workflows/ci.yml` and `deploy.yml` now trigger on `main`.
  - The deploy runs `pages deploy ... --branch main`.
  - `CLAUDE.md`, `docs/OPERATIONS.md` and `docs/handoff/2026-11-29-handoff.md` now say `main`.
  - Historical docs (old plan, session notes, `docs/legacy/`) were deliberately left saying `master`.
- **Cloudflare Pages** (project `homearea`, personal account):
  - `production_branch` changed from `master` to `main` via an API PATCH just before merging.
  - Verified that the latest deployment was `production` from `main`, with status success.

## Decisions & rationale
- **Pages production branch changed at merge time:** a deploy whose `--branch` doesn't match
  the Pages production branch becomes a *preview*, which would silently stop production updates.
- **No local CodeRabbit review** (trivial rename), so the PR was opened without
  `@coderabbitai ignore`.

## Learnings / gotchas
- Renaming the git branch alone isn't enough for wrangler `pages deploy --branch X`. The Pages
  project's `production_branch` must match, or deploys go to preview.
- Other clones need `git branch -m master main && git fetch -p && git branch -u origin/main main && git remote set-head origin -a`.

## Open threads & next steps
- Nothing left from the rename. Product work continues from `docs/handoff/2026-11-29-handoff.md`
  and `docs/roadmap/README.md`.

## Related docs
- `docs/sessions/2026-Q4/2026-11-29-static-cloudflare-rebuild.md`
- `docs/OPERATIONS.md` (deploy)
