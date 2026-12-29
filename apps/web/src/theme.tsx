/**
 * The UI theme (light / dark / system), kept in a `theme` cookie (default "system").
 *
 * `dark:` Tailwind variants respond to the `.dark` class on <html> (see index.css),
 * not to the media query, so an explicit choice overrides the system appearance.
 * The inline `themeInitScript` applies the cookie before first paint (no flash);
 * the provider adopts it on mount and follows system changes while set to "system".
 */

import { createContext, useContext, useEffect, useMemo, useState } from "react";
import type { ReactNode } from "react";

export type Theme = "light" | "dark" | "system";

const COOKIE = "theme";
const YEAR_S = 60 * 60 * 24 * 365;

export const readThemeCookie = (): Theme => {
  if (typeof document === "undefined") {
    return "system";
  }
  const match = document.cookie.match(new RegExp(`(?:^|; )${COOKIE}=(light|dark|system)(?:;|$)`));
  return (match?.[1] as Theme | undefined) ?? "system";
};

export const writeThemeCookie = (theme: Theme) => {
  document.cookie = `${COOKIE}=${theme}; path=/; max-age=${YEAR_S}; samesite=lax`;
};

const systemPrefersDark = (): boolean =>
  typeof window !== "undefined" &&
  typeof window.matchMedia === "function" &&
  window.matchMedia("(prefers-color-scheme: dark)").matches;

/** Reflect the theme on the document: the `.dark` class `dark:` variants key off. */
export const applyTheme = (theme: Theme) => {
  if (typeof document === "undefined") {
    return;
  }
  const dark = theme === "dark" || (theme === "system" && systemPrefersDark());
  document.documentElement.classList.toggle("dark", dark);
};

/** Inline <head> script: applies the cookie theme before first paint. Keep in sync with applyTheme. */
export const themeInitScript =
  '(function(){try{var m=document.cookie.match(/(?:^|; )theme=(light|dark|system)(?:;|$)/);' +
  'var t=m?m[1]:"system";' +
  'var d=t==="dark"||(t==="system"&&window.matchMedia&&window.matchMedia("(prefers-color-scheme: dark)").matches);' +
  "document.documentElement.classList.toggle(\"dark\",d);}catch(e){}})();";

interface ThemeContextValue {
  theme: Theme;
  setTheme: (theme: Theme) => void;
}

const ThemeContext = createContext<ThemeContextValue | null>(null);

export const ThemeProvider = ({ children }: { children: ReactNode }) => {
  const [theme, setThemeState] = useState<Theme>("system");

  useEffect(() => {
    setThemeState(readThemeCookie());
    // eslint-disable-next-line react-hooks/exhaustive-deps -- adopt the cookie once, on mount
  }, []);

  useEffect(() => {
    applyTheme(theme);
    if (theme !== "system" || typeof window.matchMedia !== "function") {
      return;
    }
    const media = window.matchMedia("(prefers-color-scheme: dark)");
    const onChange = () => applyTheme("system");
    media.addEventListener("change", onChange);
    return () => media.removeEventListener("change", onChange);
  }, [theme]);

  const value = useMemo<ThemeContextValue>(
    () => ({
      theme,
      setTheme: (next: Theme) => {
        writeThemeCookie(next);
        setThemeState(next);
      },
    }),
    [theme],
  );

  return <ThemeContext value={value}>{children}</ThemeContext>;
};

export const useTheme = (): ThemeContextValue => {
  const context = useContext(ThemeContext);
  if (context === null) {
    throw new Error("useTheme must be used inside <ThemeProvider>");
  }
  return context;
};
