# Pre-PR review

Reviewed: bf9bad327665d9a688a421f067fe0aeb3f9d5654
Date: 2026-11-28
Verdict: PASS
Reviewer: fresh subagent

## Findings
First round (fixed before this review, commit bf9bad327665d9a688a421f067fe0aeb3f9d5654): HIGH the access token could reach logs through httpx request logging, HIGH a second reply could be sent while one was in flight. Both were fixed and covered by tests.

- LOW backend/app/integrations/meta.py:73 the token travels in the URL for GET calls, guarded only by keeping the httpx log level at WARNING (tested in a fresh process). An Authorization header would keep it out of URLs entirely.
- LOW backend/app/integrations/meta.py:166-173 a Graph comment without id raises KeyError and a bad timestamp raises ValueError, not MetaError, so GET /comments could return a 500 instead of skipping that post.
- LOW backend/app/routers/comments.py:299-306 if the Graph reply succeeds but saving it then fails, the reply is sent but not recorded, so a retry could send a duplicate. The window is tiny.
- LOW backend/app/routers/comments.py:269-275 GET /comments drafts replies one by one inside the request, which is slow with many new comments.
- LOW backend/tests/test_meta_comments.py no test for a concurrent reply returning 409 through the in-flight guard, and none for retrying a draft that failed earlier.
- LOW backend/tests/test_meta_comments.py:542-546 test_error_texts_do_not_contain_the_token repeats an assertion from test_meta_error_on_reply_is_a_502.

Not verified by the reviewer: it did not run the tests. The author ran them: 74 passed, and node checks/all.mjs passed.
