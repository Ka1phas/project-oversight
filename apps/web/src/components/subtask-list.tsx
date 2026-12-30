/** The subtask checklist (issue #12): progress counter, toggle rows, add input.

Presentational — the task detail wires it to `subtasksQuery` and the task
mutations. Subtasks are one level deep and live only inside this checklist.
*/

import { useState } from "react";

import { inputClass, secondaryButtonClass } from "@/components/ui";
import { useT } from "@/i18n/locale";

export interface SubtaskItem {
  id: string;
  title: string;
  status: string;
}

export const SubtaskList = ({
  items,
  onToggle,
  onDelete,
  onAdd,
  busyId = null,
}: {
  items: SubtaskItem[];
  onToggle: (id: string, done: boolean) => void;
  onDelete: (id: string) => void;
  onAdd: (title: string) => void;
  /** Id of the row whose mutation is in flight; its controls stay disabled. */
  busyId?: string | null;
}) => {
  const t = useT();
  const [newTitle, setNewTitle] = useState("");
  const done = items.filter((item) => item.status === "done").length;

  const add = () => {
    if (newTitle.trim() === "") {
      return;
    }
    onAdd(newTitle.trim());
    setNewTitle("");
  };

  return (
    <div className="flex flex-col gap-2">
      {items.length > 0 && (
        <p className="text-xs text-gray-500 dark:text-gray-400">
          {done}/{items.length} {t("tasks.subtasksDone")}
        </p>
      )}
      <ul className="flex flex-col gap-1">
        {items.map((item) => (
          <li key={item.id} className="flex items-center gap-2">
            <input
              type="checkbox"
              className="h-4 w-4 shrink-0 accent-indigo-600"
              checked={item.status === "done"}
              disabled={busyId === item.id}
              onChange={() => onToggle(item.id, item.status !== "done")}
              aria-label={item.title}
            />
            <span
              className={`flex-1 text-sm ${
                item.status === "done"
                  ? "text-gray-400 line-through dark:text-gray-500"
                  : "text-gray-800 dark:text-gray-200"
              }`}
            >
              {item.title}
            </span>
            <button
              type="button"
              className="text-xs text-gray-400 hover:text-red-600"
              onClick={() => onDelete(item.id)}
              disabled={busyId === item.id}
              aria-label={t("common.delete")}
            >
              ✕
            </button>
          </li>
        ))}
      </ul>
      <div className="flex gap-2">
        <input
          className={inputClass}
          placeholder={t("tasks.subtaskPlaceholder")}
          value={newTitle}
          onChange={(e) => setNewTitle(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter") {
              add();
            }
          }}
        />
        <button type="button" className={secondaryButtonClass} onClick={add}>
          {t("common.add")}
        </button>
      </div>
    </div>
  );
};
