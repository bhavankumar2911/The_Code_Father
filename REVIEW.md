# Pre-PR review

Reviewed: 09bd3c0e8bbd240e8be9a6c1921787e350a911cb
Date: 2026-11-28
Verdict: BLOCK
Reviewer: fresh subagent

## Findings
- HIGH backend/app/config.py:26, .env.example:13-14, backend/requirements.txt: image provider switched from Gemini to OpenAI in P1-owned files; CLAUDE.md §2, §3, §5 and §7 still say Gemini. Needs P1 sign-off and a CLAUDE.md update.
- HIGH backend/app/llm/generator.py:175,187: text-only suggestions return image_url="" with image_source="owner_photo", which is not true. meta.publish would send a bare PUBLIC_BASE_URL as the image (a real post fails and is stored as "failed"; DRY_RUN reports success). The schema has no "no image" value, so this needs P1, plus P5/P6 handling.
- HIGH backend/app/llm/prompts.py:18-19: the grounding rule lets captions describe what is visible in owner photos, which goes beyond CLAUDE.md §0 rule 4 (facts only from the DailyContext).
- HIGH backend/tests/test_smoke.py:8-11 (P1's file, not in the diff): the smoke test does not clear ANTHROPIC_API_KEY/OPENAI_API_KEY, so with a filled .env, pytest makes paid live calls and the len == 2 assertion can flake.
- LOW backend/app/llm/generator.py:212: fewer than `count` suggestions from Claude is only logged, not surfaced.
- LOW backend/app/llm/generator.py:33,189,261: "Claude nicht erreichbar" is also used for refusals, invalid output and max_tokens; the failed-revision note says "Fixture" although no fixture is involved.
- LOW backend/app/config.py:26, backend/app/llm/image_gen.py:24: default model gpt-image-2 and the "size every GPT image model accepts" comment are not sourced in the code (both are listed in the installed openai SDK's model list and size docs).
- LOW backend/app/llm/image_gen.py:37: "Nürnberg" is hardcoded in the mood prompt instead of cafe.city.
- LOW backend/app/llm/generator.py:266-267: with regenerate_image=True, a product revision whose photo_id does not match drops the existing image and becomes text-only.
