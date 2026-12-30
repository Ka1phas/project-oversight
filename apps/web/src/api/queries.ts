/**
 * TanStack Query descriptions and mutations over the generated API client.
 * Every call goes through `unwrap`, so a refusal surfaces as a real `Error`.
 *
 * Invalidation is prefix-based: `["tasks"]` matches every task list variant and detail,
 * so a mutation refreshes exactly the queries that could have changed.
 */

import { queryOptions, useMutation, useQueryClient } from "@tanstack/react-query";

import {
  addTaskDependency,
  checkInHabit,
  clearTaskRecurrence,
  completeTask,
  createCategory,
  createHabit,
  createLink,
  createProject,
  createProjectNote,
  createTask,
  createTaskNote,
  deleteCalendarConnection,
  deleteCategory,
  deleteHabit,
  deleteHabitEntry,
  deleteLink,
  deleteNote,
  deleteProject,
  deleteTask,
  discoverCalendars,
  exportData,
  getCalendar,
  getCalendarConnection,
  getHabitStats,
  getMe,
  getProject,
  getRecurrenceRule,
  getTask,
  getToday,
  importData,
  listCategories,
  listHabitEntries,
  listHabits,
  listLinks,
  listProjects,
  listProjectNotes,
  listTasks,
  listSubtasks,
  listTaskNotes,
  listTrash,
  listTaskDependencies,
  createSubtask,
  moveTask,
  removeTaskDependency,
  restoreTrashItem,
  saveCalendarConnection,
  search,
  setTaskRecurrence,
  syncCalendar,
  updateCategory,
  updateHabit,
  updateLink,
  updateNote,
  updateProject,
  updateTask,
} from "./generated/sdk.gen";
import type {
  CategoryCreate,
  CategoryPatch,
  ConnectionIn,
  CredentialsIn,
  EntryCreate,
  HabitCreate,
  HabitPatch,
  LinkCreate,
  LinkPatch,
  NotePatch,
  ProjectCreate,
  ProjectPatch,
  RecurrenceIn,
  TaskCreate,
  TaskPatch,
} from "./generated/types.gen";
import { unwrap } from "./unwrap";
import {
  deleteProjectImage as deleteProjectImageRequest,
  uploadProjectImage as uploadProjectImageRequest,
} from "@/lib/images";

export type {
  CalendarInfoOut,
  CategoryOut,
  ConnectionOut,
  EntryOut as HabitEntryOut,
  HabitOut,
  HabitTodayOut,
  LinkOut,
  NoteOut,
  ProjectOut,
  RecurrenceRuleOut,
  SearchOut,
  StatsOut as HabitStats,
  SyncReportOut,
  TaskOut,
  TodayOut,
  UserOut,
} from "./generated/types.gen";

/** Status and priority unions, mirrored from the API's Literal types. */
export type ProjectStatus = "active" | "on_hold" | "completed" | "archived";
export type TaskStatus = "backlog" | "todo" | "in_progress" | "on_hold" | "done";
export type TaskPriority = "none" | "low" | "medium" | "high";

export const taskStatuses: TaskStatus[] = ["backlog", "todo", "in_progress", "on_hold", "done"];
export const taskPriorities: TaskPriority[] = ["none", "low", "medium", "high"];
export const projectStatuses: ProjectStatus[] = ["active", "on_hold", "completed", "archived"];

export interface TaskFilters {
  projectId?: string;
  status?: TaskStatus;
  categoryId?: string;
  priority?: TaskPriority;
  includeTemplates?: boolean;
  limit?: number;
}

export const keys = {
  me: ["me"] as const,
  projects: ["projects"] as const,
  project: (id: string) => ["projects", id] as const,
  projectNotes: (projectId: string) => ["projects", projectId, "notes"] as const,
  categories: ["categories"] as const,
  tasks: ["tasks"] as const,
  task: (id: string) => ["tasks", id] as const,
  subtasks: (taskId: string) => ["tasks", taskId, "subtasks"] as const,
  dependencies: (taskId: string) => ["tasks", taskId, "dependencies"] as const,
  taskNotes: (taskId: string) => ["tasks", taskId, "notes"] as const,
  links: ["links"] as const,
  calendar: ["calendar"] as const,
  habits: ["habits"] as const,
  today: ["today"] as const,
  search: ["search"] as const,
  calendarConnection: ["calendar-connection"] as const,
  trash: ["trash"] as const,
};

