# Pitch plan: START Nuremberg Hackathon, 28 Nov 2026

The deck is `ppt/index.html`. Open it in a browser: arrow keys or click to move, F for fullscreen.
The dashed boxes are things only the team can fill in. Don't pitch with any box left empty.

## What the jury scores (from the event page)

| # | Criterion | Our slide | What we still need |
|---|---|---|---|
| 1 | Name the business: which real business, which admin job | 2 | the real café's name and the owner's answer to "why did you stop posting?" |
| 2 | Show the thing: run it live. "A rough prototype that runs beats a polished slide." | 5 | a rehearsed click-through on a clean DB |
| 3 | Show how you know it works: real test cases the owner would confirm | 6 | 2–3 owner-confirmed cases (rule, expected answer, who confirmed it) |
| 4 | Say what it saves: evenings, hours or mistakes | 7 | the owner's own numbers: how often they post now, how long a post takes |

Criteria 3 and 4 are where we're weakest: they need answers from the café visit. Don't invent them.
If the visit doesn't happen, say so plainly on the slides.

## Steps before the pitches

1. **Register the project on the event site early.** Pitch order follows the submission list.
2. **Café visit (Team A):** ask why they stopped posting, how long a post takes, how often they post.
   Write the confirmed rules (opening hours, prices, tone) as cases, as in CLAUDE.md §0.7.
3. **Fill in the deck:** slides 2, 6, 7, 9 and 10.
4. **Demo:** run `backend/scripts/reset_demo.sh`, then rehearse the loop on slide 5 twice.
   Decide in advance: real Meta posting or `META_DRY_RUN=true`. Say which one it is in the demo.
5. **Backup:** record a screen capture of one good run in case the network fails.

## Who does what in the pitch

| Part | Slides | Who |
|---|---|---|
| Problem and business | 1–3 | |
| Live demo | 4–5 | |
| Proof and savings | 6–7 | |
| Architecture, scope, close | 8–10 | |

## Still unknown (ask the organisers)

Pitch length, how the criteria are weighted, the prize, exact times. Only the 09:30 door time is fixed.
