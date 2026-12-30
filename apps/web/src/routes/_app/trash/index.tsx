/** `/trash`: the trash (issue #13) — soft-deleted rows with restore.

Own view instead of a settings section so a full trash never floods the
settings page. Rows whose parent is also trashed are not listed by the API
(they reappear when the parent is restored).
*/

import { useQuery } from "@tanstack/react-query";
import { createFileRoute } from "@tanstack/react-router";
import { useState } from "react";

import { trashQuery, useRestoreTrashItem } from "@/api/queries";
import { TrashList } from "@/components/trash-list";
import { ErrorNote } from "@/components/ui";
import { useT } from "@/i18n/locale";

const TrashPage = () => {
  const t = useT();
  const trash = useQuery(trashQuery);
  const restoreTrashItem = useRestoreTrashItem();
  const [error, setError] = useState<string | null>(null);

  const restore = async (kind: "project" | "task" | "note", id: string) => {
    setError(null);
    try {
      await restoreTrashItem.mutateAsync({ kind, id });
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : t("errors.saveFailed"));
    }
  };

  return (
    <div className="flex flex-col gap-3">
      <h1 className="text-xl font-semibold">{t("trash.title")}</h1>
      <p className="text-sm text-gray-500 dark:text-gray-400">{t("trash.hint")}</p>
      {error !== null && <ErrorNote message={error} />}
      {trash.isPending ? (
        <p className="text-sm text-gray-400">{t("common.loading")}</p>
      ) : trash.isError ? (
        <ErrorNote message={t("errors.loadFailed")} onRetry={() => void trash.refetch()} />
      ) : (
        <TrashList
          items={trash.data ?? []}
          onRestore={(kind, id) => void restore(kind, id)}
          busyId={restoreTrashItem.isPending ? restoreTrashItem.variables?.id : null}
        />
      )}
    </div>
  );
};

export const Route = createFileRoute("/_app/trash/")({
  component: TrashPage,
});
