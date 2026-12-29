import { afterEach, describe, expect, mock, test } from "bun:test";

import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";

import type { LinkOut } from "@/api/queries";
import { LocaleProvider } from "@/i18n/locale";

import { LinkList } from "./link-list";

afterEach(cleanup);

const originalConfirm = window.confirm;
afterEach(() => {
  window.confirm = originalConfirm;
});

const link = (overrides: Partial<LinkOut> = {}): LinkOut => ({
  id: "l1",
  project_id: null,
  task_id: "t1",
  url: "https://example.com/docs",
  title: "Example docs",
  note: null,
  created_at: "2026-01-01T10:00:00Z",
  ...overrides,
});

const renderList = (
  links: LinkOut[],
  onUpdate: (id: string, draft: { url: string; title: string | null }) => Promise<void>,
  onDelete: (id: string) => Promise<void>,
) =>
  render(
    <LocaleProvider>
      <LinkList links={links} onUpdate={onUpdate} onDelete={onDelete} emptyText="No links" />
    </LocaleProvider>,
  );

describe("LinkList", () => {
  test("shows the link with edit and delete buttons", () => {
    renderList([link()], async () => {}, async () => {});
    expect(screen.getByText("Example docs")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Edit" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Delete" })).toBeTruthy();
  });

  test("falls back to the URL when the title is null", () => {
    renderList([link({ title: null })], async () => {}, async () => {});
    expect(screen.getByText("https://example.com/docs")).toBeTruthy();
  });

  test("saving an edit passes the trimmed url and title to onUpdate", async () => {
    const onUpdate = mock(async (_id: string, _draft: { url: string; title: string | null }) => {});
    renderList([link()], onUpdate, async () => {});

    fireEvent.click(screen.getByRole("button", { name: "Edit" }));
    const urlInput = screen.getByLabelText("URL");
    expect((urlInput as HTMLInputElement).value).toBe("https://example.com/docs");

    fireEvent.change(urlInput, { target: { value: "  https://example.com/new  " } });
    fireEvent.change(screen.getByLabelText("Title"), { target: { value: "  New title  " } });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    await waitFor(() =>
      expect(onUpdate).toHaveBeenCalledWith("l1", {
        url: "https://example.com/new",
        title: "New title",
      }),
    );
    await waitFor(() => expect(screen.queryByLabelText("URL")).toBeNull());
  });

  test("an empty title is saved as null", async () => {
    const onUpdate = mock(async (_id: string, _draft: { url: string; title: string | null }) => {});
    renderList([link()], onUpdate, async () => {});

    fireEvent.click(screen.getByRole("button", { name: "Edit" }));
    fireEvent.change(screen.getByLabelText("Title"), { target: { value: "   " } });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    await waitFor(() =>
      expect(onUpdate).toHaveBeenCalledWith("l1", {
        url: "https://example.com/docs",
        title: null,
      }),
    );
  });

  test("an empty url is not saved", async () => {
    const onUpdate = mock(async (_id: string, _draft: { url: string; title: string | null }) => {});
    renderList([link()], onUpdate, async () => {});

    fireEvent.click(screen.getByRole("button", { name: "Edit" }));
    fireEvent.change(screen.getByLabelText("URL"), { target: { value: "  " } });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    await new Promise((resolve) => setTimeout(resolve, 10));
    expect(onUpdate).not.toHaveBeenCalled();
  });

  test("cancel leaves the link untouched", () => {
    const onUpdate = mock(async (_id: string, _draft: { url: string; title: string | null }) => {});
    renderList([link()], onUpdate, async () => {});

    fireEvent.click(screen.getByRole("button", { name: "Edit" }));
    fireEvent.change(screen.getByLabelText("URL"), { target: { value: "https://changed.example" } });
    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));

    expect(onUpdate).not.toHaveBeenCalled();
    expect(screen.getByText("Example docs")).toBeTruthy();
  });

  test("deleting asks for confirmation and calls onDelete", async () => {
    const onDelete = mock(async (_id: string) => {});
    window.confirm = mock(() => true);
    renderList([link()], async () => {}, onDelete);

    fireEvent.click(screen.getByRole("button", { name: "Delete" }));

    await waitFor(() => expect(onDelete).toHaveBeenCalledWith("l1"));
  });

  test("cancelling the confirmation leaves the link untouched", async () => {
    const onDelete = mock(async (_id: string) => {});
    window.confirm = mock(() => false);
    renderList([link()], async () => {}, onDelete);

    fireEvent.click(screen.getByRole("button", { name: "Delete" }));
    await new Promise((resolve) => setTimeout(resolve, 10));

    expect(onDelete).not.toHaveBeenCalled();
  });

  test("shows the empty text when there are no links", () => {
    renderList([], async () => {}, async () => {});
    expect(screen.getByText("No links")).toBeTruthy();
  });
});
