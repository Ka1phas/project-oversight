/** The trash list (issue #13): soft-deleted rows with a restore button each.

Presentational — the settings page wires it to `trashQuery` / `useRestoreTrashItem`.
Rows whose parent is also trashed are not listed by the API (they are part of
that parent's package and reappear when it is restored).
*/

import { secondaryButtonClass } from "@/components/ui";
import { useLocale, useT } from "@/i18n/locale";
import { formatDate } from "@/lib/dates";

export interface TrashItem {
  kind: "project" | "task" | "note";
  id: string;
  title: string;
  deleted_at: string;
  expires_at: string;
}

const kindLabel: Record<TrashItem["kind"], "trash.kindProject" | "trash.kindTask" | "trash.kindNote"> = {
  project: "trash.kindProject",
  task: "trash.kindTask",
  note: "trash.kindNote",
};

export const TrashList = ({
  items,
  onRestore,
  busyId = null,
}: {
  items: TrashItem[];
  onRestore: (kind: TrashItem["kind"], id: string) => void;
  /** Id of the row whose restore is in flight; its button stays disabled. */
  busyId?: string | null;
}) => {
  const t = useT();
  const { locale } = useLocale();

  if (items.length === 0) {
    return <p className="text-sm text-gray-500 dark:text-gray-400">{t("trash.empty")}</p>;
  }

  return (
    <ul className="flex flex-col gap-2">
      {items.map((item) => (
        <li
          key={`${item.kind}:${item.id}`}
          className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-gray-200 p-3 dark:border-gray-700"
        >
          <div className="min-w-0">
            <p className="truncate text-sm font-medium">{item.title}</p>
            <p className="text-xs text-gray-500 dark:text-gray-400">
              {t(kindLabel[item.kind])} · {t("trash.expires")} {formatDate(item.expires_at, locale)}
            </p>
          </div>
          <button
            type="button"
            className={secondaryButtonClass}
            disabled={busyId === item.id}
            onClick={() => onRestore(item.kind, item.id)}
          >
            {t("trash.restore")}
          </button>
        </li>
      ))}
    </ul>
  );
};
