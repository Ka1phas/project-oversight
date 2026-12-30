/** The project create/edit modal, with the project image (phase 2.5 R10). */

import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";

import {
  categoriesQuery,
  projectStatuses,
  useCreateProject,
  useDeleteProjectImage,
  useUpdateProject,
  useUploadProjectImage,
} from "@/api/queries";
import type { ProjectOut, ProjectStatus } from "@/api/queries";
import { ErrorNote, Field, Modal, buttonClass, inputClass, secondaryButtonClass } from "@/components/ui";
import { ImagePicker } from "@/components/image-picker";
import { useT } from "@/i18n/locale";
import { downscaleImage, projectImageUrl } from "@/lib/images";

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
  const uploadImage = useUploadProjectImage();
  const deleteImage = useDeleteProjectImage();

  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [status, setStatus] = useState<ProjectStatus>("active");
  const [categoryId, setCategoryId] = useState("");
  const [color, setColor] = useState("#6366f1");
  const [error, setError] = useState<string | null>(null);

  // Image state: a chosen file is downscaled immediately; the blob uploads on save.
  const [pendingImage, setPendingImage] = useState<Blob | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [imageName, setImageName] = useState<string | null>(null);
  const [imageBusy, setImageBusy] = useState(false);

  useEffect(() => {
    if (project !== undefined) {
      setName(project.name);
      setDescription(project.description ?? "");
      setStatus(project.status);
      setCategoryId(project.category_id ?? "");
      setColor(project.color ?? "#6366f1");
    }
  }, [project]);

  const imageErrorText = (cause: unknown): string => {
    const code = cause instanceof Error ? cause.message : "";
    if (code === "unsupported_image_type") {
      return t("projects.imageUnsupported");
    }
    if (code === "image_too_large") {
      return t("projects.imageTooLarge");
    }
    return t("projects.imageFailed");
  };

  const onImageChosen = async (file: File | undefined) => {
    if (file === undefined) {
      return;
    }
    setError(null);
    setImageBusy(true);
    try {
      const blob = await downscaleImage(file);
      setPendingImage(blob);
      setImageName(file.name);
      setPreviewUrl((previous) => {
        if (previous !== null) {
          URL.revokeObjectURL(previous);
        }
        return URL.createObjectURL(blob);
      });
    } catch (cause) {
      setError(imageErrorText(cause));
    } finally {
      setImageBusy(false);
    }
  };

  const removeImage = async () => {
    if (project === undefined) {
      return;
    }
    setError(null);
    try {
      await deleteImage.mutateAsync(project.id);
      setPendingImage(null);
      setImageName(null);
      setPreviewUrl((previous) => {
        if (previous !== null) {
          URL.revokeObjectURL(previous);
        }
        return null;
      });
    } catch (cause) {
      setError(imageErrorText(cause));
    }
  };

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
      let projectId = project?.id;
      if (project === undefined) {
        const created = await createProject.mutateAsync(body);
        projectId = created.id;
      } else {
        await updateProject.mutateAsync({ id: project.id, body });
      }
      if (pendingImage !== null && projectId !== undefined) {
        await uploadImage.mutateAsync({ projectId, blob: pendingImage });
      }
      onClose();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : t("errors.saveFailed"));
    }
  };

  const shownImage = previewUrl ?? (project?.has_image === true ? projectImageUrl(project.id) : null);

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
        <Field label={t("projects.image")}>
          <div className="flex flex-col gap-2">
            {shownImage !== null && (
              <img src={shownImage} alt="" className="h-24 w-24 rounded-md object-cover" />
            )}
            <div className="flex flex-wrap items-center gap-2">
              <ImagePicker
                fileName={imageName}
                disabled={imageBusy}
                onFileChosen={(file) => void onImageChosen(file)}
              />
              {project?.has_image === true && previewUrl === null && (
                <button
                  type="button"
                  className={secondaryButtonClass}
                  disabled={deleteImage.isPending}
                  onClick={() => void removeImage()}
                >
                  {t("projects.removeImage")}
                </button>
              )}
            </div>
            <p className="text-xs text-gray-400">{t("projects.imageHint")}</p>
          </div>
        </Field>
        <div className="flex justify-end gap-2">
          <button type="button" className={secondaryButtonClass} onClick={onClose}>
            {t("common.cancel")}
          </button>
          <button
            type="button"
            className={buttonClass}
            disabled={createProject.isPending || updateProject.isPending || uploadImage.isPending || imageBusy}
            onClick={() => void save()}
          >
            {t("common.save")}
          </button>
        </div>
      </div>
    </Modal>
  );
};
