/**
 * Create or edit a habit in a modal: name, description, color and the schedule
 * preset (daily / weekly on chosen weekdays / monthly on a day of month).
 *
 * In edit mode the form is prefilled from the habit; a schedule change applies
 * to the future only — check-in history and streaks are computed from entries
 * and stay untouched. A rule the presets cannot parse (hand-written via the
 * API) is shown read-only and left unchanged on save (`rrule: null`).
 * The mutation itself is delegated to the parent via `onSubmit`.
 */

import { useState } from "react";

import type { HabitOut } from "@/api/queries";
import { ErrorNote, Field, Modal, buttonClass, inputClass, secondaryButtonClass } from "@/components/ui";
import { useLocale, useT } from "@/i18n/locale";
import { weekdayNames } from "@/lib/dates";
import { buildRrule, parseRrule } from "@/lib/recurrence";
import type { Frequency } from "@/lib/recurrence";

export interface HabitFormValues {
  name: string;
  description: string | null;
  color: string;
  /** null = keep the existing rule (edit mode with a custom, unparseable rule). */
  rrule: string | null;
}

export const HabitForm = ({
  habit,
  onSubmit,
  onClose,
}: {
  habit?: HabitOut;
  onSubmit: (values: HabitFormValues) => Promise<void>;
  onClose: () => void;
}) => {
  const t = useT();
  const { locale } = useLocale();

  const preset = habit !== undefined ? parseRrule(habit.rrule) : null;
  // Create mode always builds a rule; edit mode only when the stored rule is a preset.
  const scheduleEditable = habit === undefined || preset !== null;

  const [name, setName] = useState(habit?.name ?? "");
  const [description, setDescription] = useState(habit?.description ?? "");
  const [color, setColor] = useState(habit?.color ?? "#6366f1");
  const [frequency, setFrequency] = useState<Frequency>(preset?.frequency ?? "daily");
  const [weekdays, setWeekdays] = useState<number[]>(preset?.weekdays ?? [0]);
  const [monthDay, setMonthDay] = useState(preset?.monthDay ?? 1);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const dayNames = weekdayNames(locale);

  const toggleWeekday = (index: number) => {
    setWeekdays((prev) =>
      prev.includes(index) ? prev.filter((d) => d !== index) : [...prev, index].sort(),
    );
  };

  const save = async () => {
    if (name.trim() === "" || (frequency === "weekly" && weekdays.length === 0)) {
      return;
    }
    setSaving(true);
    setError(null);
    const rrule = scheduleEditable
      ? buildRrule(
          frequency === "weekly"
            ? { frequency, weekdays }
            : frequency === "monthly"
              ? { frequency, monthDay }
              : { frequency },
        )
      : null;
    try {
      await onSubmit({
        name: name.trim(),
        description: description.trim() === "" ? null : description.trim(),
        color,
        rrule,
      });
      onClose();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : t("errors.saveFailed"));
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal title={habit !== undefined ? t("habits.editTitle") : t("habits.new")} onClose={onClose}>
      <div className="flex flex-col gap-4">
        {error !== null && <ErrorNote message={error} />}

        <Field label={t("habits.name")}>
          <input
            className={inputClass}
            placeholder={t("habits.namePlaceholder")}
            value={name}
            onChange={(event) => setName(event.target.value)}
            autoFocus
          />
        </Field>

        <Field label={t("habits.description")}>
          <textarea
            className={inputClass}
            rows={2}
            value={description}
            onChange={(event) => setDescription(event.target.value)}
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

        <section className="flex flex-col gap-2">
          <h3 className="text-sm font-semibold text-gray-700 dark:text-gray-300">{t("habits.schedule")}</h3>
          {habit !== undefined && (
            <p className="text-xs text-gray-400">{t("habits.scheduleHint")}</p>
          )}
          {scheduleEditable ? (
            <>
              <div className="grid grid-cols-2 gap-3">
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
            </>
          ) : (
            <p className="text-sm text-gray-500 dark:text-gray-400">
              <code className="rounded bg-gray-100 px-1 dark:bg-gray-800">{habit?.rrule}</code>{" "}
              — {t("habits.customSchedule")}
            </p>
          )}
        </section>

        <div className="flex justify-end gap-2 border-t border-gray-200 pt-4 dark:border-gray-700">
          <button type="button" className={secondaryButtonClass} onClick={onClose}>
            {t("common.cancel")}
          </button>
          <button type="button" className={buttonClass} disabled={saving} onClick={() => void save()}>
            {t("common.save")}
          </button>
        </div>
      </div>
    </Modal>
  );
};
