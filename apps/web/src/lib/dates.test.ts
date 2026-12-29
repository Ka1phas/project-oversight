import { describe, expect, test } from "bun:test";

import { combineScheduled, splitScheduled } from "./dates";

describe("combineScheduled / splitScheduled", () => {
  test("a date without a time is an all-day planning at local midnight", () => {
    const combined = combineScheduled("2026-03-15", "");
    expect(combined.scheduled_all_day).toBe(true);
    // Round-trip returns the same day and no time, in any timezone.
    expect(splitScheduled(combined.scheduled_at, combined.scheduled_all_day)).toEqual({
      date: "2026-03-15",
      time: "",
    });
  });

  test("a date with a time keeps the time", () => {
    const combined = combineScheduled("2026-03-15", "14:30");
    expect(combined.scheduled_all_day).toBe(false);
    expect(splitScheduled(combined.scheduled_at, combined.scheduled_all_day)).toEqual({
      date: "2026-03-15",
      time: "14:30",
    });
  });

  test("empty inputs stay empty", () => {
    expect(splitScheduled(null, false)).toEqual({ date: "", time: "" });
    expect(splitScheduled("", true)).toEqual({ date: "", time: "" });
  });

  test("an all-day flag hides a stored time on read", () => {
    const combined = combineScheduled("2026-03-15", "09:15");
    expect(splitScheduled(combined.scheduled_at, true)).toEqual({ date: "2026-03-15", time: "" });
  });
});