export const meQuery = queryOptions({
  queryKey: keys.me,
  queryFn: () => unwrap(getMe({ throwOnError: true })),
});

export const projectsQuery = (filters?: { status?: ProjectStatus; categoryId?: string }) =>
  queryOptions({
    queryKey: [...keys.projects, filters ?? {}],
    queryFn: () =>
      unwrap(
        listProjects({
          query: { status: filters?.status, category_id: filters?.categoryId },
          throwOnError: true,
        }),
      ),
  });

export const projectQuery = (id: string) =>
  queryOptions({
    queryKey: keys.project(id),
    queryFn: () => unwrap(getProject({ path: { project_id: id }, throwOnError: true })),
  });

export const categoriesQuery = queryOptions({
  queryKey: keys.categories,
  queryFn: () => unwrap(listCategories({ throwOnError: true })),
});

export const tasksQuery = (filters?: TaskFilters) =>
  queryOptions({
    queryKey: [...keys.tasks, filters ?? {}],
    queryFn: () =>
      unwrap(
        listTasks({
          query: {
            project_id: filters?.projectId,
            status: filters?.status,
            category_id: filters?.categoryId,
            priority: filters?.priority,
            include_templates: filters?.includeTemplates,
            limit: filters?.limit,
          },
          throwOnError: true,
        }),
      ),
  });

export const taskQuery = (id: string) =>
  queryOptions({
    queryKey: keys.task(id),
    queryFn: () => unwrap(getTask({ path: { task_id: id }, throwOnError: true })),
  });

export const projectNotesQuery = (projectId: string) =>
  queryOptions({
    queryKey: keys.projectNotes(projectId),
    queryFn: () =>
      unwrap(listProjectNotes({ path: { project_id: projectId }, throwOnError: true })),
  });

export const taskNotesQuery = (taskId: string) =>
  queryOptions({
    queryKey: keys.taskNotes(taskId),
    queryFn: () => unwrap(listTaskNotes({ path: { task_id: taskId }, throwOnError: true })),
  });

export const linksQuery = (filters?: { projectId?: string; taskId?: string }) =>
  queryOptions({
    queryKey: [...keys.links, filters ?? {}],
    queryFn: () =>
      unwrap(
        listLinks({
          query: { project_id: filters?.projectId, task_id: filters?.taskId },
          throwOnError: true,
        }),
      ),
  });

export const calendarQuery = (from: string, to: string, utcOffset = 0) =>
  queryOptions({
    queryKey: [...keys.calendar, from, to, utcOffset],
    queryFn: () =>
      unwrap(getCalendar({ query: { from, to, utc_offset: utcOffset }, throwOnError: true })),
  });

/** Invalidate by prefix: `invalidate(keys.tasks)` refreshes every task query. */
const useInvalidate = () => {
  const queryClient = useQueryClient();
  return (...queryKeys: readonly (readonly unknown[])[]) =>
    Promise.all(queryKeys.map((queryKey) => queryClient.invalidateQueries({ queryKey })));
};

export const useCreateProject = () => {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: (body: ProjectCreate) => unwrap(createProject({ body, throwOnError: true })),
    onSuccess: () => invalidate(keys.projects),
  });
};

export const useUpdateProject = () => {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: ({ id, body }: { id: string; body: ProjectPatch }) =>
      unwrap(updateProject({ path: { project_id: id }, body, throwOnError: true })),
    onSuccess: () => invalidate(keys.projects),
  });
};

export const useDeleteProject = () => {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: (id: string) =>
      unwrap(deleteProject({ path: { project_id: id }, throwOnError: true })),
    // Issue #13: the project and its package move to the trash — every view
    // that could show them changes, and the trash list gains a row.
    onSuccess: () =>
      invalidate(keys.projects, keys.tasks, keys.links, keys.calendar, keys.today, keys.trash),
    // A failed delete changed nothing server-side; refetch so the lists
    // reconfirm the row is still there.
    onError: () => invalidate(keys.projects, keys.tasks),
  });
};

