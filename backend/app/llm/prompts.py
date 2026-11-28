"""Prompt templates. Owner: P4 (Team B). P3 helps tune tone in Phase 2.

The grounding rule is the anti-slop rule for generated content: a caption may only
state facts (products, prices, times, events, offers) that appear in the context.
"""

from app.schemas import CafeProfile

GROUNDING_RULES = """\
Regeln für jeden Text:
- Schreibe auf Deutsch, kurz, warm, in der Stimme der Beispiele. Keine Floskeln, keine Superlative.
- Nenne nur Fakten, die im Kontext stehen: Produkte, Preise, Uhrzeiten, Termine, Angebote.
  Erfinde keine Rabatte, keine Öffnungszeiten, keine Zutaten, keine Entfernungen.
- Wenn eine Information fehlt, lass sie weg statt sie zu raten.
- Höchstens 10 Hashtags: lokale, thematische und die Basis-Hashtags des Cafés.
"""


def system_prompt(cafe: CafeProfile) -> str:
    samples = "\n".join(f"- {s}" for s in cafe.voice_samples)
    return (
        f"Du schreibst Social-Media-Posts für {cafe.name} in {cafe.city}.\n"
        f"Über das Café: {cafe.description}\n\n"
        f"So klingt der Inhaber (Stil übernehmen, Inhalte nicht kopieren):\n{samples}\n\n"
        f"Basis-Hashtags: {' '.join(cafe.base_hashtags)}\n\n"
        f"{GROUNDING_RULES}"
    )


def suggestions_prompt(context_json: str, count: int, photo_notes: str) -> str:
    return (
        f"Kontext für heute (JSON):\n{context_json}\n\n"
        f"Fotos des Inhabers:\n{photo_notes or 'keine'}\n\n"
        f"Erstelle {count} Post-Vorschläge mit klar unterschiedlichen Ideen. "
        "Jeder Vorschlag braucht: idea, caption_de, hashtags, recommended_time, "
        "rationale (warum heute) und context_refs im Format 'quelle:titel'."
    )


def revise_prompt(current_json: str, instruction: str) -> str:
    return (
        f"Aktueller Vorschlag (JSON):\n{current_json}\n\n"
        f"Änderungswunsch des Inhabers: {instruction}\n\n"
        "Überarbeite den Vorschlag entsprechend. Behalte alles bei, was nicht geändert werden soll."
    )


def comment_reply_prompt(comment_text: str, post_caption: str) -> str:
    return (
        f"Post: {post_caption}\n\nKommentar: {comment_text}\n\n"
        "Schreibe eine kurze, freundliche Antwort im Namen des Cafés."
    )
