import { afterEach, describe, expect, mock, test } from "bun:test";

import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";

import type { NoteOut } from "@/api/queries";
import { LocaleProvider } from "@/i18n/locale";

import { NoteList } from "./note-list";

afterEach(cleanup);

const originalConfirm = window.confirm;
afterEach(() => {
  window.confirm = originalConfirm;
});

const note = (overrides: Partial<NoteOut> = {}): NoteOut => ({
  id: "n1",
  project_id: null,
  task_id: "t1",
  body: "Alter Text",
  created_at: "2026-01-01T10:00:00Z",
  updated_at: "2026-01-01T10:00:00Z",
  ...overrides,
});

const renderList = (
  notes: NoteOut[],
  onUpdate: (id: string, body: string) => Promise<void>,
  onDelete?: (id: string) => Promise<void>,
) =>
  render(
    <LocaleProvider>
      <NoteList notes={notes} onUpdate={onUpdate} onDelete={onDelete} emptyText="No notes" />
    </LocaleProvider>,
  );

describe("NoteList", () => {
  test("shows the note text and an edit button", () => {
    renderList([note()], async () => {});
    expect(screen.getByText("Alter Text")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Edit" })).toBeTruthy();
  });

  test("saving an edit passes the new text to onUpdate", async () => {
    const onUpdate = mock(async (_id: string, _body: string) => {});
    renderList([note()], onUpdate);

    fireEvent.click(screen.getByRole("button", { name: "Edit" }));
    const textarea = screen.getByRole("textbox");
    expect((textarea as HTMLTextAreaElement).value).toBe("Alter Text");

    fireEvent.change(textarea, { target: { value: "Neuer Text" } });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    await waitFor(() => expect(onUpdate).toHaveBeenCalledWith("n1", "Neuer Text"));
    // Back to display mode once saving finished.
    await waitFor(() => expect(screen.queryByRole("textbox")).toBeNull());
  });

  test("cancel leaves the note untouched and does not call onUpdate", () => {
    const onUpdate = mock(async (_id: string, _body: string) => {});
    renderList([note()], onUpdate);

    fireEvent.click(screen.getByRole("button", { name: "Edit" }));
    fireEvent.change(screen.getByRole("textbox"), { target: { value: "Verworfen" } });
    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));

    expect(onUpdate).not.toHaveBeenCalled();
    expect(screen.getByText("Alter Text")).toBeTruthy();
    expect(screen.queryByRole("textbox")).toBeNull();
  });

  test("an empty draft is not saved", async () => {
    const onUpdate = mock(async (_id: string, _body: string) => {});
    renderList([note()], onUpdate);

    fireEvent.click(screen.getByRole("button", { name: "Edit" }));
    fireEvent.change(screen.getByRole("textbox"), { target: { value: "   " } });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    await new Promise((resolve) => setTimeout(resolve, 10));
    expect(onUpdate).not.toHaveBeenCalled();
  });

  test("marks a note as edited when updated_at moved past created_at", () => {
    renderList(
      [note({ updated_at: "2026-01-02T10:00:00Z" })],
      async () => {},
    );
    expect(screen.getByText(/edited/u)).toBeTruthy();
  });

  test("shows the empty text when there are no notes", () => {
    renderList([], async () => {});
    expect(screen.getByText("No notes")).toBeTruthy();
  });

  test("no delete button without an onDelete handler", () => {
    renderList([note()], async () => {});
    expect(screen.queryByRole("button", { name: "Delete" })).toBeNull();
  });

  test("deleting asks for confirmation and calls onDelete", async () => {
    const onDelete = mock(async (_id: string) => {});
    window.confirm = mock(() => true);
    renderList([note()], async () => {}, onDelete);

    fireEvent.click(screen.getByRole("button", { name: "Delete" }));

    await waitFor(() => expect(onDelete).toHaveBeenCalledWith("n1"));
  });

  test("cancelling the confirmation leaves the note untouched", async () => {
    const onDelete = mock(async (_id: string) => {});
    window.confirm = mock(() => false);
    renderList([note()], async () => {}, onDelete);

    fireEvent.click(screen.getByRole("button", { name: "Delete" }));
    await new Promise((resolve) => setTimeout(resolve, 10));

    expect(onDelete).not.toHaveBeenCalled();
    expect(screen.getByText("Alter Text")).toBeTruthy();
  });
});
