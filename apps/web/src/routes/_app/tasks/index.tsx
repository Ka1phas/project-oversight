/** `/tasks`: the global task list with filters, plus quick creation. */

import { useQuery } from "@tanstack/react-query";
import { createFileRoute } from "@tanstack/react-router";
import { useState } from "react";

import {
  projectsQuery,
  taskPriorities,
  taskStatuses,
  tasksQuery,
  useCreateTask,
} from "@/api/queries";
import type { TaskPriority, TaskStatus } from "@/api/queries";
import { BlockedBadge } from "@/components/blocked-badge";
import { TaskDetail } from "@/components/task-detail";
import { ErrorNote, buttonClass, inputClass, secondaryButtonClass } from "@/components/ui";
import { useLocale, useT } from "@/i18n/locale";
import { formatDate } from "@/lib/dates";

const TasksPage = () => {
  const t = useT();
  const { locale } = useLocale();

  const [filterProject, setFilterProject] = useState("");
  const [filterStatus, setFilterStatus] = useState("");
  const [showSeries, setShowSeries] = useState(false);
  const [openTaskId, setOpenTaskId] = useState<string | null>(null);

  const filters = {
    projectId: filterProject === "" ? undefined : filterProject,
    status: filterStatus === "" ? undefined : (filterStatus as TaskStatus),
    includeTemplates: showSeries,
  };
  const tasks = useQuery(tasksQuery(filters));
  const projects = useQuery(projectsQuery());
  const createTask = useCreateTask();

  // Series view: only templates; normal view: the API already hides them.
  const visibleTasks = showSeries
    ? (tasks.data ?? []).filter((task) => task.recurrence_rule_id !== null)
    : (tasks.data ?? []);

  const [newTitle, setNewTitle] = useState("");
  const [newProject, setNewProject] = useState("");
  const [newStatus, setNewStatus] = useState<TaskStatus>("todo");
  const [newPriority, setNewPriority] = useState<TaskPriority>("none");
  const [error, setError] = useState<string | null>(null);

  const projectName = (id: string | null) =>
    id === null ? t("tasks.standalone") : (projects.data?.find((p) => p.id === id)?.name ?? "…");

  const addTask = async () => {
    if (newTitle.trim() === "") {
      return;
    }
    setError(null);
    try {
      await createTask.mutateAsync({
        title: newTitle.trim(),
        project_id: newProject === "" ? null : newProject,
        status: newStatus,
        priority: newPriority,
      });
      setNewTitle("");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : t("errors.saveFailed"));
    }
  };

  return (
    <div className="flex flex-col gap-4">
      <h1 className="text-2xl font-semibold">{t("tasks.title")}</h1>

      <div className="flex flex-wrap items-center gap-2 rounded-lg border border-gray-200 bg-white p-3 dark:border-gray-700 dark:bg-gray-900">
        <input
          className={`${inputClass} max-w-xs`}
          placeholder={t("tasks.titlePlaceholder")}
          value={newTitle}
          onChange={(event) => setNewTitle(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter") {
              void addTask();
            }
          }}
        />
        <select className={inputClass} value={newProject} onChange={(event) => setNewProject(event.target.value)} aria-label={t("tasks.project")}>
          <option value="">{t("tasks.noProject")}</option>
          {projects.data?.map((p) => (
            <option key={p.id} value={p.id}>
              {p.name}
            </option>
          ))}
        </select>
        <select className={inputClass} value={newStatus} onChange={(event) => setNewStatus(event.target.value as TaskStatus)} aria-label={t("tasks.status")}>
          {taskStatuses.map((s) => (
            <option key={s} value={s}>
              {t(`taskStatus.${s}`)}
            </option>
          ))}
        </select>
        <select className={inputClass} value={newPriority} onChange={(event) => setNewPriority(event.target.value as TaskPriority)} aria-label={t("tasks.priority")}>
          {taskPriorities.map((p) => (
            <option key={p} value={p}>
              {t(`priority.${p}`)}
            </option>
          ))}
        </select>
        <button type="button" className={buttonClass} onClick={() => void addTask()}>
          {t("tasks.new")}
        </button>
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <select className={inputClass} value={filterProject} onChange={(event) => setFilterProject(event.target.value)} aria-label={t("tasks.filterProject")}>
          <option value="">{t("tasks.allProjects")}</option>
          {projects.data?.map((p) => (
            <option key={p.id} value={p.id}>
              {p.name}
            </option>
          ))}
        </select>
        <select className={inputClass} value={filterStatus} onChange={(event) => setFilterStatus(event.target.value)} aria-label={t("tasks.filterStatus")}>
          <option value="">{t("tasks.allStatuses")}</option>
          {taskStatuses.map((s) => (
            <option key={s} value={s}>
              {t(`taskStatus.${s}`)}
            </option>
          ))}
        </select>
        <button
          type="button"
          className={secondaryButtonClass}
          onClick={() => setShowSeries((prev) => !prev)}
          aria-pressed={showSeries}
        >
          {showSeries ? t("recurrence.hideSeries") : t("recurrence.showSeries")}
        </button>
      </div>

      {error !== null && <ErrorNote message={error} />}
      {tasks.isError && <ErrorNote message={t("errors.loadFailed")} onRetry={() => void tasks.refetch()} />}
      {tasks.isPending && <p className="text-sm text-gray-400">{t("common.loading")}</p>}
      {visibleTasks.length === 0 && !tasks.isPending && <p className="text-sm text-gray-400">{t("tasks.empty")}</p>}

      <ul className="flex flex-col gap-2">
        {visibleTasks.map((task) => (
          <li key={task.id}>
            <button
              type="button"
              onClick={() => setOpenTaskId(task.id)}
              className="flex w-full items-center gap-3 rounded-lg border border-gray-200 bg-white px-4 py-3 text-left shadow-sm hover:border-indigo-300 dark:border-gray-700 dark:bg-gray-900"
            >
              <span
                className={`h-2 w-2 shrink-0 rounded-full ${
                  task.priority === "high"
                    ? "bg-red-500"
                    : task.priority === "medium"
                      ? "bg-amber-500"
                      : task.priority === "low"
                        ? "bg-sky-500"
                        : "bg-gray-300 dark:bg-gray-600"
                }`}
              />
              <span className="flex-1 truncate text-sm font-medium text-gray-800 dark:text-gray-100">
                {task.title}
              </span>
              <BlockedBadge titles={task.blocked_by} />
              <span className="hidden text-xs text-gray-400 sm:inline">{projectName(task.project_id)}</span>
              {task.recurrence_rule_id !== null && (
                <span className="rounded-full bg-purple-100 px-2 py-0.5 text-xs text-purple-700 dark:bg-purple-950 dark:text-purple-300">
                  {t("recurrence.series")}
                </span>
              )}
              <span className="rounded-full bg-gray-100 px-2 py-0.5 text-xs text-gray-600 dark:bg-gray-800 dark:text-gray-300">
                {t(`taskStatus.${task.status}`)}
              </span>
              {task.due_date !== null && (
                <span className="text-xs text-gray-400">{formatDate(task.due_date, locale)}</span>
              )}
            </button>
          </li>
        ))}
      </ul>

      {openTaskId !== null && <TaskDetail taskId={openTaskId} onClose={() => setOpenTaskId(null)} />}
    </div>
  );
};

export const Route = createFileRoute("/_app/tasks/")({
  component: TasksPage,
});
