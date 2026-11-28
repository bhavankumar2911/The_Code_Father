"use client";

import { useEffect, useState } from "react";
import { getSettings, saveSettings } from "@/lib/api";
import { WEEKDAYS, type Platform, type Settings, type Weekday } from "@/lib/types";

function DayPicker({ value, onChange }: { value: Weekday[]; onChange: (v: Weekday[]) => void }) {
  return (
    <div className="flex gap-1">
      {WEEKDAYS.map((d) => {
        const on = value.includes(d.key);
        return (
          <button
            key={d.key}
            type="button"
            onClick={() => onChange(on ? value.filter((x) => x !== d.key) : [...value, d.key])}
            className={`h-9 w-9 rounded-full border text-sm ${on ? "bg-black text-white" : "bg-white"}`}
          >
            {d.label}
          </button>
        );
      })}
    </div>
  );
}

export function SettingsForm() {
  const [s, setS] = useState<Settings | null>(null);
  const [status, setStatus] = useState<string | null>(null);

  useEffect(() => {
    getSettings().then(setS).catch((e) => setStatus(e.message));
  }, []);

  if (!s) return <p className="p-4">{status ?? "Einstellungen werden geladen…"}</p>;

  async function save(e: React.FormEvent) {
    e.preventDefault();
    if (!s) return;
    try {
      setS(await saveSettings(s));
      setStatus("Gespeichert.");
    } catch (err) {
      setStatus(err instanceof Error ? err.message : "Speichern fehlgeschlagen.");
    }
  }

  const togglePlatform = (p: Platform) =>
    setS({ ...s, platforms: s.platforms.includes(p) ? s.platforms.filter((x) => x !== p) : [...s.platforms, p] });

  return (
    <form onSubmit={save} className="flex max-w-lg flex-col gap-6 p-4">
      <section className="flex flex-col gap-2">
        <h2 className="font-semibold">Vorschläge</h2>
        <label className="text-sm">
          Anzahl Vorschläge pro Tag: {s.suggestion_count}
          <input
            type="range"
            min={1}
            max={5}
            value={s.suggestion_count}
            onChange={(e) => setS({ ...s, suggestion_count: Number(e.target.value) })}
            className="w-full"
          />
        </label>
      </section>

      <section className="flex flex-col gap-2">
        <h2 className="font-semibold">Posten</h2>
        <span className="text-sm">Posting-Tage</span>
        <DayPicker value={s.posting_days} onChange={(posting_days) => setS({ ...s, posting_days })} />
        <label className="text-sm">
          Uhrzeit (leer = Empfehlung pro Vorschlag)
          <input
            type="time"
            value={s.posting_time?.slice(0, 5) ?? ""}
            onChange={(e) => setS({ ...s, posting_time: e.target.value ? `${e.target.value}:00` : null })}
            className="ml-2 rounded border px-2 py-1"
          />
        </label>
        <div className="flex gap-4 text-sm">
          {(["instagram", "facebook"] as Platform[]).map((p) => (
            <label key={p} className="flex items-center gap-1 capitalize">
              <input type="checkbox" checked={s.platforms.includes(p)} onChange={() => togglePlatform(p)} />
              {p}
            </label>
          ))}
        </div>
      </section>

      <section className="flex flex-col gap-2">
        <h2 className="font-semibold">Erinnerung (Telegram)</h2>
        <p className="text-sm text-neutral-600">
          {s.nudge.telegram_chat_id
            ? "Telegram ist verbunden."
            : "Telegram ist noch nicht verbunden. Schick dem Bot /start."}
        </p>
        <label className="flex items-center gap-2 text-sm">
          <input
            type="checkbox"
            checked={s.nudge.enabled}
            onChange={(e) => setS({ ...s, nudge: { ...s.nudge, enabled: e.target.checked } })}
          />
          Erinnerung aktiv
        </label>
        <label className="text-sm">
          Uhrzeit
          <input
            type="time"
            value={s.nudge.time.slice(0, 5)}
            onChange={(e) => setS({ ...s, nudge: { ...s.nudge, time: `${e.target.value}:00` } })}
            className="ml-2 rounded border px-2 py-1"
          />
        </label>
        <span className="text-sm">Tage</span>
        <DayPicker value={s.nudge.days} onChange={(days) => setS({ ...s, nudge: { ...s.nudge, days } })} />
        <label className="text-sm">
          Nachricht
          <textarea
            value={s.nudge.message}
            onChange={(e) => setS({ ...s, nudge: { ...s.nudge, message: e.target.value } })}
            rows={2}
            className="mt-1 w-full rounded border p-2"
          />
        </label>
      </section>

      <button type="submit" className="self-start rounded bg-black px-4 py-2 text-sm text-white">
        Speichern
      </button>
      {status && <p className="text-sm">{status}</p>}
    </form>
  );
}