/** Phase 2.5 R10: raw-byte image upload/delete go through fetch (see lib/images). */
export const useUploadProjectImage = () => {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: ({ projectId, blob }: { projectId: string; blob: Blob }) =>
      uploadProjectImageRequest(projectId, blob),
    onSuccess: () => invalidate(keys.projects),
  });
};

export const useDeleteProjectImage = () => {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: (projectId: string) => deleteProjectImageRequest(projectId),
    onSuccess: () => invalidate(keys.projects),
  });
};

/** Phase 2.5 R8: the full JSON backup; the caller turns it into a download. */
export const useExportData = () =>
  useMutation({
    mutationFn: () => unwrap(exportData({ throwOnError: true })),
  });

/* Issue #14: the data import — the counterpart to the export. */

export const useImportData = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: Record<string, unknown>) =>
      unwrap(importData({ body, throwOnError: true })),
    // The import restores the whole dataset: every cached query is stale.
    onSuccess: () => queryClient.invalidateQueries(),
  });
};

/* Phase 3a: the CalDAV connection (sync itself is phase 3b). */

export const calendarConnectionQuery = queryOptions({
  queryKey: keys.calendarConnection,
  queryFn: () => unwrap(getCalendarConnection({ throwOnError: true })),
});

export const useDiscoverCalendars = () =>
  useMutation({
    mutationFn: (body: CredentialsIn) =>
      unwrap(discoverCalendars({ body, throwOnError: true })),
  });

export const useSaveCalendarConnection = () => {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: (body: ConnectionIn) =>
      unwrap(saveCalendarConnection({ body, throwOnError: true })),
    onSuccess: () => invalidate(keys.calendarConnection),
  });
};

export const useDeleteCalendarConnection = () => {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: () => unwrap(deleteCalendarConnection({ throwOnError: true })),
    onSuccess: () => invalidate(keys.calendarConnection),
  });
};

/** Phase 3b: push scheduled tasks to the connected calendar; returns the report. */
export const useSyncCalendar = () =>
  useMutation({
    mutationFn: (utcOffset: number) =>
      unwrap(syncCalendar({ query: { utc_offset: utcOffset }, throwOnError: true })),
  });

export const useCreateCategory = () => {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: (body: CategoryCreate) => unwrap(createCategory({ body, throwOnError: true })),
    onSuccess: () => invalidate(keys.categories),
  });
};

export const useUpdateCategory = () => {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: ({ id, body }: { id: string; body: CategoryPatch }) =>
      unwrap(updateCategory({ path: { category_id: id }, body, throwOnError: true })),
    onSuccess: () => invalidate(keys.categories),
  });
};

export const useDeleteCategory = () => {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: (id: string) =>
      unwrap(deleteCategory({ path: { category_id: id }, throwOnError: true })),
    onSuccess: () => invalidate(keys.categories, keys.projects, keys.tasks),
  });
};

export const useCreateTask = () => {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: (body: TaskCreate) => unwrap(createTask({ body, throwOnError: true })),
    onSuccess: () => invalidate(keys.tasks, keys.calendar, keys.today),
  });
};

export const useUpdateTask = () => {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: ({ id, body }: { id: string; body: TaskPatch }) =>
      unwrap(updateTask({ path: { task_id: id }, body, throwOnError: true })),
    onSuccess: () => invalidate(keys.tasks, keys.calendar, keys.today),
  });
};

export const useMoveTask = () => {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: ({ id, status, position }: { id: string; status: TaskStatus; position: number }) =>
      unwrap(moveTask({ path: { task_id: id }, body: { status, position }, throwOnError: true })),
    onSuccess: () => invalidate(keys.tasks, keys.today),
  });
};

export const useDeleteTask = () => {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: (id: string) => unwrap(deleteTask({ path: { task_id: id }, throwOnError: true })),
    onSuccess: () =>
      invalidate(keys.tasks, keys.links, keys.calendar, keys.today, keys.search, keys.trash),
    onError: () => invalidate(keys.tasks),
  });
};

