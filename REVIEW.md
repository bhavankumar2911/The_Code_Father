# Pre-PR review

Reviewed: d8121ad6950802ccb53a497712738998cd836d6b
Date: 2026-11-28
Verdict: PASS
Reviewer: fresh subagent

## Findings
- LOW backend/data/fixtures/daily_context.json:102,129-142 only the sales summary was refreshed; the relevance_hint "das sicher vorrätig ist" and the menu items are stale (P4's input, tell P4)
- LOW backend/app/integrations/telegram_bot.py:562-577 photo handler does not catch a malformed /media response (ValueError/KeyError), so the owner gets no reply
- LOW backend/app/integrations/telegram_bot.py:619-635 after a ConnectError the ✅ button is gone and the message does not point to the web app
- LOW backend/app/context_sources/sales.py:391-433 items whose season starts or ends inside the window have partial totals and can be ranked as slow movers or risers (not on the demo date)
- LOW backend/scripts/seed_photos.py creates menu_photos outside app/db.py and writes P1's media table; P1 should agree or move it
- LOW backend/data/synthetic/photos.json "original" paths point to the untracked menu_images/ folder
- LOW backend/scripts/generate_synthetic_sales.py in_season() duplicates menu.py's
