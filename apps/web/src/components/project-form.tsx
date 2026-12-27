/** The project create/edit modal. */

import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";

import { categoriesQuery, projectStatuses, useCreateProject, useUpdateProject } from "@/api/queries";
import type { ProjectOut, ProjectStatus } from "@/api/queries";
import { ErrorNote, Field, Modal, buttonClass, inputClass, secondaryButtonClass } from "@/components/ui";
import { useT } from "@/i18n/locale";

export const ProjectForm = ({
  project,
  onClose,
}: {
  /** Absent: create mode. Present: edit mode. */
  project?: ProjectOut;
  onClose: () => void;
}) => {
  const t = useT();
  const categories = useQuery(categoriesQuery);
  const createProject = useCreateProject();
  const updateProject = useUpdateProject();

  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [status, setStatus] = useState<ProjectStatus>("active");
  const [categoryId, setCategoryId] = useState("");
  const [color, setColor] = useState("#6366f1");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (project !== undefined) {
      setName(project.name);
      setDescription(project.description ?? "");
      setStatus(project.status);
      setCategoryId(project.category_id ?? "");
      setColor(project.color ?? "#6366f1");
    }
  }, [project]);

  const save = async () => {
    if (name.trim() === "") {
      return;
    }
    setError(null);
    const body = {
      name: name.trim(),
      description: description.trim() === "" ? null : description.trim(),
      status,
      category_id: categoryId === "" ? null : categoryId,
      color,
    };
    try {
      if (project === undefined) {
        await createProject.mutateAsync(body);
      } else {
        await updateProject.mutateAsync({ id: project.id, body });
      }
      onClose();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : t("errors.saveFailed"));
    }
  };

  return (
    <Modal title={project === undefined ? t("projects.new") : t("common.edit")} onClose={onClose}>
      <div className="flex flex-col gap-4">
        {error !== null && <ErrorNote message={error} />}
        <Field label={t("projects.name")}>
          <input
            className={inputClass}
            placeholder={t("projects.namePlaceholder")}
            value={name}
            onChange={(event) => setName(event.target.value)}
            autoFocus
          />
        </Field>
        <Field label={t("projects.description")}>
          <textarea
            className={inputClass}
            rows={3}
            value={description}
            onChange={(event) => setDescription(event.target.value)}
          />
        </Field>
        <div className="grid grid-cols-2 gap-4">
          <Field label={t("projects.status")}>
            <select
              className={inputClass}
              value={status}
              onChange={(event) => setStatus(event.target.value as ProjectStatus)}
            >
              {projectStatuses.map((s) => (
                <option key={s} value={s}>
                  {t(`projectStatus.${s}`)}
                </option>
              ))}
            </select>
          </Field>
          <Field label={t("projects.category")}>
            <select className={inputClass} value={categoryId} onChange={(event) => setCategoryId(event.target.value)}>
              <option value="">{t("projects.noCategory")}</option>
              {categories.data?.map((category) => (
                <option key={category.id} value={category.id}>
                  {category.name}
                </option>
              ))}
            </select>
          </Field>
        </div>
        <Field label={t("categories.color")}>
          <input
            type="color"
            className="h-9 w-16 cursor-pointer rounded border border-gray-300 dark:border-gray-600"
            value={color}
            onChange={(event) => setColor(event.target.value)}
          />
        </Field>
        <div className="flex justify-end gap-2">
          <button type="button" className={secondaryButtonClass} onClick={onClose}>
            {t("common.cancel")}
          </button>
          <button
            type="button"
            className={buttonClass}
            disabled={createProject.isPending || updateProject.isPending}
            onClick={() => void save()}
          >
            {t("common.save")}
          </button>
        </div>
      </div>
    </Modal>
  );
};
