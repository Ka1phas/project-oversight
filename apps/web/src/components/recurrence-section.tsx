/**
 * The recurrence section of the task detail modal (phase 2).
 *
 * Three states: a normal task can be made a series template (preset → rrule);
 * a template shows its rule summary and can stop the series; an instance shows
 * a badge. Completing instances (and thus spawning) happens server-side on any
 * transition to "done" — this section only manages the rule.
 */

import { useQuery } from "@tanstack/react-query";
import { useState } from "react";

import {
  recurrenceRuleQuery,
  useClearRecurrence,
  useSetRecurrence,
} from "@/api/queries";
import type { TaskOut } from "@/api/queries";
import { ErrorNote, Field, buttonClass, inputClass, secondaryButtonClass } from "@/components/ui";
import { useLocale, useT } from "@/i18n/locale";
import { formatDate, todayKey, weekdayNames } from "@/lib/dates";
import { buildRrule, parseRrule } from "@/lib/recurrence";
import type { Frequency } from "@/lib/recurrence";

export const RecurrenceSection = ({
  task,
  onSeriesChanged,
}: {
  task: TaskOut;
  onSeriesChanged?: () => void;
}) => {
  const t = useT();
  const { locale } = useLocale();

  const rule = useQuery({
    ...recurrenceRuleQuery(task.recurrence_rule_id ?? ""),
    enabled: task.recurrence_rule_id !== null,
  });

  const setRecurrence = useSetRecurrence();
  const clearRecurrence = useClearRecurrence();

  const [frequency, setFrequency] = useState<Frequency>("weekly");
  const [weekdays, setWeekdays] = useState<number[]>([0]);
  const [monthDay, setMonthDay] = useState(1);
  const [startDate, setStartDate] = useState(todayKey());
  const [error, setError] = useState<string | null>(null);
  const [createdFor, setCreatedFor] = useState<string | null>(null);

  const dayNames = weekdayNames(locale);

  if (task.recurrence_parent_id !== null) {
    return (
      <section>
        <h3 className="mb-2 text-sm font-semibold text-gray-700 dark:text-gray-300">{t("recurrence.title")}</h3>
        <span className="rounded-full bg-purple-100 px-2 py-0.5 text-xs text-purple-700 dark:bg-purple-950 dark:text-purple-300">
          {t("recurrence.series")}
        </span>
      </section>
    );
  }

  if (task.recurrence_rule_id !== null) {
    const preset = rule.data !== undefined ? parseRrule(rule.data.rrule) : null;
    const summary =
      preset === null
        ? (rule.data?.rrule ?? "")
        : [
            t(`recurrence.${preset.frequency}`),
            preset.weekdays !== undefined && preset.weekdays.length > 0
              ? preset.weekdays.map((index) => dayNames[index]).join(", ")
              : null,
            preset.monthDay !== undefined ? `${t("recurrence.monthDay")} ${preset.monthDay}` : null,
          ]
            .filter(Boolean)
            .join(" · ");

    const stop = async () => {
      setError(null);
      try {
        await clearRecurrence.mutateAsync(task.id);
        onSeriesChanged?.();
      } catch (cause) {
        setError(cause instanceof Error ? cause.message : t("errors.saveFailed"));
      }
    };

    return (
      <section>
        <h3 className="mb-2 text-sm font-semibold text-gray-700 dark:text-gray-300">{t("recurrence.title")}</h3>
        {error !== null && <ErrorNote message={error} />}
        <p className="mb-1 text-sm text-gray-600 dark:text-gray-300">{summary}</p>
        {rule.data !== undefined && (
          <p className="mb-2 text-xs text-gray-400">
            {t("recurrence.startDate")}: {formatDate(rule.data.start_date, locale)}
          </p>
        )}
        <p className="mb-2 text-xs text-gray-400">{t("recurrence.templateHint")}</p>
        <button
          type="button"
          className={secondaryButtonClass}
          disabled={clearRecurrence.isPending}
          onClick={() => void stop()}
        >
          {t("recurrence.remove")}
        </button>
      </section>
    );
  }

  const toggleWeekday = (index: number) => {
    setWeekdays((prev) =>
      prev.includes(index) ? prev.filter((d) => d !== index) : [...prev, index].sort(),
    );
  };

  const makeRecurring = async () => {
    if (startDate === "" || (frequency === "weekly" && weekdays.length === 0)) {
      return;
    }
    setError(null);
    setCreatedFor(null);
    const preset =
      frequency === "weekly"
        ? { frequency, weekdays }
        : frequency === "monthly"
          ? { frequency, monthDay }
          : { frequency };
    try {
      const result = await setRecurrence.mutateAsync({
        taskId: task.id,
        body: { rrule: buildRrule(preset), start_date: startDate },
      });
      if (result.spawned?.scheduled_at != null) {
        setCreatedFor(formatDate(result.spawned.scheduled_at, locale));
      }
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : t("errors.saveFailed"));
    }
  };

  return (
    <section>
      <h3 className="mb-2 text-sm font-semibold text-gray-700 dark:text-gray-300">{t("recurrence.title")}</h3>
      {error !== null && <ErrorNote message={error} />}
      {createdFor !== null && (
        <p className="mb-2 text-sm text-green-600 dark:text-green-400">
          {t("recurrence.instanceCreated")} {createdFor}
        </p>
      )}
      <div className="flex flex-col gap-3">
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
          <Field label={t("recurrence.frequency")}>
            <select
              className={inputClass}
              value={frequency}
              onChange={(event) => setFrequency(event.target.value as Frequency)}
            >
              <option value="daily">{t("recurrence.daily")}</option>
              <option value="weekly">{t("recurrence.weekly")}</option>
              <option value="monthly">{t("recurrence.monthly")}</option>
            </select>
          </Field>
          <Field label={t("recurrence.startDate")}>
            <input
              type="date"
              className={inputClass}
              value={startDate}
              onChange={(event) => setStartDate(event.target.value)}
            />
          </Field>
          {frequency === "monthly" && (
            <Field label={t("recurrence.monthDay")}>
              <input
                type="number"
                min={1}
                max={31}
                className={inputClass}
                value={monthDay}
                onChange={(event) => setMonthDay(Number.parseInt(event.target.value, 10) || 1)}
              />
            </Field>
          )}
        </div>
        {frequency === "weekly" && (
          <div className="flex flex-wrap items-center gap-1">
            <span className="mr-1 text-xs text-gray-400">{t("recurrence.weekdays")}</span>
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
        <div>
          <button
            type="button"
            className={buttonClass}
            disabled={setRecurrence.isPending}
            onClick={() => void makeRecurring()}
          >
            {t("recurrence.makeRecurring")}
          </button>
        </div>
      </div>
    </section>
  );
};
