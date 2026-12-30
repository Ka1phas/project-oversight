/** The "blocked" badge (issue #15): amber pill with the blocker titles as tooltip.

Renders nothing for unblocked tasks. Used in the tasks list, the today rows
and the task detail.
*/

import { useT } from "@/i18n/locale";

export const BlockedBadge = ({ titles }: { titles?: string[] }) => {
  const t = useT();
  if (titles === undefined || titles.length === 0) {
    return null;
  }
  return (
    <span
      className="shrink-0 rounded-full bg-amber-100 px-2 py-0.5 text-xs font-medium text-amber-800 dark:bg-amber-950 dark:text-amber-300"
      title={`${t("tasks.blockedBy")}: ${titles.join(", ")}`}
    >
      {t("tasks.blocked")}
    </span>
  );
};
