import { afterEach, describe, expect, mock, test } from "bun:test";

import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";

import { LocaleProvider } from "@/i18n/locale";

import { ImagePicker } from "./image-picker";

afterEach(cleanup);

const renderPicker = (
  fileName: string | null = null,
  onFileChosen: (file: File | undefined) => void = () => {},
) =>
  render(
    <LocaleProvider>
      <ImagePicker fileName={fileName} onFileChosen={onFileChosen} />
    </LocaleProvider>,
  );

const fileInput = (container: HTMLElement): HTMLInputElement => {
  const input = container.querySelector('input[type="file"]');
  if (input === null) {
    throw new Error("file input not found");
  }
  return input as HTMLInputElement;
};

describe("ImagePicker", () => {
  test("shows a styled button and the translated empty text, not the native browser chrome", () => {
    const { container } = renderPicker();

    expect(screen.getByRole("button", { name: "Choose image" })).toBeTruthy();
    expect(screen.getByText("No image selected")).toBeTruthy();
    // The native input stays in the DOM but hidden — no «Choose File» text node.
    expect(fileInput(container).className).toContain("hidden");
    expect(container.textContent).not.toContain("Choose File");
    expect(container.textContent).not.toContain("No file selected");
  });

  test("shows the chosen file name instead of the empty text", () => {
    renderPicker("photo.png");

    expect(screen.getByText("photo.png")).toBeTruthy();
    expect(screen.queryByText("No image selected")).toBeNull();
  });

  test("forwards the chosen file and keeps the accept filter", () => {
    const onFileChosen = mock((_file: File | undefined) => {});
    const { container } = renderPicker(null, onFileChosen);
    const input = fileInput(container);
    expect(input.accept).toBe("image/jpeg,image/png,image/webp");

    const file = new File(["bytes"], "photo.png", { type: "image/png" });
    fireEvent.change(input, { target: { files: [file] } });

    expect(onFileChosen).toHaveBeenCalledTimes(1);
    expect(onFileChosen.mock.calls[0]?.[0]?.name).toBe("photo.png");
  });

  test("speaks German when the locale cookie is set", async () => {
    document.cookie = "locale=de; path=/";
    try {
      renderPicker();
      await waitFor(() => expect(screen.getByRole("button", { name: "Bild auswählen" })).toBeTruthy());
      expect(screen.getByText("Kein Bild ausgewählt")).toBeTruthy();
    } finally {
      document.cookie = "locale=; path=/; max-age=0";
    }
  });
});
