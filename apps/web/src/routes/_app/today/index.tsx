/** `/today`: everything that must be done today — tasks and habits, one list. */

import { useQuery } from "@tanstack/react-query";
import { createFileRoute } from "@tanstack/react-router";
import { useState } from "react";

import { projectsQuery, todayQuery, useCheckInHabit, useCreateTask } from "@/api/queries";
import type { TaskOut } from "@/api/queries";
import { BlockedBadge } from "@/components/blocked-badge";
import { TaskDetail } from "@/components/task-detail";
import { ErrorNote, Field, buttonClass, inputClass, secondaryButtonClass } from "@/components/ui";
import { useLocale, useT } from "@/i18n/locale";
import { combineScheduled, formatDate, formatTime, todayKey } from "@/lib/dates";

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
  const createTask = useCreateTask();
  const [openTaskId, setOpenTaskId] = useState<string | null>(null);

  // Quick capture: a task straight from this page, due/scheduled today or undated.
  const [quickTitle, setQuickTitle] = useState("");
  const [quickProjectId, setQuickProjectId] = useState("");
  const [quickWhen, setQuickWhen] = useState<"due" | "scheduled" | "none">("due");
  const [quickError, setQuickError] = useState<string | null>(null);

  const quickAdd = async () => {
    const title = quickTitle.trim();
    if (title === "") {
      return;
    }
    setQuickError(null);
    const base = { title, project_id: quickProjectId === "" ? null : quickProjectId };
    const body =
      quickWhen === "due"
        ? { ...base, status: "todo" as const, due_date: date }
        : quickWhen === "scheduled"
          ? { ...base, status: "todo" as const, ...combineScheduled(date, "") }
          : { ...base, status: "backlog" as const };
    try {
      await createTask.mutateAsync(body);
      setQuickTitle("");
    } catch (cause) {
      setQuickError(cause instanceof Error ? cause.message : t("errors.saveFailed"));
    }
  };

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
        <BlockedBadge titles={task.blocked_by} />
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

      <section className="flex flex-col gap-3 rounded-lg border border-gray-200 bg-white p-4 dark:border-gray-700 dark:bg-gray-900">
        <h2 className="text-sm font-semibold text-gray-700 dark:text-gray-300">{t("today.quickAdd")}</h2>
        {quickError !== null && <ErrorNote message={quickError} />}
        <div className="flex flex-wrap items-end gap-3">
          <Field label={t("tasks.taskTitle")}>
            <input
              className={`${inputClass} w-64`}
              placeholder={t("today.quickPlaceholder")}
              value={quickTitle}
              onChange={(event) => setQuickTitle(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter") {
                  void quickAdd();
                }
              }}
            />
          </Field>
          <Field label={t("tasks.project")}>
            <select
              className={inputClass}
              value={quickProjectId}
              onChange={(event) => setQuickProjectId(event.target.value)}
            >
              <option value="">{t("tasks.noProject")}</option>
              {projects.data?.map((project) => (
                <option key={project.id} value={project.id}>
                  {project.name}
                </option>
              ))}
            </select>
          </Field>
          <Field label={t("today.quickWhen")}>
            <select
              className={inputClass}
              value={quickWhen}
              onChange={(event) => setQuickWhen(event.target.value as "due" | "scheduled" | "none")}
            >
              <option value="due">{t("today.whenDueToday")}</option>
              <option value="scheduled">{t("today.whenScheduledToday")}</option>
              <option value="none">{t("today.whenNoDate")}</option>
            </select>
          </Field>
          <button
            type="button"
            className={buttonClass}
            disabled={createTask.isPending}
            onClick={() => void quickAdd()}
          >
            {t("common.add")}
          </button>
        </div>
      </section>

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
