import { afterEach, describe, expect, mock, test } from "bun:test";

import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";

import { LocaleProvider } from "@/i18n/locale";

import { ImportButton } from "./import-button";

afterEach(cleanup);

const renderPicker = (
  fileName: string | null = null,
  onFileChosen: (file: File | undefined) => void = () => {},
) =>
  render(
    <LocaleProvider>
      <ImportButton fileName={fileName} onFileChosen={onFileChosen} />
    </LocaleProvider>,
  );

const fileInput = (container: HTMLElement): HTMLInputElement => {
  const input = container.querySelector('input[type="file"]');
  if (input === null) {
    throw new Error("file input not found");
  }
  return input as HTMLInputElement;
};

describe("ImportButton", () => {
  test("shows a styled button and the translated empty text, not the native browser chrome", () => {
    const { container } = renderPicker();

    expect(screen.getByRole("button", { name: "Choose backup file" })).toBeTruthy();
    expect(screen.getByText("No file selected")).toBeTruthy();
    // The native input stays in the DOM but hidden — no «Choose File» text node.
    expect(fileInput(container).className).toContain("hidden");
    expect(container.textContent).not.toContain("Choose File");
  });

  test("shows the chosen file name instead of the empty text", () => {
    renderPicker("oversight-export-2026-03-15.json");

    expect(screen.getByText("oversight-export-2026-03-15.json")).toBeTruthy();
    expect(screen.queryByText("No file selected")).toBeNull();
  });

  test("forwards the chosen file and keeps the accept filter", () => {
    const onFileChosen = mock((_file: File | undefined) => {});
    const { container } = renderPicker(null, onFileChosen);
    const input = fileInput(container);
    expect(input.accept).toBe("application/json,.json");

    const file = new File(["{}"], "backup.json", { type: "application/json" });
    fireEvent.change(input, { target: { files: [file] } });

    expect(onFileChosen).toHaveBeenCalledTimes(1);
    expect(onFileChosen.mock.calls[0]?.[0]?.name).toBe("backup.json");
  });

  test("speaks German when the locale cookie is set", async () => {
    document.cookie = "locale=de; path=/";
    try {
      renderPicker();
      await waitFor(() =>
        expect(screen.getByRole("button", { name: "Backup-Datei auswählen" })).toBeTruthy(),
      );
      expect(screen.getByText("Keine Datei ausgewählt")).toBeTruthy();
    } finally {
      document.cookie = "locale=; path=/; max-age=0";
    }
  });
});
