/** `/projects/$projectId`: project header, notes, links, and its kanban board. */

import { useQuery } from "@tanstack/react-query";
import { createFileRoute, useNavigate } from "@tanstack/react-router";
import { useState } from "react";

import {
  categoriesQuery,
  linksQuery,
  projectNotesQuery,
  projectQuery,
  tasksQuery,
  projectStatuses,
  useCreateLink,
  useCreateProjectNote,
  useDeleteLink,
  useDeleteProject,
  useUpdateProject,
} from "@/api/queries";
import type { ProjectStatus } from "@/api/queries";
import { CategoryBadge } from "@/components/category-badge";
import { KanbanBoard } from "@/components/kanban-board";
import { ProjectForm } from "@/components/project-form";
import { TaskDetail } from "@/components/task-detail";
import { ErrorNote, inputClass, secondaryButtonClass } from "@/components/ui";
import { useLocale, useT } from "@/i18n/locale";
import { formatDateTime } from "@/lib/dates";

const ProjectPage = () => {
  const { projectId } = Route.useParams();
  const navigate = useNavigate();
  const t = useT();
  const { locale } = useLocale();

  const project = useQuery(projectQuery(projectId));
  const categories = useQuery(categoriesQuery);
  const tasks = useQuery(tasksQuery({ projectId }));
  const notes = useQuery(projectNotesQuery(projectId));
  const links = useQuery(linksQuery({ projectId }));

  const updateProject = useUpdateProject();
  const deleteProject = useDeleteProject();
  const createNote = useCreateProjectNote();
  const createLink = useCreateLink();
  const deleteLink = useDeleteLink();

  const [editOpen, setEditOpen] = useState(false);
  const [openTaskId, setOpenTaskId] = useState<string | null>(null);
  const [noteBody, setNoteBody] = useState("");
  const [linkUrl, setLinkUrl] = useState("");
  const [linkTitle, setLinkTitle] = useState("");

  if (project.isPending) {
    return <p className="text-sm text-gray-400">{t("common.loading")}</p>;
  }
  if (project.isError || project.data === undefined) {
    return <ErrorNote message={t("errors.loadFailed")} onRetry={() => void project.refetch()} />;
  }

  const data = project.data;
  const category = categories.data?.find((c) => c.id === data.category_id);

  const remove = async () => {
    if (!window.confirm(`${t("common.confirmDelete")} ${t("projects.deleteHint")}`)) {
      return;
    }
    await deleteProject.mutateAsync(projectId);
    void navigate({ to: "/projects" });
  };

  const addNote = async () => {
    if (noteBody.trim() === "") {
      return;
    }
    await createNote.mutateAsync({ projectId, body: noteBody.trim() });
    setNoteBody("");
  };

  const addLink = async () => {
    if (linkUrl.trim() === "") {
      return;
    }
    await createLink.mutateAsync({
      url: linkUrl.trim(),
      title: linkTitle.trim() === "" ? null : linkTitle.trim(),
      project_id: projectId,
    });
    setLinkUrl("");
    setLinkTitle("");
  };

  return (
    <div className="flex flex-col gap-6">

      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex items-center gap-3">
            <span
              className="h-4 w-4 rounded-full"
              style={{ backgroundColor: data.color ?? "#6b7280" }}
            />
            <h1 className="text-2xl font-semibold">{data.name}</h1>
            <CategoryBadge category={category} />
          </div>
          {data.description !== null && (
            <p className="mt-1 max-w-2xl whitespace-pre-wrap text-sm text-gray-500 dark:text-gray-400">
              {data.description}
            </p>
          )}
        </div>
        <div className="flex items-center gap-2">
          <select
            className={inputClass}
            value={data.status}
            onChange={(event) =>
              void updateProject.mutateAsync({
                id: projectId,
                body: { status: event.target.value as ProjectStatus },
              })
            }
            aria-label={t("projects.status")}
          >
            {projectStatuses.map((s) => (
              <option key={s} value={s}>
                {t(`projectStatus.${s}`)}
              </option>
            ))}
          </select>
          <button type="button" className={secondaryButtonClass} onClick={() => setEditOpen(true)}>
            {t("common.edit")}
          </button>
          <button type="button" className="text-sm text-red-600 hover:underline" onClick={() => void remove()}>
            {t("common.delete")}
          </button>
        </div>
      </div>

      <KanbanBoard
        tasks={tasks.data ?? []}
        projectId={projectId}
        onOpenTask={(id) => setOpenTaskId(id)}
      />

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <section className="rounded-lg border border-gray-200 bg-white p-4 dark:border-gray-700 dark:bg-gray-900">
          <h2 className="mb-2 text-sm font-semibold text-gray-700 dark:text-gray-300">{t("tasks.notes")}</h2>
          <ul className="mb-2 flex flex-col gap-2">
            {notes.data?.map((note) => (
              <li key={note.id} className="rounded-md bg-gray-50 p-3 text-sm dark:bg-gray-800">
                <p className="whitespace-pre-wrap">{note.body}</p>
                <p className="mt-1 text-xs text-gray-400">{formatDateTime(note.created_at, locale)}</p>
              </li>
            ))}
            {notes.data?.length === 0 && <li className="text-sm text-gray-400">{t("tasks.noNotes")}</li>}
          </ul>
          <div className="flex gap-2">
            <input
              className={inputClass}
              placeholder={t("tasks.notePlaceholder")}
              value={noteBody}
              onChange={(event) => setNoteBody(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter") {
                  void addNote();
                }
              }}
            />
            <button type="button" className={secondaryButtonClass} onClick={() => void addNote()}>
              {t("tasks.addNote")}
            </button>
          </div>
        </section>

        <section className="rounded-lg border border-gray-200 bg-white p-4 dark:border-gray-700 dark:bg-gray-900">
          <h2 className="mb-2 text-sm font-semibold text-gray-700 dark:text-gray-300">{t("tasks.links")}</h2>
          <ul className="mb-2 flex flex-col gap-1">
            {links.data?.map((link) => (
              <li
                key={link.id}
                className="flex items-center justify-between gap-2 rounded-md bg-gray-50 px-3 py-2 text-sm dark:bg-gray-800"
              >
                <a
                  href={link.url}
                  target="_blank"
                  rel="noreferrer"
                  className="truncate text-indigo-600 hover:underline dark:text-indigo-400"
                >
                  {link.title ?? link.url}
                </a>
                <button
                  type="button"
                  className="text-xs text-gray-400 hover:text-red-600"
                  onClick={() => void deleteLink.mutateAsync(link.id)}
                  aria-label={t("common.delete")}
                >
                  ✕
                </button>
              </li>
            ))}
            {links.data?.length === 0 && <li className="text-sm text-gray-400">{t("tasks.noLinks")}</li>}
          </ul>
          <div className="flex flex-col gap-2 sm:flex-row">
            <input
              className={inputClass}
              placeholder={t("tasks.linkUrl")}
              value={linkUrl}
              onChange={(event) => setLinkUrl(event.target.value)}
            />
            <input
              className={inputClass}
              placeholder={`${t("tasks.linkTitle")} (${t("common.optional")})`}
              value={linkTitle}
              onChange={(event) => setLinkTitle(event.target.value)}
            />
            <button type="button" className={secondaryButtonClass} onClick={() => void addLink()}>
              {t("tasks.addLink")}
            </button>
          </div>
        </section>
      </div>

      {editOpen && <ProjectForm project={data} onClose={() => setEditOpen(false)} />}
      {openTaskId !== null && <TaskDetail taskId={openTaskId} onClose={() => setOpenTaskId(null)} />}
    </div>
  );
};

export const Route = createFileRoute("/_app/projects/$projectId")({
  component: ProjectPage,
});
