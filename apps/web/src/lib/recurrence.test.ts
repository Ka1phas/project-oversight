import { describe, expect, test } from "bun:test";

import { buildRrule, parseRrule } from "./recurrence";
import type { RecurrencePreset } from "./recurrence";

describe("buildRrule", () => {
  test("daily", () => {
    expect(buildRrule({ frequency: "daily" })).toBe("FREQ=DAILY");
  });

  test("weekly with weekdays, sorted Monday-first", () => {
    expect(buildRrule({ frequency: "weekly", weekdays: [4, 0, 2] })).toBe("FREQ=WEEKLY;BYDAY=MO,WE,FR");
  });

  test("weekly without weekdays", () => {
    expect(buildRrule({ frequency: "weekly" })).toBe("FREQ=WEEKLY");
  });

  test("monthly on a day of month", () => {
    expect(buildRrule({ frequency: "monthly", monthDay: 15 })).toBe("FREQ=MONTHLY;BYMONTHDAY=15");
  });
});

describe("parseRrule", () => {
  test("round-trips the presets", () => {
    const presets: RecurrencePreset[] = [
      { frequency: "daily" },
      { frequency: "weekly", weekdays: [0, 2, 4] },
      { frequency: "monthly", monthDay: 1 },
    ];
    for (const preset of presets) {
      expect(parseRrule(buildRrule(preset))).toEqual(preset);
    }
  });

  test("reads a hand-written rule", () => {
    expect(parseRrule("FREQ=WEEKLY;BYDAY=SA,SU")).toEqual({ frequency: "weekly", weekdays: [5, 6] });
  });

  test("returns null for garbage", () => {
    expect(parseRrule("BOGUS")).toBeNull();
    expect(parseRrule("FREQ=YEARLY")).toBeNull();
    expect(parseRrule("")).toBeNull();
  });
});
