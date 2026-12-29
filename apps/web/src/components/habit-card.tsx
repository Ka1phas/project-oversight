/** A habit card: streak, 30-day rate, 14-day history, today's check-in, edit/archive/delete. */

import { useQuery } from "@tanstack/react-query";
import { useState } from "react";

import {
  habitEntriesQuery,
  habitStatsQuery,
  useCheckInHabit,
  useDeleteHabit,
  useUpdateHabit,
} from "@/api/queries";
import type { HabitOut } from "@/api/queries";
import { HabitForm } from "@/components/habit-form";
import { ErrorNote, secondaryButtonClass } from "@/components/ui";
import { useT } from "@/i18n/locale";
import { localDay, todayKey } from "@/lib/dates";

const DAY_MS = 24 * 60 * 60 * 1000;

export const HabitCard = ({ habit }: { habit: HabitOut }) => {
  const t = useT();
  const stats = useQuery(habitStatsQuery(habit.id));
  const entries = useQuery(habitEntriesQuery(habit.id));
  const checkIn = useCheckInHabit();
  const updateHabit = useUpdateHabit();
  const deleteHabit = useDeleteHabit();

  const [editOpen, setEditOpen] = useState(false);

  const today = todayKey();
  const entryByDay = new Map((entries.data ?? []).map((entry) => [entry.entry_date, entry]));
  const todayEntry = entryByDay.get(today);

  const last14 = Array.from({ length: 14 }, (_, i) => {
    const day = new Date(Date.now() - (13 - i) * DAY_MS);
    return localDay(day.toISOString());
  });

  const mark = async (status: "done" | "skipped") => {
    await checkIn.mutateAsync({ habitId: habit.id, body: { entry_date: today, status } });
  };

  const remove = async () => {
    if (window.confirm(t("common.confirmDelete"))) {
      await deleteHabit.mutateAsync(habit.id);
    }
  };

  return (
    <article className="flex flex-col gap-3 rounded-lg border border-gray-200 bg-white p-4 dark:border-gray-700 dark:bg-gray-900">
      <div className="flex items-start justify-between gap-2">
        <div className="flex items-center gap-2">
          <span className="h-3 w-3 rounded-full" style={{ backgroundColor: habit.color }} />
          <h3 className="font-medium text-gray-900 dark:text-gray-100">{habit.name}</h3>
        </div>
        <div className="flex items-center gap-2 text-xs text-gray-400">
          <button
            type="button"
            className="hover:text-gray-600 dark:hover:text-gray-200"
            onClick={() => setEditOpen(true)}
          >
            {t("common.edit")}
          </button>
          <button
            type="button"
            className="hover:text-gray-600 dark:hover:text-gray-200"
            onClick={() => void updateHabit.mutateAsync({ id: habit.id, body: { archived: true } })}
          >
            {t("habits.archive")}
          </button>
          <button type="button" className="hover:text-red-600" onClick={() => void remove()}>
            ✕
          </button>
        </div>
      </div>

      {habit.description !== null && (
        <p className="text-sm text-gray-500 dark:text-gray-400">{habit.description}</p>
      )}

      {stats.isError || entries.isError ? (
        <ErrorNote message={t("errors.loadFailed")} />
      ) : (
        <div className="flex flex-wrap items-center gap-4 text-sm">
          <span className="font-medium text-gray-800 dark:text-gray-100">
            🔥 {stats.data?.current_streak ?? 0} {t("habits.dayStreak")}
          </span>
          <span className="text-xs text-gray-400">
            {t("habits.bestStreak")}: {stats.data?.longest_streak ?? 0} · {t("habits.completion")}:{" "}
            {Math.round((stats.data?.completion_rate_30d ?? 0) * 100)}%
          </span>
        </div>
      )}

      <div>
        <p className="mb-1 text-xs text-gray-400">{t("habits.history")}</p>
        <div className="flex gap-1">
          {last14.map((day) => {
            const entry = entryByDay.get(day);
            const color =
              entry?.status === "done"
                ? "bg-green-500"
                : entry?.status === "skipped"
                  ? "bg-gray-400"
                  : "bg-gray-200 dark:bg-gray-700";
            return (
              <span
                key={day}
                className={`h-4 w-4 rounded-sm ${color} ${day === today ? "ring-2 ring-indigo-400" : ""}`}
                title={`${day}${entry ? ` · ${t(`habits.${entry.status}`)}` : ""}`}
              />
            );
          })}
        </div>
      </div>

      <div className="flex items-center gap-2 border-t border-gray-100 pt-3 dark:border-gray-800">
        <span className="mr-auto text-xs text-gray-400">
          {t("habits.today")}
          {todayEntry !== undefined && ` · ${t(`habits.${todayEntry.status}`)}`}
        </span>
        <button
          type="button"
          className={secondaryButtonClass}
          disabled={checkIn.isPending}
          onClick={() => void mark("skipped")}
        >
          {t("habits.skipped")}
        </button>
        <button
          type="button"
          className="rounded-md bg-green-600 px-3 py-2 text-sm font-medium text-white hover:bg-green-700 disabled:opacity-50"
          disabled={checkIn.isPending}
          onClick={() => void mark("done")}
        >
          {t("habits.done")}
        </button>
      </div>

      {editOpen && (
        <HabitForm
          habit={habit}
          onClose={() => setEditOpen(false)}
          onSubmit={async (values) => {
            await updateHabit.mutateAsync({
              id: habit.id,
              body: {
                name: values.name,
                description: values.description,
                color: values.color,
                // null keeps a custom rule the presets cannot parse.
                ...(values.rrule !== null ? { rrule: values.rrule } : {}),
              },
            });
          }}
        />
      )}
    </article>
  );
};
