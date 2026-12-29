import { describe, expect, test } from "bun:test";

import { combineScheduled, splitScheduled, weekGrid } from "./dates";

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

describe("weekGrid", () => {
  test("a Monday anchors the week starting that same Monday", () => {
    // 2026-01-05 is a Monday.
    expect(weekGrid("2026-01-05")).toEqual([
      "2026-01-05",
      "2026-01-06",
      "2026-01-07",
      "2026-01-08",
      "2026-01-09",
      "2026-01-10",
      "2026-01-11",
    ]);
  });

  test("a Sunday belongs to the week that started the previous Monday", () => {
    // 2026-01-11 is a Sunday.
    const week = weekGrid("2026-01-11");
    expect(week[0]).toBe("2026-01-05");
    expect(week[6]).toBe("2026-01-11");
    expect(week).toHaveLength(7);
  });

  test("weeks cross month boundaries", () => {
    // 2026-02-01 is a Sunday; its week starts in January.
    const week = weekGrid("2026-02-01");
    expect(week[0]).toBe("2026-01-26");
    expect(week[6]).toBe("2026-02-01");
  });
});
