/** Date helpers: localized display, and the conversions date inputs need. */

import type { Locale } from "@/i18n/dictionaries";
import { intlLocale } from "@/i18n/dictionaries";

/** "2026-01-15" or an ISO timestamp → a localized short date, e.g. "Jan 15, 2026" / "15. Jan. 2026". */
export const formatDate = (value: string, locale: Locale): string =>
  new Intl.DateTimeFormat(intlLocale(locale), { dateStyle: "medium" }).format(new Date(value));

/** An ISO timestamp → a localized date+time, e.g. "Jan 15, 2026, 09:00" / "15. Jan. 2026, 09:00". */
export const formatDateTime = (value: string, locale: Locale): string =>
  new Intl.DateTimeFormat(intlLocale(locale), { dateStyle: "medium", timeStyle: "short" }).format(
    new Date(value),
  );

/** An ISO timestamp → a localized time, e.g. "09:00" / "09:00". */
export const formatTime = (value: string, locale: Locale): string =>
  new Intl.DateTimeFormat(intlLocale(locale), { timeStyle: "short" }).format(new Date(value));

/** A date input's value for an ISO date string ("2026-01-15" stays "2026-01-15"). */
export const toDateInput = (value: string | null | undefined): string =>
  value === null || value === undefined ? "" : value.slice(0, 10);

/**
 * Combine a date input and an optional time input into the API payload.
 * Without a time the planning is all-day: the instant stored is the user's
 * LOCAL midnight of that day (date-time strings without a zone parse as local
 * time in JS), and the flag tells the API/display that no time was meant.
 */
export const combineScheduled = (date: string, time: string): { scheduled_at: string; scheduled_all_day: boolean } => {
  const local = time === "" ? `${date}T00:00:00` : `${date}T${time}:00`;
  return { scheduled_at: new Date(local).toISOString(), scheduled_all_day: time === "" };
};

/** The inverse of combineScheduled for the edit form: local day, and the local
 *  time unless the planning is all-day. */
export const splitScheduled = (iso: string | null, allDay: boolean): { date: string; time: string } => {
  if (iso === null || iso === "") {
    return { date: "", time: "" };
  }
  if (allDay) {
    return { date: localDay(iso), time: "" };
  }
  const date = new Date(iso);
  const pad = (n: number) => String(n).padStart(2, "0");
  return { date: localDay(iso), time: `${pad(date.getHours())}:${pad(date.getMinutes())}` };
};

/** A datetime-local input's value for an ISO timestamp, in the browser's timezone. */
export const toDatetimeLocalInput = (value: string | null | undefined): string => {
  if (value === null || value === undefined || value === "") {
    return "";
  }
  const date = new Date(value);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
};

/** A datetime-local input's value → an ISO timestamp, or null when empty. */
export const fromDatetimeLocalInput = (value: string): string | null =>
  value === "" ? null : new Date(value).toISOString();

/** A date input's value → "YYYY-MM-DD", or null when empty. */
export const fromDateInput = (value: string): string | null => (value === "" ? null : value);

/** The local calendar day of an ISO timestamp or date string, as "YYYY-MM-DD". */
export const localDay = (value: string): string => {
  const date = new Date(value);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
};

/** A "YYYY-MM-DD" day key → a Date at local noon (DST-safe for display math). */
export const dayKeyToDate = (key: string): Date => new Date(`${key}T12:00:00`);

export const todayKey = (): string => localDay(new Date().toISOString());

/** The month grid: weeks (Mon-first) of day keys covering the given month. */
export const monthGrid = (year: number, month: number): string[][] => {
  const first = new Date(year, month, 1, 12);
  // Monday-first offset: getDay() is Sun=0..Sat=6.
  const offset = (first.getDay() + 6) % 7;
  const lastDayOfMonth = new Date(year, month + 1, 0, 12).getTime();
  const cursor = new Date(year, month, 1 - offset, 12);
  const weeks: string[][] = [];
  for (let week = 0; week < 6; week += 1) {
    const days: string[] = [];
    for (let day = 0; day < 7; day += 1) {
      days.push(localDay(cursor.toISOString()));
      cursor.setDate(cursor.getDate() + 1);
    }
    weeks.push(days);
    // Stop once the week reaches the month's last day. The cursor now sits one day
    // past the week's end.
    const weekEnd = new Date(cursor);
    weekEnd.setDate(weekEnd.getDate() - 1);
    if (weekEnd.getTime() >= lastDayOfMonth) {
      break;
    }
  }
  return weeks;
};

/** The Monday-first week (7 day keys) containing the given day key (phase 2.5 R4). */
export const weekGrid = (dayKey: string): string[] => {
  const date = dayKeyToDate(dayKey);
  const monday = new Date(date);
  monday.setDate(date.getDate() - ((date.getDay() + 6) % 7));
  return Array.from({ length: 7 }, (_, i) => {
    const day = new Date(monday);
    day.setDate(monday.getDate() + i);
    return localDay(day.toISOString());
  });
};

/** The localized month title, e.g. "January 2026" / "Januar 2026". */
export const monthTitle = (year: number, month: number, locale: Locale): string =>
  new Intl.DateTimeFormat(intlLocale(locale), { month: "long", year: "numeric" }).format(
    new Date(year, month, 1, 12),
  );

/** Localized weekday short names, Monday first. */
export const weekdayNames = (locale: Locale): string[] => {
  const formatter = new Intl.DateTimeFormat(intlLocale(locale), { weekday: "short" });
  // 2026-01-05 is a Monday.
  return Array.from({ length: 7 }, (_, i) => formatter.format(new Date(2026, 0, 5 + i, 12)));
};
