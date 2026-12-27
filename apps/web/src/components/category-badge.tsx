/** A category chip, colored by the category. */

import { Badge } from "@/components/ui";
import type { CategoryOut } from "@/api/queries";

export const CategoryBadge = ({ category }: { category: CategoryOut | undefined }) => {
  if (category === undefined) {
    return null;
  }
  return <Badge color={category.color}>{category.name}</Badge>;
};
