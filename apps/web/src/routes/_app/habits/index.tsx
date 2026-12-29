/** `/habits`: habit list with check-ins, plus the create form (phase 2). */

import { useQuery } from "@tanstack/react-query";
import { createFileRoute } from "@tanstack/react-router";
import { useState } from "react";

import { habitsQuery, useCreateHabit } from "@/api/queries";
import { HabitCard } from "@/components/habit-card";
import { ErrorNote, Field, buttonClass, inputClass } from "@/components/ui";
import { useLocale, useT } from "@/i18n/locale";
import { weekdayNames } from "@/lib/dates";
import { buildRrule } from "@/lib/recurrence";

const HabitsPage = () => {
  const t = useT();
  const { locale } = useLocale();
  const habits = useQuery(habitsQuery());
  const createHabit = useCreateHabit();

  const [name, setName] = useState("");
  const [frequency, setFrequency] = useState<"daily" | "weekly">("daily");
  const [weekdays, setWeekdays] = useState<number[]>([0]);
  const [color, setColor] = useState("#6366f1");
  const [error, setError] = useState<string | null>(null);

  const dayNames = weekdayNames(locale);

  const toggleWeekday = (index: number) => {
    setWeekdays((prev) =>
      prev.includes(index) ? prev.filter((d) => d !== index) : [...prev, index].sort(),
    );
  };

  const create = async () => {
    if (name.trim() === "") {
      return;
    }
    if (frequency === "weekly" && weekdays.length === 0) {
      return;
    }
    setError(null);
    try {
      await createHabit.mutateAsync({
        name: name.trim(),
        rrule: buildRrule(
          frequency === "daily" ? { frequency } : { frequency, weekdays },
        ),
        color,
      });
      setName("");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : t("errors.saveFailed"));
    }
  };

  return (
    <div className="flex flex-col gap-6">
      <h1 className="text-2xl font-semibold">{t("habits.title")}</h1>

      <section className="flex flex-col gap-3 rounded-lg border border-gray-200 bg-white p-4 dark:border-gray-700 dark:bg-gray-900">
        <h2 className="text-sm font-semibold text-gray-700 dark:text-gray-300">{t("habits.new")}</h2>
        {error !== null && <ErrorNote message={error} />}
        <div className="flex flex-wrap items-end gap-3">
          <Field label={t("habits.name")}>
            <input
              className={`${inputClass} w-64`}
              placeholder={t("habits.namePlaceholder")}
              value={name}
              onChange={(event) => setName(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter") {
                  void create();
                }
              }}
            />
          </Field>
          <Field label={t("habits.schedule")}>
            <select
              className={inputClass}
              value={frequency}
              onChange={(event) => setFrequency(event.target.value as "daily" | "weekly")}
            >
              <option value="daily">{t("habits.daily")}</option>
              <option value="weekly">{t("habits.weekly")}</option>
            </select>
          </Field>
          <Field label={t("categories.color")}>
            <input
              type="color"
              className="h-9 w-14 cursor-pointer rounded border border-gray-300 dark:border-gray-600"
              value={color}
              onChange={(event) => setColor(event.target.value)}
            />
          </Field>
          <button type="button" className={buttonClass} onClick={() => void create()}>
            {t("common.create")}
          </button>
        </div>
        {frequency === "weekly" && (
          <div className="flex flex-wrap items-center gap-1">
            <span className="mr-1 text-xs text-gray-400">{t("habits.onWeekdays")}</span>
            {dayNames.map((dayName, index) => (
              <button
                key={dayName}
                type="button"
                onClick={() => toggleWeekday(index)}
                aria-pressed={weekdays.includes(index)}
                className={`rounded-md border px-2 py-1 text-xs ${
                  weekdays.includes(index)
                    ? "border-indigo-500 bg-indigo-50 text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300"
                    : "border-gray-300 text-gray-500 dark:border-gray-600 dark:text-gray-400"
                }`}
              >
                {dayName}
              </button>
            ))}
          </div>
        )}
      </section>

      {habits.isError && <ErrorNote message={t("errors.loadFailed")} onRetry={() => void habits.refetch()} />}
      {habits.isPending && <p className="text-sm text-gray-400">{t("common.loading")}</p>}
      {habits.data?.length === 0 && (
        <div className="rounded-lg border border-dashed border-gray-300 p-8 text-center dark:border-gray-700">
          <p className="text-gray-500 dark:text-gray-400">{t("habits.empty")}</p>
          <p className="mt-1 text-sm text-gray-400">{t("habits.emptyHint")}</p>
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        {habits.data?.map((habit) => (
          <HabitCard key={habit.id} habit={habit} />
        ))}
      </div>
    </div>
  );
};

export const Route = createFileRoute("/_app/habits/")({
  component: HabitsPage,
});
