import { afterEach, describe, expect, mock, test } from "bun:test";

import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";

import { LocaleProvider } from "@/i18n/locale";

import { TrashList } from "./trash-list";
import type { TrashItem } from "./trash-list";

afterEach(cleanup);

const item = (overrides: Partial<TrashItem> = {}): TrashItem => ({
  kind: "task",
  id: "t1",
  title: "Trash me",
  deleted_at: "2026-12-01T10:00:00Z",
  expires_at: "2026-12-31T10:00:00Z",
  ...overrides,
});

const renderList = (
  items: TrashItem[],
  onRestore: (kind: string, id: string) => void = () => {},
  busyId: string | null = null,
) =>
  render(
    <LocaleProvider>
      <TrashList items={items} onRestore={onRestore} busyId={busyId} />
    </LocaleProvider>,
  );

describe("TrashList", () => {
  test("shows the empty text when nothing is trashed", () => {
    renderList([]);
    expect(screen.getByText("The trash is empty.")).toBeTruthy();
  });

  test("lists items with kind label, title, expiry date and a restore button", () => {
    renderList([item(), item({ kind: "project", id: "p1", title: "Old project" })]);

    expect(screen.getByText("Trash me")).toBeTruthy();
    expect(screen.getByText("Old project")).toBeTruthy();
    expect(screen.getByText(/^Task · permanently deleted on/)).toBeTruthy();
    expect(screen.getByText(/^Project · permanently deleted on/)).toBeTruthy();
    // Expiry date is rendered localized (EN default: medium date style).
    const expiryLabels = screen.getAllByText(/permanently deleted on/);
    expect(expiryLabels).toHaveLength(2);
    expect(expiryLabels[0]?.textContent).toContain("Dec 31, 2026");
    expect(screen.getAllByRole("button", { name: "Restore" })).toHaveLength(2);
  });

  test("restore passes kind and id to the handler", () => {
    const onRestore = mock((_kind: string, _id: string) => {});
    renderList([item({ kind: "note", id: "n1" })], onRestore);

    fireEvent.click(screen.getByRole("button", { name: "Restore" }));
    expect(onRestore).toHaveBeenCalledWith("note", "n1");
  });

  test("disables the button of the row being restored", () => {
    renderList([item(), item({ id: "t2", title: "Other" })], undefined, "t1");
    const buttons = screen.getAllByRole("button", { name: "Restore" });
    expect((buttons[0] as HTMLButtonElement).disabled).toBe(true);
    expect((buttons[1] as HTMLButtonElement).disabled).toBe(false);
  });

  test("speaks German when the locale cookie is set", async () => {
    document.cookie = "locale=de; path=/";
    try {
      renderList([item()]);
      await waitFor(() =>
        expect(screen.getByRole("button", { name: "Wiederherstellen" })).toBeTruthy(),
      );
      expect(screen.getByText(/endgültig gelöscht am/).textContent).toContain("31.12.2026");
    } finally {
      document.cookie = "locale=; path=/; max-age=0";
    }
  });
});
