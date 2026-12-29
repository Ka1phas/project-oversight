/** `/habits`: habit list with check-ins; create and edit happen in the HabitForm modal. */

import { useQuery } from "@tanstack/react-query";
import { createFileRoute } from "@tanstack/react-router";
import { useState } from "react";

import { habitsQuery, useCreateHabit } from "@/api/queries";
import { HabitCard } from "@/components/habit-card";
import { HabitForm } from "@/components/habit-form";
import { ErrorNote, buttonClass } from "@/components/ui";
import { useT } from "@/i18n/locale";

const HabitsPage = () => {
  const t = useT();
  const habits = useQuery(habitsQuery());
  const createHabit = useCreateHabit();

  const [formOpen, setFormOpen] = useState(false);

  return (
    <div className="flex flex-col gap-6">
      <div className="flex items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold">{t("habits.title")}</h1>
        <button type="button" className={buttonClass} onClick={() => setFormOpen(true)}>
          {t("habits.new")}
        </button>
      </div>

      {habits.isError && <ErrorNote message={t("errors.loadFailed")} onRetry={() => void habits.refetch()} />}
      {habits.isPending && <p className="text-sm text-gray-400">{t("common.loading")}</p>}
      {habits.data?.length === 0 && (
        <div className="rounded-lg border border-dashed border-gray-300 p-8 text-center dark:border-gray-700">
          <p className="text-gray-500 dark:text-gray-400">{t("habits.empty")}</p>
          <p className="mt-1 text-sm text-gray-400">{t("habits.emptyHint")}</p>
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        {habits.data?.map((habit) => (
          <HabitCard key={habit.id} habit={habit} />
        ))}
      </div>

      {formOpen && (
        <HabitForm
          onClose={() => setFormOpen(false)}
          onSubmit={async (values) => {
            await createHabit.mutateAsync({
              name: values.name,
              description: values.description,
              color: values.color,
              // Create mode always builds a rule from the preset fields.
              rrule: values.rrule ?? "",
            });
          }}
        />
      )}
    </div>
  );
};

export const Route = createFileRoute("/_app/habits/")({
  component: HabitsPage,
});