export const useCreateTaskNote = () => {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: ({ taskId, body }: { taskId: string; body: string }) =>
      unwrap(createTaskNote({ path: { task_id: taskId }, body: { body }, throwOnError: true })),
    onSuccess: () => invalidate(keys.tasks),
  });
};

export const useCreateProjectNote = () => {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: ({ projectId, body }: { projectId: string; body: string }) =>
      unwrap(createProjectNote({ path: { project_id: projectId }, body: { body }, throwOnError: true })),
    onSuccess: () => invalidate(keys.projects),
  });
};

export const useUpdateNote = () => {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: ({ id, body }: { id: string; body: NotePatch }) =>
      unwrap(updateNote({ path: { note_id: id }, body, throwOnError: true })),
    onSuccess: () => invalidate(keys.tasks, keys.projects),
  });
};

export const useDeleteNote = () => {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: (id: string) => unwrap(deleteNote({ path: { note_id: id }, throwOnError: true })),
    onSuccess: () => invalidate(keys.tasks, keys.projects, keys.search, keys.trash),
    onError: () => invalidate(keys.tasks, keys.projects),
  });
};

export const useCreateLink = () => {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: (body: LinkCreate) => unwrap(createLink({ body, throwOnError: true })),
    onSuccess: () => invalidate(keys.links),
  });
};

export const useUpdateLink = () => {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: ({ id, body }: { id: string; body: LinkPatch }) =>
      unwrap(updateLink({ path: { link_id: id }, body, throwOnError: true })),
    onSuccess: () => invalidate(keys.links),
  });
};

export const useDeleteLink = () => {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: (id: string) => unwrap(deleteLink({ path: { link_id: id }, throwOnError: true })),
    onSuccess: () => invalidate(keys.links),
  });
};

/* Phase 2: habits and recurrence */

export const habitsQuery = (includeArchived = false) =>
  queryOptions({
    queryKey: [...keys.habits, { includeArchived }],
    queryFn: () =>
      unwrap(listHabits({ query: { include_archived: includeArchived }, throwOnError: true })),
  });

export const habitEntriesQuery = (habitId: string) =>
  queryOptions({
    queryKey: [...keys.habits, habitId, "entries"],
    queryFn: () => unwrap(listHabitEntries({ path: { habit_id: habitId }, throwOnError: true })),
  });

export const habitStatsQuery = (habitId: string) =>
  queryOptions({
    queryKey: [...keys.habits, habitId, "stats"],
    queryFn: () => unwrap(getHabitStats({ path: { habit_id: habitId }, throwOnError: true })),
  });

export const recurrenceRuleQuery = (ruleId: string) =>
  queryOptions({
    queryKey: ["recurrence-rules", ruleId],
    queryFn: () => unwrap(getRecurrenceRule({ path: { rule_id: ruleId }, throwOnError: true })),
  });

/** The aggregated today view; `date` is the client's local today, `utcOffset` its JS getTimezoneOffset(). */
export const todayQuery = (date: string, utcOffset: number) =>
  queryOptions({
    queryKey: [...keys.today, date],
    queryFn: () => unwrap(getToday({ query: { date, utc_offset: utcOffset }, throwOnError: true })),
  });

/** Substring search across tasks, projects and notes (phase 2.5 R5); inactive while the query is blank. */
export const searchQuery = (q: string) =>
  queryOptions({
    queryKey: [...keys.search, q],
    queryFn: () => unwrap(search({ query: { q }, throwOnError: true })),
    enabled: q.trim() !== "",
  });

export const useCreateHabit = () => {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: (body: HabitCreate) => unwrap(createHabit({ body, throwOnError: true })),
    onSuccess: () => invalidate(keys.habits, keys.today),
  });
};

export const useUpdateHabit = () => {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: ({ id, body }: { id: string; body: HabitPatch }) =>
      unwrap(updateHabit({ path: { habit_id: id }, body, throwOnError: true })),
    onSuccess: () => invalidate(keys.habits, keys.today),
  });
};

