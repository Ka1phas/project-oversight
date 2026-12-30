import { afterEach, describe, expect, mock, test } from "bun:test";

import { cleanup, fireEvent, render, screen } from "@testing-library/react";

import { LocaleProvider } from "@/i18n/locale";

import { SubtaskList } from "./subtask-list";
import type { SubtaskItem } from "./subtask-list";

afterEach(cleanup);

const item = (overrides: Partial<SubtaskItem> = {}): SubtaskItem => ({
  id: "s1",
  title: "Buy material",
  status: "todo",
  ...overrides,
});

const renderList = (
  items: SubtaskItem[],
  handlers: {
    onToggle?: (id: string, done: boolean) => void;
    onDelete?: (id: string) => void;
    onAdd?: (title: string) => void;
  } = {},
  busyId: string | null = null,
) =>
  render(
    <LocaleProvider>
      <SubtaskList
        items={items}
        onToggle={handlers.onToggle ?? (() => {})}
        onDelete={handlers.onDelete ?? (() => {})}
        onAdd={handlers.onAdd ?? (() => {})}
        busyId={busyId}
      />
    </LocaleProvider>,
  );

describe("SubtaskList", () => {
  test("shows the progress counter and the checklist rows", () => {
    renderList([item(), item({ id: "s2", title: "Build", status: "done" })]);

    expect(screen.getByText("1/2 done")).toBeTruthy();
    expect(screen.getByText("Buy material")).toBeTruthy();
    expect(screen.getByText("Build")).toBeTruthy();
    // The done row is struck through.
    expect(screen.getByText("Build").className).toContain("line-through");
    expect(screen.getAllByRole("checkbox")).toHaveLength(2);
  });

  test("omits the counter when the checklist is empty", () => {
    renderList([]);
    expect(screen.queryByText(/done/)).toBeNull();
    expect(screen.getByPlaceholderText("Add a subtask…")).toBeTruthy();
  });

  test("toggling passes the id and the new done state", () => {
    const onToggle = mock((_id: string, _done: boolean) => {});
    renderList([item()], { onToggle });

    fireEvent.click(screen.getByRole("checkbox"));
    expect(onToggle).toHaveBeenCalledWith("s1", true);
  });

  test("delete passes the id", () => {
    const onDelete = mock((_id: string) => {});
    renderList([item()], { onDelete });

    fireEvent.click(screen.getByRole("button", { name: "Delete" }));
    expect(onDelete).toHaveBeenCalledWith("s1");
  });

  test("adding passes the trimmed title and clears the input", () => {
    const onAdd = mock((_title: string) => {});
    renderList([], { onAdd });

    const input = screen.getByPlaceholderText("Add a subtask…");
    fireEvent.change(input, { target: { value: "  New step  " } });
    fireEvent.click(screen.getByRole("button", { name: "Add" }));

    expect(onAdd).toHaveBeenCalledWith("New step");
    expect((input as HTMLInputElement).value).toBe("");
  });

  test("ignores empty adds", () => {
    const onAdd = mock((_title: string) => {});
    renderList([], { onAdd });

    fireEvent.click(screen.getByRole("button", { name: "Add" }));
    expect(onAdd).not.toHaveBeenCalled();
  });

  test("disables the busy row's controls", () => {
    renderList([item(), item({ id: "s2", title: "Other" })], {}, "s1");
    const checkboxes = screen.getAllByRole("checkbox");
    expect((checkboxes[0] as HTMLInputElement).disabled).toBe(true);
    expect((checkboxes[1] as HTMLInputElement).disabled).toBe(false);
  });
});
