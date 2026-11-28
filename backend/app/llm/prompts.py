"""Prompt templates. Owner: P4 (Team B). P3 helps tune tone in Phase 2.

The grounding rule is the anti-slop rule for generated content: a caption may only
state facts (products, prices, times, events, offers) that appear in the context.
"""

from datetime import date

from app.schemas import CafeProfile

WEEKDAYS_DE = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]

GROUNDING_RULES = """\
Regeln für jeden Text:
- Schreibe auf Deutsch, kurz, warm, in der Stimme der Beispiele. Keine Floskeln, keine Superlative.
- Nenne nur Fakten, die im Kontext stehen: Produkte, Preise, Uhrzeiten, Termine, Angebote.
  Erfinde keine Rabatte, keine Öffnungszeiten, keine Zutaten, keine Entfernungen.
- Was auf einem Foto des Inhabers zu sehen ist, darfst du beschreiben. Rate nicht, was es genau ist,
  wenn es nicht eindeutig ist.
- Wenn eine Information fehlt, lass sie weg statt sie zu raten.
- Höchstens 10 Hashtags: lokale, thematische und die Basis-Hashtags des Cafés.
"""

IMAGE_RULES = """\
Bilder:
- Echte Produkte (Kuchen, Getränke, Gerichte) zeigst du nur mit einem Foto des Inhabers:
  image.kind = "owner_photo" und image.photo_id = die id des passenden Fotos.
- image.kind = "mood" nur für Stimmung und Atmosphäre (Regen am Fenster, Lichterketten, Altstadt),
  nie für ein Produkt. Dann image.mood_prompt = kurze englische Bildbeschreibung ohne Essen, Getränke,
  Text, Logos oder erkennbare Personen.
- Jedes Foto höchstens einmal pro Antwort verwenden. Gibt es keine Fotos, nimm "mood".
- image.headline = 2 bis 5 Wörter auf Deutsch für das Poster, nur Fakten aus Kontext oder Caption.
"""


def system_prompt(cafe: CafeProfile) -> str:
    samples = "\n".join(f"- {s}" for s in cafe.voice_samples)
    return (
        f"Du schreibst Social-Media-Posts (Instagram und Facebook) für {cafe.name} in {cafe.city}.\n"
        f"Über das Café: {cafe.description}\n\n"
        f"So klingt der Inhaber (Stil übernehmen, Inhalte nicht kopieren):\n{samples}\n\n"
        f"Basis-Hashtags: {' '.join(cafe.base_hashtags)}\n\n"
        f"{GROUNDING_RULES}"
    )


def _day_line(day: date) -> str:
    return f"Heute ist {WEEKDAYS_DE[day.weekday()]}, {day.strftime('%d.%m.%Y')}."


def suggestions_prompt(day: date, context_json: str, count: int, photo_ids: list[str]) -> str:
    photos = ", ".join(photo_ids) if photo_ids else "keine"
    return (
        f"{_day_line(day)}\n\n"
        f"Kontext für heute (JSON):\n{context_json}\n\n"
        f"Fotos des Inhabers (oben angehängt, id jeweils davor): {photos}\n\n"
        f"Erstelle genau {count} Post-Vorschläge mit klar unterschiedlichen Ideen: "
        "keine zwei Vorschläge zum selben Produkt oder Anlass.\n"
        "Jeder Vorschlag braucht:\n"
        "- idea: kurze Überschrift für den Inhaber\n"
        "- caption_de: die Caption, 1 bis 3 kurze Sätze, ohne Hashtags\n"
        "- hashtags: höchstens 10, jeweils mit #\n"
        "- recommended_time: beste Uhrzeit zum Posten heute (HH:MM:SS)\n"
        "- rationale: ein Satz, warum dieser Post heute passt\n"
        "- context_refs: die Kontext-Einträge, auf denen der Post beruht, exakt im Format "
        "'quelle:titel' (quelle = Schlüssel in components, titel = title des Eintrags)\n"
        "- image: siehe Bildregeln\n\n"
        f"{IMAGE_RULES}"
    )


def revise_prompt(day: date, context_json: str, current_json: str, instruction: str, photo_ids: list[str]) -> str:
    photos = ", ".join(photo_ids) if photo_ids else "keine"
    return (
        f"{_day_line(day)}\n\n"
        f"Kontext für heute (JSON):\n{context_json}\n\n"
        f"Fotos des Inhabers (oben angehängt, id jeweils davor): {photos}\n\n"
        f"Aktueller Vorschlag (JSON):\n{current_json}\n\n"
        f"Änderungswunsch des Inhabers: {instruction}\n\n"
        "Überarbeite den Vorschlag entsprechend. Behalte alles bei, was nicht geändert werden soll. "
        "Auch der Änderungswunsch erlaubt keine erfundenen Fakten: Was nicht im Kontext steht, lässt du weg. "
        "context_refs exakt im Format 'quelle:titel'.\n\n"
        f"{IMAGE_RULES}"
    )


def comment_reply_prompt(comment_text: str, post_caption: str) -> str:
    return (
        f"Post: {post_caption}\n\nKommentar: {comment_text}\n\n"
        "Schreibe eine kurze, freundliche Antwort im Namen des Cafés (1 bis 2 Sätze). "
        "Versprich nichts und nenne keine Fakten, die nicht im Post stehen. "
        "Bei Fragen, die der Post nicht beantwortet, lade freundlich zum Vorbeikommen oder zu einer "
        "Direktnachricht ein."
    )
