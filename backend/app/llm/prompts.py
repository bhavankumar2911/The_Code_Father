"""Prompt templates. Owner: P4 (Team B). P3 helps tune tone in Phase 2.

The grounding rule is the anti-slop rule for generated content: a caption may only
state facts (products, prices, times, events, offers) that appear in the context.

All prompts and all generated text are in English. The context, menu item names and the
owner's voice samples may still be German; the model keeps the names and writes in English.
"""

from datetime import date

from app.schemas import CafeProfile

WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

GROUNDING_RULES = """\
Rules for every text:
- Write in English, short and warm, in the owner's voice from the examples. The examples may be in
  German: copy their tone and style, not their language. Keep menu item and place names as they appear
  in the context (for example "Zimtschnecke", "Gostenhof"). No filler phrases, no superlatives.
- State only facts that are in the context: products, prices, times, dates, events, offers.
  Do not invent discounts, opening hours, ingredients or distances.
- You may describe what is visible in an owner's photo. Do not guess what something is if it is not
  clear.
- If a piece of information is missing, leave it out instead of guessing.
- At most 10 hashtags: local ones, topical ones, and the café's base hashtags.
"""

IMAGE_RULES = """\
Images (accuracy matters: the picture must show what the caption talks about):
- If one of the owner's photos shows the product, use it: image.kind = "owner_photo" and
  image.photo_id = the id of the matching photo. The photo is posted as it is, so the caption must match
  what the photo really shows. Never pick a photo of a different product.
- If the post is about a menu item that has NO photo, use image.kind = "product_ai" and write
  image.product_prompt: a short English description of exactly that item, built only from its menu
  entry (name, description, ingredients, how it is served). Do not add toppings, garnish, brands,
  text or people that the menu entry does not mention.
- image.kind = "mood" only for pure atmosphere without a product (rain on the window, fairy lights,
  old town). Then image.mood_prompt = a short English description that matches today's real context
  (weather, season, event), with no food, drinks, text, logos or recognisable people.
- Use each photo at most once per answer. Prefer a real photo over an AI image whenever one fits.
- image.headline = 2 to 5 words in English that sum up the post. It is not drawn on the picture.
"""


def system_prompt(cafe: CafeProfile) -> str:
    samples = "\n".join(f"- {s}" for s in cafe.voice_samples)
    return (
        f"You write social media posts (Instagram and Facebook) for {cafe.name} in {cafe.city}.\n"
        f"About the café: {cafe.description}\n\n"
        f"This is how the owner sounds (copy the style, not the content):\n{samples}\n\n"
        f"Base hashtags: {' '.join(cafe.base_hashtags)}\n\n"
        f"{GROUNDING_RULES}"
    )


def _day_line(day: date) -> str:
    return f"Today is {WEEKDAYS[day.weekday()]}, {day.strftime('%d %B %Y')}."


def suggestions_prompt(day: date, context_json: str, count: int, photo_ids: list[str]) -> str:
    photos = ", ".join(photo_ids) if photo_ids else "none"
    return (
        f"{_day_line(day)}\n\n"
        f"Context for today (JSON):\n{context_json}\n\n"
        f"The owner's photos (attached above, each preceded by its id): {photos}\n\n"
        f"Create exactly {count} post suggestions with clearly different ideas: "
        "no two suggestions about the same product or occasion.\n"
        "Each suggestion needs:\n"
        "- idea: a short headline for the owner\n"
        "- caption_de: the caption in English, 1 to 3 short sentences, without hashtags\n"
        "- hashtags: at most 10, each starting with #\n"
        "- recommended_time: the best time to post today (HH:MM:SS)\n"
        "- rationale: one sentence on why this post fits today\n"
        "- context_refs: the context entries the post is based on, exactly in the format "
        "'source:title' (source = key in components, title = the entry's title)\n"
        "- image: see the image rules\n\n"
        f"{IMAGE_RULES}"
    )


def revise_prompt(day: date, context_json: str, current_json: str, instruction: str, photo_ids: list[str]) -> str:
    photos = ", ".join(photo_ids) if photo_ids else "none"
    return (
        f"{_day_line(day)}\n\n"
        f"Context for today (JSON):\n{context_json}\n\n"
        f"The owner's photos (attached above, each preceded by its id): {photos}\n\n"
        f"Current suggestion (JSON):\n{current_json}\n\n"
        f"The owner's change request: {instruction}\n\n"
        "Revise the suggestion accordingly and write it in English. Keep everything that should not change. "
        "The change request does not allow invented facts either: anything that is not in the context stays out. "
        "context_refs exactly in the format 'source:title'.\n\n"
        f"{IMAGE_RULES}"
    )


def comment_reply_prompt(comment_text: str, post_caption: str) -> str:
    return (
        f"Post: {post_caption}\n\nComment: {comment_text}\n\n"
        "Write a short, friendly reply on behalf of the café, in English (1 to 2 sentences). "
        "Do not promise anything and do not state facts that are not in the post. "
        "For questions the post does not answer, kindly invite the person to drop by or to send a "
        "direct message."
    )
