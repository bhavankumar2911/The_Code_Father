"use client";

import { useEffect, useState } from "react";
import { getSettings, saveSettings, sendTestNudge } from "@/lib/api";
import { DEFAULT_INTERVAL_HOURS, DEFAULT_TIMES_PER_DAY, WEEKDAYS, type Platform, type Settings, type Weekday } from "@/lib/types";

function Card({ icon, title, children }: { icon: string; title: string; children: React.ReactNode }) {
  return (
    <section className="animate-fade-up flex flex-col gap-3.5 rounded-[1.75rem] bg-white p-4 shadow-[0_0_0_1px_#eadfcc,0_10px_24px_-16px_rgba(59,42,32,0.5)]">
      <h2 className="flex items-center gap-2 font-display text-lg font-semibold">
        <span className="flex h-8 w-8 items-center justify-center rounded-full bg-sand text-base">{icon}</span>
        {title}
      </h2>
      {children}
    </section>
  );
}

function DayPicker({ value, onChange }: { value: Weekday[]; onChange: (v: Weekday[]) => void }) {
  return (
    <div className="flex justify-between gap-1.5">
      {WEEKDAYS.map((d) => {
        const on = value.includes(d.key);
        return (
          <button
            key={d.key}
            type="button"
            aria-pressed={on}
            onClick={() => onChange(on ? value.filter((x) => x !== d.key) : [...value, d.key])}
            className={`h-11 flex-1 rounded-2xl text-[11px] font-bold transition active:scale-90 ${
              on ? "bg-espresso text-cream" : "bg-cream text-mocha ring-1 ring-sand"
            }`}
          >
            {d.label}
          </button>
        );
      })}
    </div>
  );
}

function Toggle({ checked, onChange, label }: { checked: boolean; onChange: (v: boolean) => void; label: string }) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      onClick={() => onChange(!checked)}
      className="flex items-center justify-between text-sm font-semibold"
    >
      {label}
      <span className={`flex h-8 w-14 items-center rounded-full p-1 transition-colors ${checked ? "bg-sage" : "bg-sand"}`}>
        <span className={`h-6 w-6 rounded-full bg-white shadow transition-transform ${checked ? "translate-x-6" : ""}`} />
      </span>
    </button>
  );
}

/** The times a day's reminders go out: the first at `start` (HH:MM), then every `hours`. Anything past midnight is dropped. */
function reminderTimes(start: string, count: number, hours: number): string[] {
  const [h, m] = start.split(":").map(Number);
  const times: string[] = [];
  for (let k = 0; k < count; k++) {
    const total = h * 60 + m + k * hours * 60;
    if (total >= 24 * 60) break;
    times.push(`${String(Math.floor(total / 60)).padStart(2, "0")}:${String(total % 60).padStart(2, "0")}`);
  }
  return times;
}

const timeInput =
  "rounded-xl border-2 border-sand bg-cream px-3 py-2 text-sm font-semibold outline-none focus:border-terracotta";

