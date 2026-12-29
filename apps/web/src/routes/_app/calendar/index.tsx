/** `/calendar`: month and week views of scheduled and due tasks (internal dates). */

import { useQuery } from "@tanstack/react-query";
import { createFileRoute } from "@tanstack/react-router";
import { useMemo, useState } from "react";

import { calendarQuery, projectsQuery } from "@/api/queries";
import { TaskDetail } from "@/components/task-detail";
import { ErrorNote, secondaryButtonClass } from "@/components/ui";
import { useLocale, useT } from "@/i18n/locale";
import {
  dayKeyToDate,
  formatDate,
  localDay,
  monthGrid,
  monthTitle,
  todayKey,
  weekGrid,
  weekdayNames,
} from "@/lib/dates";

const statusColor: Record<string, string> = {
  backlog: "bg-gray-400",
  todo: "bg-sky-500",
  in_progress: "bg-amber-500",
  on_hold: "bg-purple-400",
  done: "bg-green-500",
};

type View = "month" | "week";

const CalendarPage = () => {
  const t = useT();
  const { locale } = useLocale();

  const today = useMemo(() => dayKeyToDate(todayKey()), []);
  const [view, setView] = useState<View>("month");
  const [year, setYear] = useState(today.getFullYear());
  const [month, setMonth] = useState(today.getMonth());
  // Any day inside the displayed week; the grid derives the Monday-first week.
  const [weekAnchor, setWeekAnchor] = useState(todayKey());
  const [openTaskId, setOpenTaskId] = useState<string | null>(null);

  const weeks = useMemo(() => monthGrid(year, month), [year, month]);
  const weekDays = useMemo(() => weekGrid(weekAnchor), [weekAnchor]);

  const days = view === "month" ? weeks.flat() : weekDays;
  const from = days[0] ?? todayKey();
  const to = days[days.length - 1] ?? from;

  const tasks = useQuery(calendarQuery(from, to, new Date().getTimezoneOffset()));
  const projects = useQuery(projectsQuery());

  // Map day key → tasks touching it (scheduled moment or due date).
  const byDay = useMemo(() => {
    const map = new Map<string, typeof tasks.data>();
    for (const task of tasks.data ?? []) {
      const keys = new Set<string>();
      if (task.scheduled_at !== null) {
        keys.add(localDay(task.scheduled_at));
      }
      if (task.due_date !== null) {
        keys.add(task.due_date);
      }
      for (const key of keys) {
        map.set(key, [...(map.get(key) ?? []), task]);
      }
    }
    return map;
  }, [tasks.data]);

  const shift = (delta: number) => {
    if (view === "month") {
      const next = new Date(year, month + delta, 1, 12);
      setYear(next.getFullYear());
      setMonth(next.getMonth());
    } else {
      const next = dayKeyToDate(weekAnchor);
      next.setDate(next.getDate() + delta * 7);
      setWeekAnchor(localDay(next.toISOString()));
    }
  };

  const goToday = () => {
    setYear(today.getFullYear());
    setMonth(today.getMonth());
    setWeekAnchor(todayKey());
  };

  const projectName = (id: string | null) => projects.data?.find((p) => p.id === id)?.name;
  const todayK = todayKey();

  const title =
    view === "month"
      ? monthTitle(year, month, locale)
      : `${formatDate(`${from}T12:00:00`, locale)} – ${formatDate(`${to}T12:00:00`, locale)}`;

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold">{title}</h1>
        <div className="flex flex-wrap items-center gap-2">
          <div className="flex overflow-hidden rounded-md border border-gray-300 dark:border-gray-600">
            {(["month", "week"] as const).map((option) => (
              <button
                key={option}
                type="button"
                onClick={() => setView(option)}
                aria-pressed={view === option}
                className={`px-3 py-2 text-sm font-medium ${
                  view === option
                    ? "bg-indigo-600 text-white"
                    : "text-gray-600 hover:bg-gray-100 dark:text-gray-300 dark:hover:bg-gray-800"
                }`}
              >
                {t(`calendar.${option}`)}
              </button>
            ))}
          </div>
          <button
            type="button"
            className={secondaryButtonClass}
            onClick={() => shift(-1)}
            aria-label={view === "month" ? t("calendar.previous") : t("calendar.previousWeek")}
          >
            ←
          </button>
          <button type="button" className={secondaryButtonClass} onClick={goToday}>
            {t("calendar.today")}
          </button>
          <button
            type="button"
            className={secondaryButtonClass}
            onClick={() => shift(1)}
            aria-label={view === "month" ? t("calendar.next") : t("calendar.nextWeek")}
          >
            →
          </button>
        </div>
      </div>

      {tasks.isError && <ErrorNote message={t("errors.loadFailed")} onRetry={() => void tasks.refetch()} />}

      <div className="grid grid-cols-7 gap-px overflow-hidden rounded-lg border border-gray-200 bg-gray-200 dark:border-gray-700 dark:bg-gray-700">
        {weekdayNames(locale).map((name) => (
          <div key={name} className="bg-gray-50 px-2 py-1 text-center text-xs font-medium text-gray-500 dark:bg-gray-800 dark:text-gray-400">
            {name}
          </div>
        ))}
        {days.map((dayKey) => {
          const date = dayKeyToDate(dayKey);
          // Month view dims days outside the month; the week view shows whole weeks.
          const dimmed = view === "month" && date.getMonth() !== month;
          const dayTasks = byDay.get(dayKey) ?? [];
          return (
            <div
              key={dayKey}
              className={`${view === "week" ? "min-h-32" : "min-h-24"} bg-white p-1.5 dark:bg-gray-900 ${dimmed ? "opacity-40" : ""}`}
            >
              <p
                className={`mb-1 text-right text-xs ${
                  dayKey === todayK
                    ? "font-bold text-indigo-600 dark:text-indigo-400"
                    : "text-gray-400"
                }`}
              >
                {date.getDate()}
              </p>
              <ul className="flex flex-col gap-1">
                {dayTasks.map((task) => (
                  <li key={task.id}>
                    <button
                      type="button"
                      onClick={() => setOpenTaskId(task.id)}
                      className="flex w-full items-center gap-1 truncate rounded bg-gray-100 px-1.5 py-0.5 text-left text-xs hover:bg-indigo-100 dark:bg-gray-800 dark:hover:bg-gray-700"
                      title={[task.title, projectName(task.project_id)].filter(Boolean).join(" · ")}
                    >
                      <span className={`h-1.5 w-1.5 shrink-0 rounded-full ${statusColor[task.status] ?? "bg-gray-400"}`} />
                      <span className="truncate">{task.title}</span>
                      {task.due_date === dayKey && task.scheduled_at === null && (
                        <span className="ml-auto shrink-0 text-gray-400">{t("calendar.due")}</span>
                      )}
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          );
        })}
      </div>

      {tasks.data?.length === 0 && !tasks.isPending && (
        <p className="text-sm text-gray-400">{t(view === "month" ? "calendar.empty" : "calendar.emptyWeek")}</p>
      )}

      {openTaskId !== null && <TaskDetail taskId={openTaskId} onClose={() => setOpenTaskId(null)} />}
    </div>
  );
};

export const Route = createFileRoute("/_app/calendar/")({
  component: CalendarPage,
});
