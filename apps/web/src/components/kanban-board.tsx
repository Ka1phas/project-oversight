/**
 * The kanban board: one column per task status, drag-and-drop between and within
 * columns. Positions are fractional, so a move rewrites one row: dropping before a
 * card takes the midpoint between it and its predecessor, dropping on a column's empty
 * space appends after its last card.
 */

import { useState } from "react";
import type { DragEvent } from "react";

import { taskStatuses, useCreateTask, useMoveTask } from "@/api/queries";
import type { TaskOut, TaskStatus } from "@/api/queries";
import { ErrorNote, inputClass } from "@/components/ui";
import { useLocale, useT } from "@/i18n/locale";
import { formatDate } from "@/lib/dates";

const priorityColor: Record<string, string> = {
  high: "bg-red-500",
  medium: "bg-amber-500",
  low: "bg-sky-500",
  none: "bg-gray-300 dark:bg-gray-600",
};

interface DropTarget {
  status: TaskStatus;
  beforeId: string | null;
}

export const KanbanBoard = ({
  tasks,
  projectId,
  onOpenTask,
}: {
  tasks: TaskOut[];
  projectId?: string;
  onOpenTask: (taskId: string) => void;
}) => {
  const t = useT();
  const { locale } = useLocale();
  const moveTask = useMoveTask();
  const createTask = useCreateTask();

  const [draggingId, setDraggingId] = useState<string | null>(null);
  const [dropTarget, setDropTarget] = useState<DropTarget | null>(null);
  const [newTitles, setNewTitles] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);

  const byStatus = (status: TaskStatus) =>
    tasks.filter((task) => task.status === status).sort((a, b) => a.position - b.position);

  const move = async (target: DropTarget) => {
    if (draggingId === null) {
      return;
    }
    const dragged = tasks.find((task) => task.id === draggingId);
    setDraggingId(null);
    setDropTarget(null);
    if (dragged === undefined) {
      return;
    }
    const column = byStatus(target.status).filter((task) => task.id !== draggingId);
    let position: number;
    if (target.beforeId === null) {
      const last = column[column.length - 1];
      position = last === undefined ? 1 : last.position + 1;
    } else {
      const index = column.findIndex((task) => task.id === target.beforeId);
      const before = column[index];
      const prev = column[index - 1];
      if (before === undefined) {
        return;
      }
      position = prev === undefined ? before.position - 1 : (prev.position + before.position) / 2;
    }
    if (dragged.status === target.status && Math.abs(dragged.position - position) < 1e-9) {
      return;
    }
    setError(null);
    try {
      await moveTask.mutateAsync({ id: draggingId, status: target.status, position });
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : t("errors.saveFailed"));
    }
  };

  const onDragStart = (event: DragEvent, taskId: string) => {
    setDraggingId(taskId);
    event.dataTransfer.setData("text/plain", taskId);
    event.dataTransfer.effectAllowed = "move";
  };

  const onColumnDragOver = (event: DragEvent, status: TaskStatus) => {
    event.preventDefault();
    event.dataTransfer.dropEffect = "move";
    if (dropTarget?.status !== status || dropTarget.beforeId !== null) {
      setDropTarget({ status, beforeId: null });
    }
  };

  const onCardDragOver = (event: DragEvent, status: TaskStatus, taskId: string) => {
    event.preventDefault();
    event.stopPropagation();
    event.dataTransfer.dropEffect = "move";
    setDropTarget({ status, beforeId: taskId });
  };

  const addTask = async (status: TaskStatus) => {
    const title = (newTitles[status] ?? "").trim();
    if (title === "") {
      return;
    }
    setError(null);
    try {
      await createTask.mutateAsync({
        title,
        status,
        project_id: projectId ?? null,
      });
      setNewTitles((prev) => ({ ...prev, [status]: "" }));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : t("errors.saveFailed"));
    }
  };

  return (
    <div className="flex flex-col gap-3">
      {error !== null && <ErrorNote message={error} />}
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
        {taskStatuses.map((status) => {
          const column = byStatus(status);
          const isTarget = dropTarget?.status === status;
          return (
            <section
              key={status}
              className={`flex min-h-40 flex-col rounded-lg border p-2 ${
                isTarget
                  ? "border-indigo-400 bg-indigo-50 dark:border-indigo-500 dark:bg-indigo-950"
                  : "border-gray-200 bg-gray-100 dark:border-gray-700 dark:bg-gray-900"
              }`}
              onDragOver={(event) => onColumnDragOver(event, status)}
              onDrop={(event) => {
                event.preventDefault();
                void move({ status, beforeId: null });
              }}
            >
              <h3 className="mb-2 flex items-center justify-between px-1 text-xs font-semibold uppercase tracking-wide text-gray-500 dark:text-gray-400">
                {t(`taskStatus.${status}`)}
                <span className="rounded-full bg-gray-200 px-1.5 text-gray-600 dark:bg-gray-700 dark:text-gray-300">
                  {column.length}
                </span>
              </h3>
              <div className="flex flex-1 flex-col gap-2">
                {column.map((task) => (
                  <article
                    key={task.id}
                    draggable
                    onDragStart={(event) => onDragStart(event, task.id)}
                    onDragEnd={() => {
                      setDraggingId(null);
                      setDropTarget(null);
                    }}
                    onDragOver={(event) => onCardDragOver(event, status, task.id)}
                    onDrop={(event) => {
                      event.preventDefault();
                      event.stopPropagation();
                      void move({ status, beforeId: task.id });
                    }}
                    onClick={() => onOpenTask(task.id)}
                    className={`cursor-pointer rounded-md border border-gray-200 bg-white p-3 shadow-sm hover:border-indigo-300 dark:border-gray-700 dark:bg-gray-800 ${
                      draggingId === task.id ? "opacity-40" : ""
                    } ${dropTarget?.beforeId === task.id ? "ring-2 ring-indigo-400" : ""}`}
                  >
                    <div className="flex items-start gap-2">
                      <span
                        className={`mt-1.5 h-2 w-2 shrink-0 rounded-full ${priorityColor[task.priority] ?? priorityColor.none}`}
                        title={t(`priority.${task.priority}`)}
                      />
                      <p className="flex-1 text-sm font-medium text-gray-800 dark:text-gray-100">{task.title}</p>
                    </div>
                    {task.due_date !== null && (
                      <p className="mt-1 pl-4 text-xs text-gray-400">
                        {t("calendar.due")}: {formatDate(task.due_date, locale)}
                      </p>
                    )}
                  </article>
                ))}
                <div className="mt-auto flex gap-1 pt-1">
                  <input
                    className={`${inputClass} py-1 text-xs`}
                    placeholder={t("tasks.new")}
                    value={newTitles[status] ?? ""}
                    onChange={(event) =>
                      setNewTitles((prev) => ({ ...prev, [status]: event.target.value }))
                    }
                    onKeyDown={(event) => {
                      if (event.key === "Enter") {
                        void addTask(status);
                      }
                    }}
                  />
                  <button
                    type="button"
                    className="rounded-md border border-gray-300 px-2 text-sm text-gray-500 hover:bg-gray-50 dark:border-gray-600 dark:hover:bg-gray-800"
                    onClick={() => void addTask(status)}
                    aria-label={t("tasks.new")}
                  >
                    +
                  </button>
                </div>
              </div>
            </section>
          );
        })}
      </div>
    </div>
  );
};