export const useDeleteHabit = () => {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: (id: string) => unwrap(deleteHabit({ path: { habit_id: id }, throwOnError: true })),
    onSuccess: () => invalidate(keys.habits, keys.today),
  });
};

export const useCheckInHabit = () => {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: ({ habitId, body }: { habitId: string; body: EntryCreate }) =>
      unwrap(checkInHabit({ path: { habit_id: habitId }, body, throwOnError: true })),
    onSuccess: () => invalidate(keys.habits, keys.today),
  });
};

export const useDeleteHabitEntry = () => {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: (entryId: string) =>
      unwrap(deleteHabitEntry({ path: { entry_id: entryId }, throwOnError: true })),
    onSuccess: () => invalidate(keys.habits, keys.today),
  });
};

export const useSetRecurrence = () => {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: ({ taskId, body }: { taskId: string; body: RecurrenceIn }) =>
      unwrap(setTaskRecurrence({ path: { task_id: taskId }, body, throwOnError: true })),
    onSuccess: () => invalidate(keys.tasks, keys.calendar, keys.today),
  });
};

export const useClearRecurrence = () => {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: (taskId: string) =>
      unwrap(clearTaskRecurrence({ path: { task_id: taskId }, throwOnError: true })),
    onSuccess: () => invalidate(keys.tasks, keys.calendar, keys.today),
  });
};

export const useCompleteTask = () => {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: (taskId: string) =>
      unwrap(completeTask({ path: { task_id: taskId }, throwOnError: true })),
    onSuccess: () => invalidate(keys.tasks, keys.calendar, keys.today),
  });
};

/* Issue #13: the trash (soft-deleted projects, tasks, notes). */

export const trashQuery = queryOptions({
  queryKey: keys.trash,
  queryFn: () => unwrap(listTrash({ throwOnError: true })),
});

export const useRestoreTrashItem = () => {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: ({ kind, id }: { kind: "project" | "task" | "note"; id: string }) =>
      unwrap(restoreTrashItem({ path: { kind, item_id: id }, throwOnError: true })),
    // A restored row can resurface in every view; refresh them all.
    onSuccess: () =>
      invalidate(
        keys.trash,
        keys.projects,
        keys.tasks,
        keys.links,
        keys.today,
        keys.calendar,
        keys.search,
      ),
  });
};

/* Issue #12: subtask checklists. Toggles and deletes reuse useUpdateTask /
   useDeleteTask — their ["tasks"] prefix invalidation refreshes the list. */

export const subtasksQuery = (taskId: string) =>
  queryOptions({
    queryKey: keys.subtasks(taskId),
    queryFn: () => unwrap(listSubtasks({ path: { task_id: taskId }, throwOnError: true })),
  });

export const useCreateSubtask = () => {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: ({ taskId, title }: { taskId: string; title: string }) =>
      unwrap(createSubtask({ path: { task_id: taskId }, body: { title }, throwOnError: true })),
    onSuccess: (_data, { taskId }) => invalidate(keys.subtasks(taskId), keys.tasks),
  });
};

/* Issue #15: task dependencies ("blocked by"). */

export const dependenciesQuery = (taskId: string) =>
  queryOptions({
    queryKey: keys.dependencies(taskId),
    queryFn: () => unwrap(listTaskDependencies({ path: { task_id: taskId }, throwOnError: true })),
  });

export const useAddDependency = () => {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: ({ taskId, blockedById }: { taskId: string; blockedById: string }) =>
      unwrap(
        addTaskDependency({
          path: { task_id: taskId },
          body: { blocked_by_id: blockedById },
          throwOnError: true,
        }),
      ),
    onSuccess: (_data, { taskId }) =>
      invalidate(keys.dependencies(taskId), keys.tasks, keys.today),
  });
};

export const useRemoveDependency = () => {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: ({ taskId, blockedById }: { taskId: string; blockedById: string }) =>
      unwrap(
        removeTaskDependency({
          path: { task_id: taskId, blocked_by_id: blockedById },
          throwOnError: true,
        }),
      ),
    onSuccess: (_data, { taskId }) =>
      invalidate(keys.dependencies(taskId), keys.tasks, keys.today),
  });
};
