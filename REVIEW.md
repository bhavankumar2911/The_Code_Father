# Pre-PR review

Reviewed: c4a7973075259d2fd510008b183988ba32c4b550
Date: 2026-11-28
Verdict: PASS
Reviewer: fresh subagent

## Findings
- LOW CLAUDE.md:584 "a key-shaped string in any tracked file fails Basic CI" overstates the check: tools/basic-ci.mjs only knows Anthropic, old-style OpenAI, GitHub, AWS and private-key patterns. A Telegram, Meta or Google key outside the folders checks/all.mjs scans would pass.
- LOW backend/tests/test_offline.py:29 `getattr(cfg, name.lower(), "")` passes when the field does not exist (GEMINI_API_KEY has no Config field), so a renamed key field would not be caught.
- LOW backend/tests/test_offline.py:17 never reaches the patched socket.connect, because create_connection hits the patched getaddrinfo first. Only half of the guard is tested.
- LOW backend/tests/conftest.py:48-62 does not patch connect_ex or UDP sendto, and on Windows an async connection to a literal IP bypasses it. Hostnames are still blocked. CI runs on ubuntu.
- LOW frontend/README.md:7 and checks/all.mjs:77 still mention .env.local.example, which is not in the repo.
- LOW CLAUDE.md:543 `grep NEXT_PUBLIC .env.example > frontend/.env.local` works in Git Bash only, not PowerShell.
- LOW .github/workflows: pipeline.yml tests GitHub's merge preview on Node 22, basic-ci.yml tests the PR head on Node 20, so the two green checks do not describe the same tree.
- LOW .github/workflows/pipeline.yml:14-16 cancel-in-progress is true (the kit has false); two quick pushes to main cancel the first run.

Not verified by the reviewer: the backend tests under the new fixture (no venv on the reviewer's side). The author ran them: 58 passed. The workflows themselves have never run on GitHub; this PR is their first run.
