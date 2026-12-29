import { afterEach, describe, expect, mock, test } from "bun:test";

import { applyTheme, readThemeCookie, themeInitScript, writeThemeCookie } from "./theme";

const clearCookie = () => {
  document.cookie = "theme=; path=/; max-age=0";
};

afterEach(() => {
  clearCookie();
  document.documentElement.classList.remove("dark");
  // Uncover the prototype stand-in the test setup provides, if a test replaced it.
  delete (window as { matchMedia?: unknown }).matchMedia;
});

describe("theme cookie", () => {
  test("defaults to system without a cookie", () => {
    expect(readThemeCookie()).toBe("system");
  });

  test("reads a stored choice back", () => {
    document.cookie = "theme=dark; path=/";
    expect(readThemeCookie()).toBe("dark");
    document.cookie = "theme=light; path=/";
    expect(readThemeCookie()).toBe("light");
  });

  test("an unrecognized value falls back to system", () => {
    document.cookie = "theme=blue; path=/";
    expect(readThemeCookie()).toBe("system");
  });

  test("writeThemeCookie stores the choice", () => {
    writeThemeCookie("dark");
    expect(readThemeCookie()).toBe("dark");
  });
});

describe("applyTheme", () => {
  test("dark adds the class, light removes it", () => {
    applyTheme("dark");
    expect(document.documentElement.classList.contains("dark")).toBe(true);
    applyTheme("light");
    expect(document.documentElement.classList.contains("dark")).toBe(false);
  });

  test("system follows prefers-color-scheme", () => {
    window.matchMedia = mock(() => ({ matches: true }) as MediaQueryList);
    applyTheme("system");
    expect(document.documentElement.classList.contains("dark")).toBe(true);

    window.matchMedia = mock(() => ({ matches: false }) as MediaQueryList);
    applyTheme("system");
    expect(document.documentElement.classList.contains("dark")).toBe(false);
  });
});

describe("themeInitScript", () => {
  test("is an inline script that reads the theme cookie", () => {
    expect(themeInitScript).toContain("theme=");
    expect(themeInitScript).toContain("prefers-color-scheme: dark");
    expect(themeInitScript).toContain("classList.toggle");
  });
});
