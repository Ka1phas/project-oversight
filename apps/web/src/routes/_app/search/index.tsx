/** `/search`: substring search across tasks, projects and notes (phase 2.5 R5). */

import { useQuery } from "@tanstack/react-query";
import { Link, createFileRoute } from "@tanstack/react-router";
import { useState } from "react";

import { searchQuery } from "@/api/queries";
import { TaskDetail } from "@/components/task-detail";
import { ErrorNote, buttonClass, inputClass } from "@/components/ui";
import { useT } from "@/i18n/locale";

const rowClass =
  "flex w-full items-center justify-between gap-3 rounded-lg border border-gray-200 bg-white px-4 py-3 text-left text-sm shadow-sm hover:border-indigo-300 dark:border-gray-700 dark:bg-gray-900";

const taskStatusDot: Record<string, string> = {
  backlog: "bg-gray-400",
  todo: "bg-sky-500",
  in_progress: "bg-amber-500",
  on_hold: "bg-purple-400",
  done: "bg-green-500",
};

const projectStatusDot: Record<string, string> = {
  active: "bg-green-500",
  on_hold: "bg-purple-400",
  completed: "bg-sky-500",
  archived: "bg-gray-400",
};

const SearchPage = () => {
  const t = useT();

  const [input, setInput] = useState("");
  const [query, setQuery] = useState("");
  const [openTaskId, setOpenTaskId] = useState<string | null>(null);

  const results = useQuery(searchQuery(query));

  const data = results.data;
  const isEmpty =
    data !== undefined &&
    data.tasks.length === 0 &&
    data.projects.length === 0 &&
    data.notes.length === 0;

  return (
    <div className="flex flex-col gap-6">
      <h1 className="text-2xl font-semibold">{t("search.title")}</h1>

      <form
        className="flex gap-2"
        onSubmit={(event) => {
          event.preventDefault();
          setQuery(input.trim());
        }}
      >
        <input
          className={inputClass}
          placeholder={t("search.placeholder")}
          value={input}
          onChange={(event) => setInput(event.target.value)}
          aria-label={t("search.title")}
        />
        <button type="submit" className={buttonClass}>
          {t("nav.search")}
        </button>
      </form>

      {query === "" && <p className="text-sm text-gray-400">{t("search.empty")}</p>}
      {results.isError && (
        <ErrorNote message={t("errors.loadFailed")} onRetry={() => void results.refetch()} />
      )}
      {query !== "" && results.isPending && <p className="text-sm text-gray-400">{t("common.loading")}</p>}
      {isEmpty && <p className="text-sm text-gray-400">{t("search.noResults")}</p>}

      {data !== undefined && data.tasks.length > 0 && (
        <section className="flex flex-col gap-2">
          <h2 className="text-sm font-semibold text-gray-700 dark:text-gray-300">{t("search.tasks")}</h2>
          <ul className="flex flex-col gap-2">
            {data.tasks.map((task) => (
              <li key={task.id}>
                <button type="button" onClick={() => setOpenTaskId(task.id)} className={rowClass}>
                  <span className="flex items-center gap-2 truncate font-medium text-gray-800 dark:text-gray-100">
                    <span
                      className={`h-2 w-2 shrink-0 rounded-full ${taskStatusDot[task.status] ?? "bg-gray-300"}`}
                    />
                    <span className="truncate">{task.title}</span>
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}

      {data !== undefined && data.projects.length > 0 && (
        <section className="flex flex-col gap-2">
          <h2 className="text-sm font-semibold text-gray-700 dark:text-gray-300">{t("search.projects")}</h2>
          <ul className="flex flex-col gap-2">
            {data.projects.map((project) => (
              <li key={project.id}>
                <Link
                  to="/projects/$projectId"
                  params={{ projectId: project.id }}
                  className={rowClass}
                >
                  <span className="flex items-center gap-2 truncate font-medium text-gray-800 dark:text-gray-100">
                    <span
                      className={`h-2 w-2 shrink-0 rounded-full ${projectStatusDot[project.status] ?? "bg-gray-300"}`}
                    />
                    <span className="truncate">{project.name}</span>
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        </section>
      )}

      {data !== undefined && data.notes.length > 0 && (
        <section className="flex flex-col gap-2">
          <h2 className="text-sm font-semibold text-gray-700 dark:text-gray-300">{t("search.notes")}</h2>
          <ul className="flex flex-col gap-2">
            {data.notes.map((note) => {
              const body = (
                <span className="line-clamp-2 whitespace-pre-wrap text-gray-800 dark:text-gray-100">
                  {note.body}
                </span>
              );
              return (
                <li key={note.id}>
                  {note.task_id !== null ? (
                    <button
                      type="button"
                      onClick={() => setOpenTaskId(note.task_id)}
                      className={rowClass}
                    >
                      {body}
                    </button>
                  ) : note.project_id !== null ? (
                    <Link
                      to="/projects/$projectId"
                      params={{ projectId: note.project_id }}
                      className={rowClass}
                    >
                      {body}
                    </Link>
                  ) : (
                    <div className={rowClass}>{body}</div>
                  )}
                </li>
              );
            })}
          </ul>
        </section>
      )}

      {openTaskId !== null && <TaskDetail taskId={openTaskId} onClose={() => setOpenTaskId(null)} />}
    </div>
  );
};

export const Route = createFileRoute("/_app/search/")({
  component: SearchPage,
});
