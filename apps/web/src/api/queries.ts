/**
 * TanStack Query descriptions and mutations over the generated API client.
 * Every call goes through `unwrap`, so a refusal surfaces as a real `Error`.
 *
 * Invalidation is prefix-based: `["tasks"]` matches every task list variant and detail,
 * so a mutation refreshes exactly the queries that could have changed.
 */

import { queryOptions, useMutation, useQueryClient } from "@tanstack/react-query";

import {
  createCategory,
  createLink,
  createProject,
  createProjectNote,
  createTask,
  createTaskNote,
  deleteCategory,
  deleteLink,
  deleteNote,
  deleteProject,
  deleteTask,
  getCalendar,
  getMe,
  getProject,
  getTask,
  listCategories,
  listLinks,
  listProjects,
  listProjectNotes,
  listTasks,
  listTaskNotes,
  moveTask,
  updateCategory,
  updateLink,
  updateNote,
  updateProject,
  updateTask,
} from "./generated/sdk.gen";
import type {
  CategoryCreate,
  CategoryPatch,
  LinkCreate,
  LinkPatch,
  NotePatch,
  ProjectCreate,
  ProjectPatch,
  TaskCreate,
  TaskPatch,
} from "./generated/types.gen";
import { unwrap } from "./unwrap";

export type { CategoryOut, LinkOut, NoteOut, ProjectOut, TaskOut, UserOut } from "./generated/types.gen";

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
}

export const keys = {
  me: ["me"] as const,
  projects: ["projects"] as const,
  project: (id: string) => ["projects", id] as const,
  projectNotes: (projectId: string) => ["projects", projectId, "notes"] as const,
  categories: ["categories"] as const,
  tasks: ["tasks"] as const,
  task: (id: string) => ["tasks", id] as const,
  taskNotes: (taskId: string) => ["tasks", taskId, "notes"] as const,
  links: ["links"] as const,
  calendar: ["calendar"] as const,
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

export const calendarQuery = (from: string, to: string) =>
  queryOptions({
    queryKey: [...keys.calendar, from, to],
    queryFn: () => unwrap(getCalendar({ query: { from, to }, throwOnError: true })),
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
    // The project's tasks become standalone todos: task lists and the calendar change too.
    onSuccess: () => invalidate(keys.projects, keys.tasks, keys.calendar),
  });
};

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
    onSuccess: () => invalidate(keys.tasks, keys.calendar),
  });
};

export const useUpdateTask = () => {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: ({ id, body }: { id: string; body: TaskPatch }) =>
      unwrap(updateTask({ path: { task_id: id }, body, throwOnError: true })),
    onSuccess: () => invalidate(keys.tasks, keys.calendar),
  });
};

export const useMoveTask = () => {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: ({ id, status, position }: { id: string; status: TaskStatus; position: number }) =>
      unwrap(moveTask({ path: { task_id: id }, body: { status, position }, throwOnError: true })),
    onSuccess: () => invalidate(keys.tasks),
  });
};

export const useDeleteTask = () => {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: (id: string) => unwrap(deleteTask({ path: { task_id: id }, throwOnError: true })),
    onSuccess: () => invalidate(keys.tasks, keys.links, keys.calendar),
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
    onSuccess: () => invalidate(keys.tasks, keys.projects),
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
