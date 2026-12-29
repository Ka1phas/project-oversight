/** `/calendar`: the month view of scheduled and due tasks (internal dates). */

import { useQuery } from "@tanstack/react-query";
import { createFileRoute } from "@tanstack/react-router";
import { useMemo, useState } from "react";

import { calendarQuery, projectsQuery } from "@/api/queries";
import { TaskDetail } from "@/components/task-detail";
import { ErrorNote, secondaryButtonClass } from "@/components/ui";
import { useLocale, useT } from "@/i18n/locale";
import { dayKeyToDate, localDay, monthGrid, monthTitle, todayKey, weekdayNames } from "@/lib/dates";

const statusColor: Record<string, string> = {
  backlog: "bg-gray-400",
  todo: "bg-sky-500",
  in_progress: "bg-amber-500",
  on_hold: "bg-purple-400",
  done: "bg-green-500",
};

const CalendarPage = () => {
  const t = useT();
  const { locale } = useLocale();

  const today = useMemo(() => dayKeyToDate(todayKey()), []);
  const [year, setYear] = useState(today.getFullYear());
  const [month, setMonth] = useState(today.getMonth());
  const [openTaskId, setOpenTaskId] = useState<string | null>(null);

  const weeks = useMemo(() => monthGrid(year, month), [year, month]);
  const from = weeks[0]?.[0] ?? todayKey();
  const lastWeek = weeks[weeks.length - 1] ?? [];
  const to = lastWeek[lastWeek.length - 1] ?? from;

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
    const next = new Date(year, month + delta, 1, 12);
    setYear(next.getFullYear());
    setMonth(next.getMonth());
  };

  const goToday = () => {
    setYear(today.getFullYear());
    setMonth(today.getMonth());
  };

  const projectName = (id: string | null) => projects.data?.find((p) => p.id === id)?.name;
  const todayK = todayKey();

  return (
    <div className="flex flex-col gap-4">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold">{monthTitle(year, month, locale)}</h1>
        <div className="flex gap-2">
          <button type="button" className={secondaryButtonClass} onClick={() => shift(-1)} aria-label={t("calendar.previous")}>
            ←
          </button>
          <button type="button" className={secondaryButtonClass} onClick={goToday}>
            {t("calendar.today")}
          </button>
          <button type="button" className={secondaryButtonClass} onClick={() => shift(1)} aria-label={t("calendar.next")}>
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
        {weeks.flat().map((dayKey) => {
          const date = dayKeyToDate(dayKey);
          const inMonth = date.getMonth() === month;
          const dayTasks = byDay.get(dayKey) ?? [];
          return (
            <div
              key={dayKey}
              className={`min-h-24 bg-white p-1.5 dark:bg-gray-900 ${inMonth ? "" : "opacity-40"}`}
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
        <p className="text-sm text-gray-400">{t("calendar.empty")}</p>
      )}

      {openTaskId !== null && <TaskDetail taskId={openTaskId} onClose={() => setOpenTaskId(null)} />}
    </div>
  );
};

export const Route = createFileRoute("/_app/calendar/")({
  component: CalendarPage,
});
