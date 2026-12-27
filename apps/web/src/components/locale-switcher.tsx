/** The language switcher: two buttons, EN / DE, in the header. */

import { locales } from "@/i18n/dictionaries";
import { useLocale, useT } from "@/i18n/locale";

export const LocaleSwitcher = () => {
  const { locale, setLocale } = useLocale();
  const t = useT();

  return (
    <div className="flex items-center gap-1 rounded-md border border-gray-300 p-0.5 dark:border-gray-600">
      {locales.map(({ id, label }) => (
        <button
          key={id}
          type="button"
          onClick={() => setLocale(id)}
          aria-pressed={locale === id}
          className={`rounded px-2 py-1 text-xs font-medium uppercase ${
            locale === id
              ? "bg-indigo-600 text-white"
              : "text-gray-600 hover:bg-gray-100 dark:text-gray-300 dark:hover:bg-gray-800"
          }`}
        >
          {id}
          <span className="sr-only">{t(label)}</span>
        </button>
      ))}
    </div>
  );
};
