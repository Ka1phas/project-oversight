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
  useDeleteNote,
  useDeleteProject,
  useUpdateLink,
  useUpdateNote,
  useUpdateProject,
} from "@/api/queries";
import type { ProjectStatus } from "@/api/queries";
import { CategoryBadge } from "@/components/category-badge";
import { KanbanBoard } from "@/components/kanban-board";
import { LinkList } from "@/components/link-list";
import { NoteList } from "@/components/note-list";
import { ProjectForm } from "@/components/project-form";
import { TaskDetail } from "@/components/task-detail";
import { ErrorNote, dangerButtonClass, inputClass, secondaryButtonClass } from "@/components/ui";
import { useT } from "@/i18n/locale";
import { projectImageUrl } from "@/lib/images";

const ProjectPage = () => {
  const { projectId } = Route.useParams();
  const navigate = useNavigate();
  const t = useT();

  const project = useQuery(projectQuery(projectId));
  const categories = useQuery(categoriesQuery);
  const tasks = useQuery(tasksQuery({ projectId }));
  const notes = useQuery(projectNotesQuery(projectId));
  const links = useQuery(linksQuery({ projectId }));

  const updateProject = useUpdateProject();
  const updateNote = useUpdateNote();
  const deleteNote = useDeleteNote();
  const deleteProject = useDeleteProject();
  const createNote = useCreateProjectNote();
  const createLink = useCreateLink();
  const updateLink = useUpdateLink();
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

  const remove = () => {
    if (!window.confirm(`${t("common.confirmDelete")} ${t("projects.deleteHint")}`)) {
      return;
    }
    // Navigate first: the row is going to the trash, and the detail query
    // would 404 on the invalidation refetch while this page is still mounted.
    void navigate({ to: "/projects" });
    // On failure no invalidation ran, so the project simply stays in the list.
    void deleteProject.mutateAsync(projectId).catch(() => {});
  };

  const addNote = async () => {
    if (noteBody.trim() === "") {
      return;
    }
    await createNote.mutateAsync({ projectId, body: noteBody.trim() });
    setNoteBody("");
  };

  const updateNoteBody = (id: string, body: string) =>
    updateNote.mutateAsync({ id, body: { body } }).then(() => undefined);

  const deleteNoteById = (id: string) => deleteNote.mutateAsync(id).then(() => undefined);

  const updateLinkById = (id: string, draft: { url: string; title: string | null }) =>
    updateLink.mutateAsync({ id, body: draft }).then(() => undefined);

  const deleteLinkById = (id: string) => deleteLink.mutateAsync(id).then(() => undefined);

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
          <button type="button" className={dangerButtonClass} onClick={remove}>
            {t("common.delete")}
          </button>
        </div>
      </div>

      {data.has_image && (
        <img
          src={projectImageUrl(projectId)}
          alt={data.name}
          className="max-h-64 w-full rounded-lg object-cover"
        />
      )}

      <KanbanBoard
        tasks={tasks.data ?? []}
        projectId={projectId}
        onOpenTask={(id) => setOpenTaskId(id)}
      />

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <section className="rounded-lg border border-gray-200 bg-white p-4 dark:border-gray-700 dark:bg-gray-900">
          <h2 className="mb-2 text-sm font-semibold text-gray-700 dark:text-gray-300">{t("tasks.notes")}</h2>
          <div className="mb-2">
            <NoteList
              notes={notes.data ?? []}
              onUpdate={updateNoteBody}
              onDelete={deleteNoteById}
              emptyText={t("tasks.noNotes")}
            />
          </div>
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
          <div className="mb-2">
            <LinkList
              links={links.data ?? []}
              onUpdate={updateLinkById}
              onDelete={deleteLinkById}
              emptyText={t("tasks.noLinks")}
            />
          </div>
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
