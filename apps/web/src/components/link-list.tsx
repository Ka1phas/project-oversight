/**
 * A knowledge-link list with inline editing and deleting: every link's URL and
 * title can be adjusted (PATCH /api/links/{id}) or the link deleted
 * (DELETE /api/links/{id}). Shared by the task detail modal and the project page;
 * the add form stays with the parent (it knows the parent id). Changes are
 * delegated via `onUpdate`/`onDelete`, which invalidate the query.
 */

import { useState } from "react";

import type { LinkOut } from "@/api/queries";
import { ErrorNote, buttonClass, inputClass, secondaryButtonClass } from "@/components/ui";
import { useT } from "@/i18n/locale";

export interface LinkDraft {
  url: string;
  title: string | null;
}

export const LinkList = ({
  links,
  onUpdate,
  onDelete,
  emptyText,
}: {
  links: LinkOut[];
  onUpdate: (id: string, draft: LinkDraft) => Promise<void>;
  onDelete: (id: string) => Promise<void>;
  emptyText: string;
}) => {
  const t = useT();

  const [editingId, setEditingId] = useState<string | null>(null);
  const [draftUrl, setDraftUrl] = useState("");
  const [draftTitle, setDraftTitle] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const startEdit = (link: LinkOut) => {
    setEditingId(link.id);
    setDraftUrl(link.url);
    setDraftTitle(link.title ?? "");
    setError(null);
  };

  const cancel = () => {
    setEditingId(null);
    setDraftUrl("");
    setDraftTitle("");
    setError(null);
  };

  const save = async () => {
    if (editingId === null || draftUrl.trim() === "") {
      return;
    }
    setSaving(true);
    setError(null);
    try {
      await onUpdate(editingId, {
        url: draftUrl.trim(),
        title: draftTitle.trim() === "" ? null : draftTitle.trim(),
      });
      cancel();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : t("errors.saveFailed"));
    } finally {
      setSaving(false);
    }
  };

  const remove = async (id: string) => {
    if (!window.confirm(t("common.confirmDelete"))) {
      return;
    }
    setError(null);
    try {
      await onDelete(id);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : t("errors.saveFailed"));
    }
  };

  return (
    <div className="flex flex-col gap-2">
      {error !== null && <ErrorNote message={error} />}
      <ul className="flex flex-col gap-1">
        {links.map((link) => (
          <li
            key={link.id}
            className="rounded-md bg-gray-50 px-3 py-2 text-sm dark:bg-gray-800"
          >
            {editingId === link.id ? (
              <div className="flex flex-col gap-2">
                <input
                  className={inputClass}
                  value={draftUrl}
                  onChange={(event) => setDraftUrl(event.target.value)}
                  placeholder={t("tasks.linkUrl")}
                  aria-label={t("tasks.linkUrl")}
                  autoFocus
                />
                <input
                  className={inputClass}
                  value={draftTitle}
                  onChange={(event) => setDraftTitle(event.target.value)}
                  placeholder={`${t("tasks.linkTitle")} (${t("common.optional")})`}
                  aria-label={t("tasks.linkTitle")}
                />
                <div className="flex gap-2">
                  <button
                    type="button"
                    className={buttonClass}
                    disabled={saving}
                    onClick={() => void save()}
                  >
                    {t("common.save")}
                  </button>
                  <button type="button" className={secondaryButtonClass} onClick={cancel}>
                    {t("common.cancel")}
                  </button>
                </div>
              </div>
            ) : (
              <div className="flex items-center justify-between gap-2">
                <a
                  href={link.url}
                  target="_blank"
                  rel="noreferrer"
                  className="truncate text-indigo-600 hover:underline dark:text-indigo-400"
                >
                  {link.title ?? link.url}
                </a>
                <div className="flex shrink-0 items-center gap-3">
                  <button
                    type="button"
                    className="text-xs text-gray-400 hover:text-indigo-600 dark:hover:text-indigo-400"
                    onClick={() => startEdit(link)}
                  >
                    {t("common.edit")}
                  </button>
                  <button
                    type="button"
                    className="text-xs text-gray-400 hover:text-red-600"
                    aria-label={t("common.delete")}
                    onClick={() => void remove(link.id)}
                  >
                    ✕
                  </button>
                </div>
              </div>
            )}
          </li>
        ))}
        {links.length === 0 && <li className="text-sm text-gray-400">{emptyText}</li>}
      </ul>
    </div>
  );
};
