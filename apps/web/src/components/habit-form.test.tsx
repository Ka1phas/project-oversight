import { afterEach, describe, expect, mock, test } from "bun:test";

import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";

import type { HabitOut } from "@/api/queries";
import { LocaleProvider } from "@/i18n/locale";

import { HabitForm } from "./habit-form";
import type { HabitFormValues } from "./habit-form";

afterEach(cleanup);

const habit = (overrides: Partial<HabitOut> = {}): HabitOut => ({
  id: "h1",
  name: "Read",
  description: null,
  rrule: "FREQ=DAILY",
  color: "#22c55e",
  archived_at: null,
  created_at: "2026-01-01T10:00:00Z",
  ...overrides,
});

const renderForm = (
  onSubmit: (values: HabitFormValues) => Promise<void>,
  onClose: () => void = () => {},
  existing?: HabitOut,
) =>
  render(
    <LocaleProvider>
      <HabitForm habit={existing} onSubmit={onSubmit} onClose={onClose} />
    </LocaleProvider>,
  );

describe("HabitForm", () => {
  test("create mode submits the name and a daily rule built from the preset", async () => {
    const onSubmit = mock(async (_values: HabitFormValues) => {});
    const onClose = mock(() => {});
    renderForm(onSubmit, onClose);

    fireEvent.change(screen.getByLabelText("Name"), { target: { value: "  Meditate  " } });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    await waitFor(() =>
      expect(onSubmit).toHaveBeenCalledWith({
        name: "Meditate",
        description: null,
        color: "#6366f1",
        rrule: "FREQ=DAILY",
      }),
    );
    await waitFor(() => expect(onClose).toHaveBeenCalled());
  });

  test("an empty name is not submitted", async () => {
    const onSubmit = mock(async (_values: HabitFormValues) => {});
    renderForm(onSubmit);

    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    await new Promise((resolve) => setTimeout(resolve, 10));

    expect(onSubmit).not.toHaveBeenCalled();
  });

  test("edit mode prefills from the habit and round-trips a weekly rule", async () => {
    const onSubmit = mock(async (_values: HabitFormValues) => {});
    renderForm(onSubmit, () => {}, habit({ rrule: "FREQ=WEEKLY;BYDAY=MO,WE", name: "Sport" }));

    expect((screen.getByLabelText("Name") as HTMLInputElement).value).toBe("Sport");
    expect((screen.getByLabelText("Frequency") as HTMLSelectElement).value).toBe("weekly");
    expect(screen.getByRole("button", { name: "Mon" }).getAttribute("aria-pressed")).toBe("true");
    expect(screen.getByRole("button", { name: "Wed" }).getAttribute("aria-pressed")).toBe("true");
    expect(screen.getByRole("button", { name: "Tue" }).getAttribute("aria-pressed")).toBe("false");

    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    await waitFor(() =>
      expect(onSubmit).toHaveBeenCalledWith({
        name: "Sport",
        description: null,
        color: "#22c55e",
        rrule: "FREQ=WEEKLY;BYDAY=MO,WE",
      }),
    );
  });

  test("editing the schedule rebuilds the rule from the new preset", async () => {
    const onSubmit = mock(async (_values: HabitFormValues) => {});
    renderForm(onSubmit, () => {}, habit({ rrule: "FREQ=DAILY" }));

    fireEvent.change(screen.getByLabelText("Frequency"), { target: { value: "monthly" } });
    fireEvent.change(screen.getByLabelText("Day of month"), { target: { value: "15" } });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    await waitFor(() =>
      expect(onSubmit).toHaveBeenCalledWith(
        expect.objectContaining({ rrule: "FREQ=MONTHLY;BYMONTHDAY=15" }),
      ),
    );
  });

  test("a custom rule the presets cannot parse stays read-only and unchanged", async () => {
    const onSubmit = mock(async (_values: HabitFormValues) => {});
    renderForm(onSubmit, () => {}, habit({ rrule: "FREQ=YEARLY;BYMONTH=3" }));

    expect(screen.getByText(/FREQ=YEARLY;BYMONTH=3/u)).toBeTruthy();
    expect(screen.queryByLabelText("Frequency")).toBeNull();

    fireEvent.change(screen.getByLabelText("Name"), { target: { value: "Renamed" } });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    await waitFor(() =>
      expect(onSubmit).toHaveBeenCalledWith(
        expect.objectContaining({ name: "Renamed", rrule: null }),
      ),
    );
  });

  test("weekly without any weekday is not submitted", async () => {
    const onSubmit = mock(async (_values: HabitFormValues) => {});
    renderForm(onSubmit, () => {}, habit({ rrule: "FREQ=WEEKLY;BYDAY=MO" }));

    fireEvent.click(screen.getByRole("button", { name: "Mon" }));
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    await new Promise((resolve) => setTimeout(resolve, 10));

    expect(onSubmit).not.toHaveBeenCalled();
  });
});
