/**
 * The task detail modal: edit every field, comment on progress, attach knowledge
 * sources, delete. Shared by the board, the task list and the calendar.
 */

import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";

import {
  categoriesQuery,
  dependenciesQuery,
  linksQuery,
  projectsQuery,
  subtasksQuery,
  taskNotesQuery,
  taskQuery,
  taskPriorities,
  tasksQuery,
  taskStatuses,
  useAddDependency,
  useCreateLink,
  useCreateSubtask,
  useCreateTaskNote,
  useDeleteLink,
  useDeleteNote,
  useDeleteTask,
  useRemoveDependency,
  useUpdateLink,
  useUpdateNote,
  useUpdateTask,
} from "@/api/queries";
import type { TaskPriority, TaskStatus } from "@/api/queries";
import { CategoryBadge } from "@/components/category-badge";
import { LinkList } from "@/components/link-list";
import { NoteList } from "@/components/note-list";
import { RecurrenceSection } from "@/components/recurrence-section";
import { SubtaskList } from "@/components/subtask-list";
import { ErrorNote, Field, Modal, buttonClass, dangerButtonClass, inputClass, secondaryButtonClass } from "@/components/ui";
import { useLocale, useT } from "@/i18n/locale";
import { combineScheduled, formatDate, fromDateInput, splitScheduled, toDateInput } from "@/lib/dates";

