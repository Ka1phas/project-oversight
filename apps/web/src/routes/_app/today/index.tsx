/** `/today`: everything that must be done today — tasks and habits, one list. */

import { useQuery } from "@tanstack/react-query";
import { createFileRoute } from "@tanstack/react-router";
import { useState } from "react";

import { projectsQuery, todayQuery, useCheckInHabit } from "@/api/queries";
import type { TaskOut } from "@/api/queries";
import { TaskDetail } from "@/components/task-detail";
import { ErrorNote, secondaryButtonClass } from "@/components/ui";
import { useLocale, useT } from "@/i18n/locale";
import { formatDate, formatTime, todayKey } from "@/lib/dates";

const priorityDot: Record<string, string> = {
  high: "bg-red-500",
  medium: "bg-amber-500",
  low: "bg-sky-500",
  none: "bg-gray-300 dark:bg-gray-600",
};

const TodayPage = () => {
  const t = useT();
  const { locale } = useLocale();

  // The client's local today and its JS UTC offset, so the server groups by the
  // user's day rather than the server's.
  const date = todayKey();
  const utcOffset = new Date().getTimezoneOffset();
  const today = useQuery(todayQuery(date, utcOffset));
  const projects = useQuery(projectsQuery());
  const checkIn = useCheckInHabit();
  const [openTaskId, setOpenTaskId] = useState<string | null>(null);

  const projectName = (id: string | null) => projects.data?.find((p) => p.id === id)?.name;

  const taskRow = (task: TaskOut, meta: string, metaClass = "text-gray-400") => (
    <li key={task.id}>
      <button
        type="button"
        onClick={() => setOpenTaskId(task.id)}
        className="flex w-full items-center gap-3 rounded-lg border border-gray-200 bg-white px-4 py-3 text-left shadow-sm hover:border-indigo-300 dark:border-gray-700 dark:bg-gray-900"
      >
        <span className={`h-2 w-2 shrink-0 rounded-full ${priorityDot[task.priority] ?? priorityDot.none}`} />
        <span className="flex-1 truncate text-sm font-medium text-gray-800 dark:text-gray-100">
          {task.title}
        </span>
        {task.recurrence_parent_id !== null && (
          <span className="rounded-full bg-purple-100 px-2 py-0.5 text-xs text-purple-700 dark:bg-purple-950 dark:text-purple-300">
            {t("recurrence.series")}
          </span>
        )}
        <span className="hidden text-xs text-gray-400 sm:inline">{projectName(task.project_id)}</span>
        <span className={`text-xs ${metaClass}`}>{meta}</span>
      </button>
    </li>
  );

  const data = today.data;
  const isEmpty =
    data !== undefined &&
    data.overdue.length === 0 &&
    data.scheduled_today.length === 0 &&
    data.due_today.length === 0 &&
    data.habits.length === 0;

  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-2xl font-semibold">{t("today.title")}</h1>
        <p className="mt-1 text-sm text-gray-400">{formatDate(`${date}T12:00:00`, locale)}</p>
      </div>

      {today.isError && <ErrorNote message={t("errors.loadFailed")} onRetry={() => void today.refetch()} />}
      {today.isPending && <p className="text-sm text-gray-400">{t("common.loading")}</p>}

      {isEmpty && (
        <div className="rounded-lg border border-dashed border-gray-300 p-8 text-center dark:border-gray-700">
          <p className="text-gray-500 dark:text-gray-400">{t("today.empty")}</p>
          <p className="mt-1 text-sm text-gray-400">{t("today.emptyHint")}</p>
        </div>
      )}

      {data !== undefined && data.overdue.length > 0 && (
        <section className="flex flex-col gap-2">
          <h2 className="text-sm font-semibold text-red-600 dark:text-red-400">{t("today.overdue")}</h2>
          <ul className="flex flex-col gap-2">
            {data.overdue.map((task) =>
              taskRow(task, `${t("calendar.due")}: ${formatDate(task.due_date ?? "", locale)}`, "text-red-500"),
            )}
          </ul>
        </section>
      )}

      {data !== undefined && data.scheduled_today.length > 0 && (
        <section className="flex flex-col gap-2">
          <h2 className="text-sm font-semibold text-gray-700 dark:text-gray-300">{t("today.scheduled")}</h2>
          <ul className="flex flex-col gap-2">
            {data.scheduled_today.map((task) =>
              taskRow(
                task,
                task.scheduled_all_day
                  ? t("today.allDay")
                  : task.scheduled_at !== null
                    ? formatTime(task.scheduled_at, locale)
                    : "",
              ),
            )}
          </ul>
        </section>
      )}

      {data !== undefined && data.due_today.length > 0 && (
        <section className="flex flex-col gap-2">
          <h2 className="text-sm font-semibold text-gray-700 dark:text-gray-300">{t("today.dueToday")}</h2>
          <ul className="flex flex-col gap-2">
            {data.due_today.map((task) => taskRow(task, t("calendar.due")))}
          </ul>
        </section>
      )}

      {data !== undefined && data.habits.length > 0 && (
        <section className="flex flex-col gap-2">
          <h2 className="text-sm font-semibold text-gray-700 dark:text-gray-300">{t("today.habits")}</h2>
          <ul className="flex flex-col gap-2">
            {data.habits.map(({ habit, entry }) => (
              <li
                key={habit.id}
                className="flex items-center gap-3 rounded-lg border border-gray-200 bg-white px-4 py-3 shadow-sm dark:border-gray-700 dark:bg-gray-900"
              >
                <span className="h-3 w-3 shrink-0 rounded-full" style={{ backgroundColor: habit.color }} />
                <span className="flex-1 truncate text-sm font-medium text-gray-800 dark:text-gray-100">
                  {habit.name}
                </span>
                {entry !== null && (
                  <span
                    className={`rounded-full px-2 py-0.5 text-xs ${
                      entry.status === "done"
                        ? "bg-green-100 text-green-700 dark:bg-green-950 dark:text-green-300"
                        : "bg-gray-100 text-gray-600 dark:bg-gray-800 dark:text-gray-300"
                    }`}
                  >
                    {t(`habits.${entry.status}`)}
                  </span>
                )}
                <button
                  type="button"
                  className={secondaryButtonClass}
                  disabled={checkIn.isPending}
                  onClick={() =>
                    void checkIn.mutateAsync({
                      habitId: habit.id,
                      body: { entry_date: date, status: "skipped" },
                    })
                  }
                >
                  {t("habits.skipped")}
                </button>
                <button
                  type="button"
                  className="rounded-md bg-green-600 px-3 py-2 text-sm font-medium text-white hover:bg-green-700 disabled:opacity-50"
                  disabled={checkIn.isPending}
                  onClick={() =>
                    void checkIn.mutateAsync({
                      habitId: habit.id,
                      body: { entry_date: date, status: "done" },
                    })
                  }
                >
                  {t("habits.done")}
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}

      {openTaskId !== null && <TaskDetail taskId={openTaskId} onClose={() => setOpenTaskId(null)} />}
    </div>
  );
};

export const Route = createFileRoute("/_app/today/")({
  component: TodayPage,
  staticData: { landing: true },
});
