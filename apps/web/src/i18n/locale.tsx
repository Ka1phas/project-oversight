/**
 * The active UI locale, kept in a `locale` cookie (default "en").
 *
 * The server renders with the default; the provider adopts the cookie on mount, so a
 * returning German user sees one frame of English before the switch. Reading the cookie
 * during SSR would need request-header plumbing through the router; worth doing when the
 * flash actually bothers someone.
 */

import { createContext, useContext, useEffect, useMemo, useState } from "react";
import type { ReactNode } from "react";

import { dictionaries, intlLocale } from "./dictionaries";
import type { Locale, MessageKey } from "./dictionaries";

const COOKIE = "locale";
const YEAR_S = 60 * 60 * 24 * 365;

const readCookie = (): Locale | undefined => {
  if (typeof document === "undefined") {
    return undefined;
  }
  const match = document.cookie.match(new RegExp(`(?:^|; )${COOKIE}=(en|de)(?:;|$)`));
  return match?.[1] as Locale | undefined;
};

const writeCookie = (locale: Locale) => {
  document.cookie = `${COOKIE}=${locale}; path=/; max-age=${YEAR_S}; samesite=lax`;
};

interface LocaleContextValue {
  locale: Locale;
  setLocale: (locale: Locale) => void;
  t: (key: MessageKey) => string;
  /** BCP-47 tag for Intl formatters. */
  intl: string;
}

const LocaleContext = createContext<LocaleContextValue | null>(null);

export const LocaleProvider = ({ children }: { children: ReactNode }) => {
  const [locale, setLocaleState] = useState<Locale>("en");

  useEffect(() => {
    const stored = readCookie();
    if (stored !== undefined && stored !== locale) {
      setLocaleState(stored);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps -- adopt the cookie once, on mount
  }, []);

  useEffect(() => {
    document.documentElement.lang = locale;
  }, [locale]);

  const value = useMemo<LocaleContextValue>(
    () => ({
      locale,
      setLocale: (next: Locale) => {
        writeCookie(next);
        setLocaleState(next);
      },
      t: (key: MessageKey) => dictionaries[locale][key] ?? dictionaries.en[key],
      intl: intlLocale(locale),
    }),
    [locale],
  );

  return <LocaleContext value={value}>{children}</LocaleContext>;
};

export const useLocale = (): LocaleContextValue => {
  const context = useContext(LocaleContext);
  if (context === null) {
    throw new Error("useLocale must be used inside <LocaleProvider>");
  }
  return context;
};

/** The translator: `t("nav.projects")`. */
export const useT = () => useLocale().t;