export const TaskDetail = ({ taskId, onClose }: { taskId: string; onClose: () => void }) => {
  const t = useT();
  const { locale } = useLocale();

  const task = useQuery(taskQuery(taskId));
  const notes = useQuery(taskNotesQuery(taskId));
  const links = useQuery(linksQuery({ taskId }));
  const subtasks = useQuery(subtasksQuery(taskId));
  const dependencies = useQuery(dependenciesQuery(taskId));
  const allTasks = useQuery(tasksQuery({ limit: 200 }));
  const projects = useQuery(projectsQuery());
  const categories = useQuery(categoriesQuery);

  const updateTask = useUpdateTask();
  const updateNote = useUpdateNote();
  const deleteNote = useDeleteNote();
  const deleteTask = useDeleteTask();
  const createNote = useCreateTaskNote();
  const createLink = useCreateLink();
  const createSubtask = useCreateSubtask();
  const addDependency = useAddDependency();
  const removeDependency = useRemoveDependency();
  const updateLink = useUpdateLink();
  const deleteLink = useDeleteLink();

  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [instructions, setInstructions] = useState("");
  const [status, setStatus] = useState<TaskStatus>("backlog");
  const [priority, setPriority] = useState<TaskPriority>("none");
  const [projectId, setProjectId] = useState("");
  const [categoryId, setCategoryId] = useState("");
  const [dueDate, setDueDate] = useState("");
  const [scheduledDate, setScheduledDate] = useState("");
  const [scheduledTime, setScheduledTime] = useState("");
  const [durationMinutes, setDurationMinutes] = useState("");
  const [noteBody, setNoteBody] = useState("");
  const [linkUrl, setLinkUrl] = useState("");
  const [linkTitle, setLinkTitle] = useState("");
  const [error, setError] = useState<string | null>(null);

  // Load the task into the form once it arrives.
  useEffect(() => {
    const data = task.data;
    if (data === undefined) {
      return;
    }
    setTitle(data.title);
    setDescription(data.description ?? "");
    setInstructions(data.instructions ?? "");
    setStatus(data.status);
    setPriority(data.priority);
    setProjectId(data.project_id ?? "");
    setCategoryId(data.category_id ?? "");
    setDueDate(toDateInput(data.due_date));
    const scheduled = splitScheduled(data.scheduled_at, data.scheduled_all_day);
    setScheduledDate(scheduled.date);
    setScheduledTime(scheduled.time);
    setDurationMinutes(data.duration_minutes?.toString() ?? "");
  }, [task.data]);

  if (task.isPending) {
    return (
      <Modal title={t("common.loading")} onClose={onClose}>
        <p className="text-sm text-gray-500">{t("common.loading")}</p>
      </Modal>
    );
  }

  if (task.isError || task.data === undefined) {
    return (
      <Modal title={t("errors.notFound")} onClose={onClose}>
        <ErrorNote message={t("errors.loadFailed")} onRetry={() => void task.refetch()} />
      </Modal>
    );
  }

  const data = task.data;
  const category = categories.data?.find((c) => c.id === data.category_id);

  const save = async () => {
    setError(null);
    // An empty date clears the planning; otherwise date + optional time combine
    // (no time = all-day planning at local midnight).
    const scheduled =
      scheduledDate === ""
        ? { scheduled_at: null, scheduled_all_day: false }
        : combineScheduled(scheduledDate, scheduledTime);
    try {
      await updateTask.mutateAsync({
        id: taskId,
        body: {
          title,
          description: description === "" ? null : description,
          instructions: instructions === "" ? null : instructions,
          status,
          priority,
          project_id: projectId === "" ? null : projectId,
          category_id: categoryId === "" ? null : categoryId,
          due_date: fromDateInput(dueDate),
          scheduled_at: scheduled.scheduled_at,
          scheduled_all_day: scheduled.scheduled_all_day,
          duration_minutes: durationMinutes === "" ? null : Number(durationMinutes),
        },
      });
      onClose();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : t("errors.saveFailed"));
    }
  };

  const remove = () => {
    if (!window.confirm(`${t("common.confirmDelete")} ${t("tasks.deleteHint")}`)) {
      return;
    }
    // Close first: the row is going to the trash, and the detail query would
    // 404 on the invalidation refetch while this modal is still mounted.
    onClose();
    // On failure no invalidation ran, so the task simply stays in every list.
    void deleteTask.mutateAsync(taskId).catch(() => {});
  };

  const addNote = async () => {
    if (noteBody.trim() === "") {
      return;
    }
    await createNote.mutateAsync({ taskId, body: noteBody.trim() });
    setNoteBody("");
  };

  const updateNoteBody = (id: string, body: string) =>
    updateNote.mutateAsync({ id, body: { body } }).then(() => undefined);

  const deleteNoteById = (id: string) => deleteNote.mutateAsync(id).then(() => undefined);

  const updateLinkById = (id: string, draft: { url: string; title: string | null }) =>
    updateLink.mutateAsync({ id, body: draft }).then(() => undefined);

  const deleteLinkById = (id: string) => deleteLink.mutateAsync(id).then(() => undefined);

  // Issue #12: subtask checklist. Toggles and deletes reuse the task mutations;
  // their ["tasks"] prefix invalidation refreshes the checklist.
  const toggleSubtask = (id: string, done: boolean) =>
    updateTask.mutateAsync({ id, body: { status: done ? "done" : "todo" } }).then(() => undefined);
  const deleteSubtask = (id: string) => deleteTask.mutateAsync(id).then(() => undefined);
  const addSubtask = async (title: string) => {
    setError(null);
    try {
      await createSubtask.mutateAsync({ taskId, title });
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : t("errors.saveFailed"));
    }
  };
  const subtaskBusyId = updateTask.isPending
    ? (updateTask.variables?.id ?? null)
    : deleteTask.isPending
      ? (deleteTask.variables ?? null)
      : null;

  // Issue #15: dependency management. Candidates are all other top-level
  // tasks; the API re-validates (self, duplicates, cycles, subtasks).
  const addDependencyTo = async (blockedById: string) => {
    if (blockedById === "") {
      return;
    }
    setError(null);
    try {
      await addDependency.mutateAsync({ taskId, blockedById });
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : t("errors.saveFailed"));
    }
  };
  const removeDependencyFrom = async (blockedById: string) => {
    setError(null);
    try {
      await removeDependency.mutateAsync({ taskId, blockedById });
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : t("errors.saveFailed"));
    }
  };
  const existingBlockerIds = new Set((dependencies.data?.blocked_by ?? []).map((task) => task.id));
  const dependencyCandidates = (allTasks.data ?? []).filter(
    (candidate) => candidate.id !== taskId && !existingBlockerIds.has(candidate.id),
  );

  const addLink = async () => {
    if (linkUrl.trim() === "") {
      return;
    }
    await createLink.mutateAsync({
      url: linkUrl.trim(),
      title: linkTitle.trim() === "" ? null : linkTitle.trim(),
      task_id: taskId,
    });
    setLinkUrl("");
    setLinkTitle("");
  };

  return (
    <Modal title={title === "" ? t("tasks.title") : title} onClose={onClose} wide>
      <div className="flex flex-col gap-4">
        {error !== null && <ErrorNote message={error} />}

        <Field label={t("tasks.taskTitle")}>
          <input className={inputClass} value={title} onChange={(e) => setTitle(e.target.value)} />
        </Field>

        <div className="grid grid-cols-2 gap-4 sm:grid-cols-3">
          <Field label={t("tasks.status")}>
            <select className={inputClass} value={status} onChange={(e) => setStatus(e.target.value as TaskStatus)}>
              {taskStatuses.map((s) => (
                <option key={s} value={s}>
                  {t(`taskStatus.${s}`)}
                </option>
              ))}
            </select>
            {status === "done" && (task.data?.blocked_by?.length ?? 0) > 0 && (
              <p className="mt-1 text-xs text-amber-600 dark:text-amber-400">
                {t("tasks.blockedWarning")}
              </p>
            )}
          </Field>
          <Field label={t("tasks.priority")}>
            <select
              className={inputClass}
              value={priority}
              onChange={(e) => setPriority(e.target.value as TaskPriority)}
            >
              {taskPriorities.map((p) => (
                <option key={p} value={p}>
                  {t(`priority.${p}`)}
                </option>
              ))}
            </select>
          </Field>
          <Field label={t("tasks.project")}>
            <select className={inputClass} value={projectId} onChange={(e) => setProjectId(e.target.value)}>
              <option value="">{t("tasks.noProject")}</option>
              {projects.data?.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </select>
          </Field>
          <Field label={t("projects.category")}>
            <select className={inputClass} value={categoryId} onChange={(e) => setCategoryId(e.target.value)}>
              <option value="">{t("projects.noCategory")}</option>
              {categories.data?.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </select>
          </Field>
          <Field label={t("tasks.dueDate")}>
            <input type="date" className={inputClass} value={dueDate} onChange={(e) => setDueDate(e.target.value)} />
          </Field>
          <Field label={t("tasks.scheduledAt")}>
            <div className="flex gap-2">
              <input
                type="date"
                className={inputClass}
                value={scheduledDate}
                onChange={(e) => setScheduledDate(e.target.value)}
              />
              <input
                type="time"
                className={inputClass}
                value={scheduledTime}
                onChange={(e) => setScheduledTime(e.target.value)}
                aria-label={t("tasks.timeOptional")}
                title={t("tasks.timeOptional")}
              />
            </div>
          </Field>

          <Field label={t("tasks.duration")}>
            <input
              type="number"
              min={1}
              max={10080}
              className={inputClass}
              placeholder="60"
              value={durationMinutes}
              onChange={(e) => setDurationMinutes(e.target.value)}
            />
            <p className="mt-1 text-xs text-gray-400">{t("tasks.durationHint")}</p>
          </Field>
        </div>

        <Field label={t("tasks.description")}>
          <textarea
            className={inputClass}
            rows={3}
            value={description}
            onChange={(e) => setDescription(e.target.value)}
          />
        </Field>

        <Field label={`${t("tasks.instructions")} — ${t("tasks.instructionsHint")}`}>
          <textarea
            className={inputClass}
            rows={4}
            value={instructions}
            onChange={(e) => setInstructions(e.target.value)}
          />
        </Field>

        <RecurrenceSection task={data} onSeriesChanged={onClose} />

        <section>
          <h3 className="mb-2 text-sm font-semibold text-gray-700 dark:text-gray-300">
            {t("tasks.subtasks")}
          </h3>
          <SubtaskList
            items={subtasks.data ?? []}
            onToggle={(id, done) => void toggleSubtask(id, done)}
            onDelete={(id) => void deleteSubtask(id)}
            onAdd={(title) => void addSubtask(title)}
            busyId={subtaskBusyId}
          />
        </section>

        <section>
          <h3 className="mb-2 text-sm font-semibold text-gray-700 dark:text-gray-300">
            {t("tasks.dependencies")}
          </h3>
          <div className="flex flex-col gap-2">
            {(dependencies.data?.blocked_by ?? []).map((blocker) => (
              <div key={blocker.id} className="flex items-center gap-2">
                <span className="flex-1 truncate text-sm text-gray-800 dark:text-gray-200">
                  {t("tasks.blockedBy")}: {blocker.title}
                </span>
                <span className="rounded-full bg-gray-100 px-2 py-0.5 text-xs text-gray-600 dark:bg-gray-800 dark:text-gray-300">
                  {t(`taskStatus.${blocker.status}`)}
                </span>
                <button
                  type="button"
                  className="text-xs text-gray-400 hover:text-red-600"
                  onClick={() => void removeDependencyFrom(blocker.id)}
                  disabled={removeDependency.isPending}
                  aria-label={t("common.delete")}
                >
                  ✕
                </button>
              </div>
            ))}
            {(dependencies.data?.blocking ?? []).map((blocked) => (
              <div key={blocked.id} className="flex items-center gap-2">
                <span className="flex-1 truncate text-sm text-gray-500 dark:text-gray-400">
                  {t("tasks.blocking")}: {blocked.title}
                </span>
                <span className="rounded-full bg-gray-100 px-2 py-0.5 text-xs text-gray-600 dark:bg-gray-800 dark:text-gray-300">
                  {t(`taskStatus.${blocked.status}`)}
                </span>
              </div>
            ))}
            <select
              className={inputClass}
              value=""
              onChange={(e) => void addDependencyTo(e.target.value)}
              disabled={addDependency.isPending || dependencyCandidates.length === 0}
              aria-label={t("tasks.addDependency")}
            >
              <option value="">{t("tasks.addDependency")}</option>
              {dependencyCandidates.map((candidate) => (
                <option key={candidate.id} value={candidate.id}>
                  {candidate.title}
                </option>
              ))}
            </select>
          </div>
        </section>

        <section>
          <h3 className="mb-2 text-sm font-semibold text-gray-700 dark:text-gray-300">{t("tasks.notes")}</h3>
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
              onChange={(e) => setNoteBody(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter") {
                  void addNote();
                }
              }}
            />
            <button type="button" className={secondaryButtonClass} onClick={() => void addNote()}>
              {t("tasks.addNote")}
            </button>
          </div>
        </section>

        <section>
          <h3 className="mb-2 text-sm font-semibold text-gray-700 dark:text-gray-300">{t("tasks.links")}</h3>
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
              onChange={(e) => setLinkUrl(e.target.value)}
            />
            <input
              className={inputClass}
              placeholder={`${t("tasks.linkTitle")} (${t("common.optional")})`}
              value={linkTitle}
              onChange={(e) => setLinkTitle(e.target.value)}
            />
            <button type="button" className={secondaryButtonClass} onClick={() => void addLink()}>
              {t("tasks.addLink")}
            </button>
          </div>
        </section>

        <div className="flex items-center justify-between border-t border-gray-200 pt-4 dark:border-gray-700">
          <button type="button" className={dangerButtonClass} onClick={remove}>
            {t("common.delete")}
          </button>
          <div className="flex items-center gap-3">
            {category !== undefined && <CategoryBadge category={category} />}
            <span className="text-xs text-gray-400">
              {data.due_date !== null && `${t("calendar.due")}: ${formatDate(data.due_date, locale)}`}
            </span>
            <button type="button" className={secondaryButtonClass} onClick={onClose}>
              {t("common.cancel")}
            </button>
            <button type="button" className={buttonClass} disabled={updateTask.isPending} onClick={() => void save()}>
              {t("common.save")}
            </button>
          </div>
        </div>
      </div>
    </Modal>
  );
};
