/**
 * Recurrence presets ↔ RFC 5545 rule strings.
 *
 * The UI offers three presets (daily, weekly on chosen weekdays, monthly on a
 * day of month); the API stores the resulting rrule string. Parsing reads back
 * what the presets produce, so a stored rule can be shown and re-edited.
 * Weekday indices are Monday-first (0 = Monday), matching `weekdayNames()`.
 */

export type Frequency = "daily" | "weekly" | "monthly";

export interface RecurrencePreset {
  frequency: Frequency;
  /** Weekly only: indices into RFC_WEEKDAYS (0 = Monday). */
  weekdays?: number[];
  /** Monthly only: day of month, 1–31. */
  monthDay?: number;
}

export const RFC_WEEKDAYS = ["MO", "TU", "WE", "TH", "FR", "SA", "SU"] as const;

const FREQ_TO_PRESET: Record<string, Frequency> = {
  DAILY: "daily",
  WEEKLY: "weekly",
  MONTHLY: "monthly",
};

export const buildRrule = (preset: RecurrencePreset): string => {
  const parts = [`FREQ=${preset.frequency.toUpperCase()}`];
  if (preset.frequency === "weekly" && preset.weekdays !== undefined && preset.weekdays.length > 0) {
    const days = [...preset.weekdays].sort((a, b) => a - b).map((day) => RFC_WEEKDAYS[day]);
    parts.push(`BYDAY=${days.join(",")}`);
  }
  if (preset.frequency === "monthly" && preset.monthDay !== undefined) {
    parts.push(`BYMONTHDAY=${preset.monthDay}`);
  }
  return parts.join(";");
};

export const parseRrule = (rrule: string): RecurrencePreset | null => {
  const fields = new Map<string, string>();
  for (const part of rrule.split(";")) {
    const [key, value] = part.split("=", 2);
    if (key !== undefined && value !== undefined) {
      fields.set(key.trim().toUpperCase(), value.trim().toUpperCase());
    }
  }
  const frequency = FREQ_TO_PRESET[fields.get("FREQ") ?? ""];
  if (frequency === undefined) {
    return null;
  }
  const preset: RecurrencePreset = { frequency };
  const byday = fields.get("BYDAY");
  if (byday !== undefined) {
    preset.weekdays = byday
      .split(",")
      .map((code) => RFC_WEEKDAYS.indexOf(code as (typeof RFC_WEEKDAYS)[number]))
      .filter((index) => index >= 0);
  }
  const bymonthday = fields.get("BYMONTHDAY");
  if (bymonthday !== undefined) {
    const day = Number.parseInt(bymonthday, 10);
    if (Number.isFinite(day)) {
      preset.monthDay = day;
    }
  }
  return preset;
};
