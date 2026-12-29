/**
 * A note list with inline editing and deleting: every note can be re-opened, its
 * text adjusted, and saved (PATCH /api/notes/{id}), or deleted
 * (DELETE /api/notes/{id}). Shared by the task detail modal and the project
 * page. Saving and deleting are delegated to the parent via `onUpdate`/`onDelete`,
 * which invalidate the query.
 */

import { useState } from "react";

import type { NoteOut } from "@/api/queries";
import { ErrorNote, buttonClass, inputClass, secondaryButtonClass } from "@/components/ui";
import { useLocale, useT } from "@/i18n/locale";
import { formatDateTime } from "@/lib/dates";

/** Second-precision comparison: creation sets both timestamps microseconds apart. */
const wasEdited = (note: NoteOut): boolean =>
  note.updated_at.slice(0, 19) !== note.created_at.slice(0, 19);

export const NoteList = ({
  notes,
  onUpdate,
  onDelete,
  emptyText,
}: {
  notes: NoteOut[];
  onUpdate: (id: string, body: string) => Promise<void>;
  onDelete?: (id: string) => Promise<void>;
  emptyText: string;
}) => {
  const t = useT();
  const { locale } = useLocale();

  const [editingId, setEditingId] = useState<string | null>(null);
  const [draft, setDraft] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const startEdit = (note: NoteOut) => {
    setEditingId(note.id);
    setDraft(note.body);
    setError(null);
  };

  const cancel = () => {
    setEditingId(null);
    setDraft("");
    setError(null);
  };

  const save = async () => {
    if (editingId === null || draft.trim() === "") {
      return;
    }
    setSaving(true);
    setError(null);
    try {
      await onUpdate(editingId, draft.trim());
      cancel();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : t("errors.saveFailed"));
    } finally {
      setSaving(false);
    }
  };

  const remove = async (id: string) => {
    if (onDelete === undefined || !window.confirm(t("common.confirmDelete"))) {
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
      <ul className="flex flex-col gap-2">
        {notes.map((note) => (
          <li key={note.id} className="rounded-md bg-gray-50 p-3 text-sm dark:bg-gray-800">
            {editingId === note.id ? (
              <div className="flex flex-col gap-2">
                <textarea
                  className={inputClass}
                  rows={4}
                  value={draft}
                  onChange={(event) => setDraft(event.target.value)}
                  autoFocus
                  aria-label={t("notes.edit")}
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
              <>
                <p className="whitespace-pre-wrap text-gray-800 dark:text-gray-200">{note.body}</p>
                <div className="mt-1 flex items-center justify-between gap-2">
                  <p className="text-xs text-gray-400">
                    {formatDateTime(note.created_at, locale)}
                    {wasEdited(note) && ` · ${t("notes.edited")}`}
                  </p>
                  <div className="flex shrink-0 items-center gap-3">
                    <button
                      type="button"
                      className="text-xs text-gray-400 hover:text-indigo-600 dark:hover:text-indigo-400"
                      onClick={() => startEdit(note)}
                    >
                      {t("notes.edit")}
                    </button>
                    {onDelete !== undefined && (
                      <button
                        type="button"
                        className="text-xs text-gray-400 hover:text-red-600"
                        aria-label={t("common.delete")}
                        onClick={() => void remove(note.id)}
                      >
                        ✕
                      </button>
                    )}
                  </div>
                </div>
              </>
            )}
          </li>
        ))}
        {notes.length === 0 && <li className="text-sm text-gray-400">{emptyText}</li>}
      </ul>
    </div>
  );
};
