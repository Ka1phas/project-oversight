/** `/settings`: language, and category management. */

import { useQuery } from "@tanstack/react-query";
import { createFileRoute } from "@tanstack/react-router";
import { useState } from "react";

import { categoriesQuery, trashQuery, useCreateCategory, useDeleteCategory, useExportData, useRestoreTrashItem } from "@/api/queries";
import { CalendarConnection } from "@/components/calendar-connection";
import { TrashList } from "@/components/trash-list";
import { ErrorNote, Field, buttonClass, inputClass, secondaryButtonClass } from "@/components/ui";
import { locales } from "@/i18n/dictionaries";
import { useLocale, useT } from "@/i18n/locale";
import { todayKey } from "@/lib/dates";
import { useTheme } from "@/theme";
import type { Theme } from "@/theme";

const themeOptions: { id: Theme; label: "settings.themeSystem" | "settings.themeLight" | "settings.themeDark" }[] = [
  { id: "system", label: "settings.themeSystem" },
  { id: "light", label: "settings.themeLight" },
  { id: "dark", label: "settings.themeDark" },
];

const SettingsPage = () => {
  const t = useT();
  const { locale, setLocale } = useLocale();
  const { theme, setTheme } = useTheme();

  const categories = useQuery(categoriesQuery);
  const trash = useQuery(trashQuery);
  const restoreTrashItem = useRestoreTrashItem();
  const createCategory = useCreateCategory();
  const deleteCategory = useDeleteCategory();
  const exportData = useExportData();

  const [name, setName] = useState("");
  const [color, setColor] = useState("#6366f1");
  const [error, setError] = useState<string | null>(null);
  const [exportError, setExportError] = useState<string | null>(null);
  const [trashError, setTrashError] = useState<string | null>(null);

  const restoreTrash = async (kind: "project" | "task" | "note", id: string) => {
    setTrashError(null);
    try {
      await restoreTrashItem.mutateAsync({ kind, id });
    } catch (cause) {
      setTrashError(cause instanceof Error ? cause.message : t("errors.saveFailed"));
    }
  };

  // R8: fetch the JSON backup and hand it to the browser as a download.
  const downloadExport = async () => {
    setExportError(null);
    try {
      const data = await exportData.mutateAsync();
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = `oversight-export-${todayKey()}.json`;
      anchor.click();
      URL.revokeObjectURL(url);
    } catch (cause) {
      setExportError(cause instanceof Error ? cause.message : t("errors.saveFailed"));
    }
  };

  const addCategory = async () => {
    if (name.trim() === "") {
      return;
    }
    setError(null);
    try {
      await createCategory.mutateAsync({ name: name.trim(), color });
      setName("");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : t("errors.saveFailed"));
    }
  };

  return (
    <div className="flex max-w-2xl flex-col gap-8">
      <h1 className="text-2xl font-semibold">{t("settings.title")}</h1>

      <section className="flex flex-col gap-3">
        <h2 className="text-lg font-medium">{t("settings.language")}</h2>
        <div className="flex gap-3">
          {locales.map(({ id, label }) => (
            <label
              key={id}
              className={`flex cursor-pointer items-center gap-2 rounded-lg border px-4 py-2 ${
                locale === id
                  ? "border-indigo-500 bg-indigo-50 dark:bg-indigo-950"
                  : "border-gray-300 dark:border-gray-600"
              }`}
            >
              <input
                type="radio"
                name="locale"
                value={id}
                checked={locale === id}
                onChange={() => setLocale(id)}
                className="accent-indigo-600"
              />
              <span className="text-sm">{t(label)}</span>
            </label>
          ))}
        </div>
        <p className="text-sm text-gray-500 dark:text-gray-400">{t("settings.languageHint")}</p>
      </section>

      <section className="flex flex-col gap-3">
        <h2 className="text-lg font-medium">{t("settings.theme")}</h2>
        <div className="flex gap-3">
          {themeOptions.map(({ id, label }) => (
            <label
              key={id}
              className={`flex cursor-pointer items-center gap-2 rounded-lg border px-4 py-2 ${
                theme === id
                  ? "border-indigo-500 bg-indigo-50 dark:bg-indigo-950"
                  : "border-gray-300 dark:border-gray-600"
              }`}
            >
              <input
                type="radio"
                name="theme"
                value={id}
                checked={theme === id}
                onChange={() => setTheme(id)}
                className="accent-indigo-600"
              />
              <span className="text-sm">{t(label)}</span>
            </label>
          ))}
        </div>
        <p className="text-sm text-gray-500 dark:text-gray-400">{t("settings.themeHint")}</p>
      </section>

      <section className="flex flex-col gap-3">
        <h2 className="text-lg font-medium">{t("settings.calendar")}</h2>
        <p className="text-sm text-gray-500 dark:text-gray-400">{t("settings.calendarHint")}</p>
        <CalendarConnection />
      </section>

      <section className="flex flex-col gap-3">
        <h2 className="text-lg font-medium">{t("settings.export")}</h2>
        <p className="text-sm text-gray-500 dark:text-gray-400">{t("settings.exportHint")}</p>
        {exportError !== null && <ErrorNote message={exportError} />}
        <div>
          <button
            type="button"
            className={secondaryButtonClass}
            disabled={exportData.isPending}
            onClick={() => void downloadExport()}
          >
            {t("settings.exportButton")}
          </button>
        </div>
      </section>

      <section className="flex flex-col gap-3">
        <h2 className="text-lg font-medium">{t("settings.trash")}</h2>
        <p className="text-sm text-gray-500 dark:text-gray-400">{t("settings.trashHint")}</p>
        {trashError !== null && <ErrorNote message={trashError} />}
        <TrashList
          items={trash.data ?? []}
          onRestore={(kind, id) => void restoreTrash(kind, id)}
          busyId={restoreTrashItem.isPending ? restoreTrashItem.variables?.id : null}
        />
      </section>

      <section className="flex flex-col gap-3">
        <h2 className="text-lg font-medium">{t("categories.title")}</h2>
        {error !== null && <ErrorNote message={error} />}
        <ul className="flex flex-col gap-2">
          {categories.data?.map((category) => (
            <li
              key={category.id}
              className="flex items-center justify-between rounded-lg border border-gray-200 bg-white px-4 py-2 dark:border-gray-700 dark:bg-gray-900"
            >
              <span className="flex items-center gap-2 text-sm">
                <span className="h-3 w-3 rounded-full" style={{ backgroundColor: category.color }} />
                {category.name}
              </span>
              <button
                type="button"
                className="text-xs text-gray-400 hover:text-red-600"
                onClick={() => void deleteCategory.mutateAsync(category.id)}
                aria-label={t("common.delete")}
              >
                ✕
              </button>
            </li>
          ))}
          {categories.data?.length === 0 && <li className="text-sm text-gray-400">{t("categories.empty")}</li>}
        </ul>
        <div className="flex items-end gap-2">
          <Field label={t("categories.name")}>
            <input
              className={inputClass}
              placeholder={t("categories.namePlaceholder")}
              value={name}
              onChange={(event) => setName(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter") {
                  void addCategory();
                }
              }}
            />
          </Field>
          <Field label={t("categories.color")}>
            <input
              type="color"
              className="h-9 w-14 cursor-pointer rounded border border-gray-300 dark:border-gray-600"
              value={color}
              onChange={(event) => setColor(event.target.value)}
            />
          </Field>
          <button type="button" className={buttonClass} onClick={() => void addCategory()}>
            {t("categories.new")}
          </button>
        </div>
      </section>
    </div>
  );
};

export const Route = createFileRoute("/_app/settings/")({
  component: SettingsPage,
});
