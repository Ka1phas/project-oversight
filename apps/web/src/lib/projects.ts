/** Project list helpers: grouping by category for the overview (phase 2.5 R9). */

export interface CategoryRef {
  id: string;
  name: string;
  color?: string | null;
}

export interface ProjectGroup<P> {
  /** null = the uncategorized group, always last. */
  category: CategoryRef | null;
  projects: P[];
}

/**
 * Group projects under their category. Groups follow the categories' list order
 * (the API lists them name-ordered); the uncategorized group comes last.
 * Projects keep their list order within a group, and projects whose category is
 * missing from the list (e.g. deleted) fall into the uncategorized group.
 */
export const groupProjectsByCategory = <P extends { category_id: string | null }>(
  projects: P[],
  categories: CategoryRef[],
): ProjectGroup<P>[] => {
  const known = new Set(categories.map((category) => category.id));
  const byCategory = new Map<string, P[]>();
  const uncategorized: P[] = [];
  for (const project of projects) {
    if (project.category_id === null || !known.has(project.category_id)) {
      uncategorized.push(project);
    } else {
      const group = byCategory.get(project.category_id) ?? [];
      group.push(project);
      byCategory.set(project.category_id, group);
    }
  }
  const groups: ProjectGroup<P>[] = categories
    .filter((category) => byCategory.has(category.id))
    .map((category) => ({ category, projects: byCategory.get(category.id) ?? [] }));
  if (uncategorized.length > 0) {
    groups.push({ category: null, projects: uncategorized });
  }
  return groups;
};