export function SettingsForm() {
  const [s, setS] = useState<Settings | null>(null);
  const [saved, setSaved] = useState<string | null>(null);
  const [status, setStatus] = useState<string | null>(null);
  const [justSaved, setJustSaved] = useState(false);
  const [testing, setTesting] = useState(false);
  const [testResult, setTestResult] = useState<{ ok: boolean; text: string } | null>(null);

  useEffect(() => {
    getSettings()
      .then((v) => {
        setS(v);
        setSaved(JSON.stringify(v));
      })
      .catch((e) => setStatus(e.message));
  }, []);

  if (!s)
    return status ? (
      <p className="px-5 text-red-700">{status}</p>
    ) : (
      <div className="flex flex-col gap-4 px-5">
        {[0, 1, 2].map((i) => (
          <div key={i} className="shimmer h-40 rounded-[1.75rem]" />
        ))}
      </div>
    );

  const dirty = JSON.stringify(s) !== saved;
  const timesPerDay = s.nudge.times_per_day ?? DEFAULT_TIMES_PER_DAY;
  const intervalHours = s.nudge.interval_hours ?? DEFAULT_INTERVAL_HOURS;
  const schedule = reminderTimes(s.nudge.time, timesPerDay, intervalHours);

  async function save() {
    if (!s) return;
    setStatus(null);
    try {
      const result = await saveSettings(s);
      setS(result);
      setSaved(JSON.stringify(result));
      setJustSaved(true);
      setTimeout(() => setJustSaved(false), 2200);
    } catch (err) {
      setStatus(err instanceof Error ? err.message : "Saving failed.");
    }
  }

  async function testReminder() {
    setTesting(true);
    setTestResult(null);
    try {
      await sendTestNudge();
      setTestResult({ ok: true, text: "Sent! Check Telegram, the reminder should be there now." });
    } catch (e) {
      setTestResult({ ok: false, text: e instanceof Error ? e.message : "Could not send the reminder." });
    } finally {
      setTesting(false);
    }
  }

  const togglePlatform = (p: Platform) =>
    setS({ ...s, platforms: s.platforms.includes(p) ? s.platforms.filter((x) => x !== p) : [...s.platforms, p] });

  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        save();
      }}
      className="flex flex-col gap-4 px-5 pb-32"
    >
      <Card icon="✨" title="Suggestions per day">
        <div className="flex gap-2">
          {[1, 2, 3, 4, 5].map((n) => (
            <button
              key={n}
              type="button"
              aria-pressed={s.suggestion_count === n}
              onClick={() => setS({ ...s, suggestion_count: n })}
              className={`h-12 flex-1 rounded-2xl text-base font-bold transition active:scale-90 ${
                s.suggestion_count === n ? "btn-primary text-white" : "bg-cream text-mocha ring-1 ring-sand"
              }`}
            >
              {n}
            </button>
          ))}
        </div>
      </Card>

      <Card icon="📅" title="Posting">
        <span className="text-xs font-bold uppercase tracking-wide text-mocha">Days</span>
        <DayPicker value={s.posting_days} onChange={(posting_days) => setS({ ...s, posting_days })} />
        <label className="flex items-center justify-between gap-3 text-sm">
          <span>
            <span className="font-semibold">Time</span>
            <span className="block text-xs text-mocha">Empty = each idea’s best time</span>
          </span>
          <input
            type="time"
            value={s.posting_time?.slice(0, 5) ?? ""}
            onChange={(e) => setS({ ...s, posting_time: e.target.value ? `${e.target.value}:00` : null })}
            className={timeInput}
          />
        </label>
        <span className="text-xs font-bold uppercase tracking-wide text-mocha">Platforms</span>
        <div className="flex gap-2">
          {(["instagram", "facebook"] as Platform[]).map((p) => {
            const on = s.platforms.includes(p);
            return (
              <button
                key={p}
                type="button"
                aria-pressed={on}
                onClick={() => togglePlatform(p)}
                className={`flex-1 rounded-2xl py-3 text-sm font-bold capitalize transition active:scale-95 ${
                  on ? "bg-espresso text-cream" : "bg-cream text-mocha ring-1 ring-sand"
                }`}
              >
                {on && "✓ "}
                {p}
              </button>
            );
          })}
        </div>
      </Card>

      <Card icon="🔔" title="Reminder">
        <p
          className={`flex items-center gap-2 rounded-2xl px-3.5 py-2.5 text-sm font-medium ${
            s.nudge.telegram_chat_id ? "bg-sage/15 text-sage" : "bg-honey/25 text-espresso"
          }`}
        >
          <span className={`h-2.5 w-2.5 rounded-full ${s.nudge.telegram_chat_id ? "bg-sage" : "bg-honey"}`} />
          {s.nudge.telegram_chat_id ? "Telegram is connected" : "Telegram not connected. Send /start to the bot."}
        </p>
        <div className="flex flex-col gap-2">
          <button
            type="button"
            onClick={testReminder}
            disabled={testing}
            className="rounded-full border-2 border-espresso py-3 text-sm font-bold transition active:scale-95 active:bg-sand disabled:opacity-50"
          >
            {testing ? "Sending…" : "🔔 Send a test reminder now"}
          </button>
          {dirty && <p className="text-center text-xs text-mocha">Sends the last saved message. Save your changes first.</p>}
          {testResult && (
            <p className={`animate-pop rounded-2xl px-3.5 py-2.5 text-sm font-medium ${testResult.ok ? "bg-sage/15 text-sage" : "bg-red-100 text-red-700"}`}>
              {testResult.ok ? "✓ " : "✕ "}
              {testResult.text}
            </p>
          )}
        </div>
        <Toggle
          label="Remind me to send a photo"
          checked={s.nudge.enabled}
          onChange={(enabled) => setS({ ...s, nudge: { ...s.nudge, enabled } })}
        />
        {s.nudge.enabled && (
          <div className="animate-fade-up flex flex-col gap-3.5">
            <label className="flex items-center justify-between text-sm font-semibold">
              First reminder at
              <input
                type="time"
                value={s.nudge.time.slice(0, 5)}
                onChange={(e) => setS({ ...s, nudge: { ...s.nudge, time: `${e.target.value}:00` } })}
                className={timeInput}
              />
            </label>

            <span className="text-xs font-bold uppercase tracking-wide text-mocha">Reminders per day</span>
            <div className="flex gap-2">
              {[1, 2, 3, 4].map((n) => (
                <button
                  key={n}
                  type="button"
                  aria-pressed={timesPerDay === n}
                  onClick={() => setS({ ...s, nudge: { ...s.nudge, times_per_day: n } })}
                  className={`h-11 flex-1 rounded-2xl text-sm font-bold transition active:scale-90 ${
                    timesPerDay === n ? "btn-primary text-white" : "bg-cream text-mocha ring-1 ring-sand"
                  }`}
                >
                  {n}×
                </button>
              ))}
            </div>

            {timesPerDay > 1 && (
              <div className="animate-fade-up flex items-center justify-between text-sm font-semibold">
                <span>
                  Repeat every
                  <span className="block text-xs font-normal text-mocha">Time between reminders</span>
                </span>
                <div className="flex items-center gap-2 rounded-full bg-cream p-1 ring-1 ring-sand">
                  <button
                    type="button"
                    aria-label="Fewer hours"
                    disabled={intervalHours <= 1}
                    onClick={() => setS({ ...s, nudge: { ...s.nudge, interval_hours: intervalHours - 1 } })}
                    className="h-9 w-9 rounded-full bg-white text-lg font-bold shadow-sm active:scale-90 disabled:opacity-30"
                  >
                    −
                  </button>
                  <span className="w-14 text-center text-sm font-bold">{intervalHours} h</span>
                  <button
                    type="button"
                    aria-label="More hours"
                    disabled={intervalHours >= 12}
                    onClick={() => setS({ ...s, nudge: { ...s.nudge, interval_hours: intervalHours + 1 } })}
                    className="h-9 w-9 rounded-full bg-white text-lg font-bold shadow-sm active:scale-90 disabled:opacity-30"
                  >
                    +
                  </button>
                </div>
              </div>
            )}

            <div className="rounded-2xl bg-cream px-3.5 py-3 text-sm">
              <p className="text-xs font-bold uppercase tracking-wide text-mocha">Your reminder schedule</p>
              <div className="mt-2 flex flex-wrap gap-2">
                {schedule.map((t) => (
                  <span key={t} className="animate-pop rounded-full bg-espresso px-3 py-1 text-xs font-bold text-cream">
                    🔔 {t}
                  </span>
                ))}
              </div>
              {schedule.length < timesPerDay && (
                <p className="mt-2 text-xs text-mocha">Reminders that would fall after midnight are skipped.</p>
              )}
            </div>
            <span className="text-xs font-bold uppercase tracking-wide text-mocha">Days</span>
            <DayPicker value={s.nudge.days} onChange={(days) => setS({ ...s, nudge: { ...s.nudge, days } })} />
            <label className="text-sm font-semibold">
              Message
              <textarea
                value={s.nudge.message}
                onChange={(e) => setS({ ...s, nudge: { ...s.nudge, message: e.target.value } })}
                rows={2}
                className="mt-1.5 w-full rounded-2xl border-2 border-sand bg-cream p-3 font-normal outline-none focus:border-terracotta"
              />
            </label>
          </div>
        )}
      </Card>

      {status && <p className="text-center text-sm text-red-700">{status}</p>}

      {(dirty || justSaved) && (
        <div className="animate-fade-up fixed inset-x-0 bottom-[calc(4.5rem+env(safe-area-inset-bottom))] z-20 mx-auto max-w-md px-3">
          <div className="flex items-center gap-3 rounded-full bg-roast p-2 pl-5 text-cream shadow-[0_12px_30px_-8px_rgba(38,24,15,0.7)]">
            <span className="flex-1 text-sm font-medium">{justSaved && !dirty ? "✓ Saved" : "Unsaved changes"}</span>
            {dirty && (
              <>
                <button
                  type="button"
                  onClick={() => saved && setS(JSON.parse(saved))}
                  className="rounded-full px-3 py-2 text-xs font-bold text-cream/70 active:scale-95"
                >
                  Undo
                </button>
                <button type="submit" className="btn-primary rounded-full px-5 py-2.5 text-sm font-bold text-white active:scale-95">
                  Save
                </button>
              </>
            )}
          </div>
        </div>
      )}
    </form>
  );
}
