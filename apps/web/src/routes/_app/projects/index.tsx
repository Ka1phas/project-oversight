/** `/projects`: the project list, grouped by category, with an inactive filter. */

import { useQuery } from "@tanstack/react-query";
import { Link, createFileRoute } from "@tanstack/react-router";
import { useState } from "react";

import { categoriesQuery, projectsQuery, tasksQuery } from "@/api/queries";
import type { ProjectOut } from "@/api/queries";
import { CategoryBadge } from "@/components/category-badge";
import { ProjectForm } from "@/components/project-form";
import { ErrorNote, buttonClass, secondaryButtonClass } from "@/components/ui";
import { useLocale, useT } from "@/i18n/locale";
import { projectImageUrl } from "@/lib/images";
import { groupProjectsByCategory } from "@/lib/projects";

const ProjectsPage = () => {
  const t = useT();
  const { locale } = useLocale();
  const projects = useQuery(projectsQuery());
  const categories = useQuery(categoriesQuery);
  const tasks = useQuery(tasksQuery());
  const [formOpen, setFormOpen] = useState(false);
  // R6: completed and archived projects are hidden unless toggled on.
  const [showInactive, setShowInactive] = useState(false);

  const categoryOf = (id: string | null) => categories.data?.find((c) => c.id === id);
  const counts = (projectId: string) => {
    const own = tasks.data?.filter((task) => task.project_id === projectId) ?? [];
    return { open: own.filter((task) => task.status !== "done").length, total: own.length };
  };

  const visible = (projects.data ?? []).filter(
    (project) => showInactive || (project.status !== "completed" && project.status !== "archived"),
  );
  // R9: group under category headings; the uncategorized group comes last.
  const groups = groupProjectsByCategory(visible, categories.data ?? []);

  const renderCard = (project: ProjectOut) => {
    const { open, total } = counts(project.id);
    return (
      <Link
        key={project.id}
        to="/projects/$projectId"
        params={{ projectId: project.id }}
        className="flex flex-col gap-2 rounded-lg border border-gray-200 bg-white p-4 shadow-sm transition hover:border-indigo-300 hover:shadow dark:border-gray-700 dark:bg-gray-900"
      >
        {project.has_image && (
          <img
            src={projectImageUrl(project.id)}
            alt=""
            className="h-32 w-full rounded-md object-cover"
          />
        )}
        <div className="flex items-start justify-between gap-2">
          <h2 className="font-medium text-gray-900 dark:text-gray-100">{project.name}</h2>
          <span
            className="mt-1 h-3 w-3 shrink-0 rounded-full"
            style={{ backgroundColor: project.color ?? "#6b7280" }}
          />
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <span className="rounded-full bg-gray-100 px-2 py-0.5 text-xs text-gray-600 dark:bg-gray-800 dark:text-gray-300">
            {t(`projectStatus.${project.status}`)}
          </span>
          <CategoryBadge category={categoryOf(project.category_id)} />
        </div>
        {project.description !== null && (
          <p className="line-clamp-2 text-sm text-gray-500 dark:text-gray-400">{project.description}</p>
        )}
        <p className="mt-auto text-xs text-gray-400">
          {open}/{total} {t("nav.tasks").toLowerCase()}
          {project.updated_at !== null && ` · ${formatUpdated(project.updated_at, locale)}`}
        </p>
      </Link>
    );
  };

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold">{t("projects.title")}</h1>
        <div className="flex items-center gap-2">
          <button
            type="button"
            className={secondaryButtonClass}
            aria-pressed={showInactive}
            onClick={() => setShowInactive((current) => !current)}
          >
            {showInactive ? t("projects.hideInactive") : t("projects.showInactive")}
          </button>
          <button type="button" className={buttonClass} onClick={() => setFormOpen(true)}>
            {t("projects.new")}
          </button>
        </div>
      </div>

      {projects.isError && <ErrorNote message={t("errors.loadFailed")} onRetry={() => void projects.refetch()} />}
      {projects.isPending && <p className="text-sm text-gray-400">{t("common.loading")}</p>}

      {projects.data?.length === 0 && (
        <div className="rounded-lg border border-dashed border-gray-300 p-8 text-center dark:border-gray-700">
          <p className="text-gray-500 dark:text-gray-400">{t("projects.empty")}</p>
          <p className="mt-1 text-sm text-gray-400">{t("projects.emptyHint")}</p>
        </div>
      )}

      {projects.data !== undefined && projects.data.length > 0 && visible.length === 0 && (
        <p className="text-sm text-gray-400">{t("projects.allHidden")}</p>
      )}

      {groups.map((group) => (
        <section key={group.category?.id ?? "uncategorized"} className="flex flex-col gap-3">
          <h2 className="flex items-center gap-2 text-sm font-semibold text-gray-700 dark:text-gray-300">
            {group.category !== null && group.category.color != null && (
              <span
                className="h-3 w-3 rounded-full"
                style={{ backgroundColor: group.category.color }}
              />
            )}
            {group.category?.name ?? t("projects.noCategory")}
            <span className="text-xs font-normal text-gray-400">{group.projects.length}</span>
          </h2>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {group.projects.map(renderCard)}
          </div>
        </section>
      ))}

      {formOpen && <ProjectForm onClose={() => setFormOpen(false)} />}
    </div>
  );
};

const formatUpdated = (iso: string, locale: "en" | "de"): string =>
  new Intl.DateTimeFormat(locale === "de" ? "de-DE" : "en-US", { dateStyle: "medium" }).format(new Date(iso));

export const Route = createFileRoute("/_app/projects/")({
  component: ProjectsPage,
  // /today claims the landing page; projects stays reachable via the nav.
  staticData: { landing: false },
});
