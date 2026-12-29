import { describe, expect, test } from "bun:test";

import { groupProjectsByCategory } from "./projects";

const project = (id: string, categoryId: string | null) => ({ id, category_id: categoryId });

const categories = [
  { id: "c-home", name: "Home", color: "#22c55e" },
  { id: "c-code", name: "Coding", color: "#6366f1" },
];

describe("groupProjectsByCategory", () => {
  test("groups under category headings in the categories' list order", () => {
    const groups = groupProjectsByCategory(
      [project("p1", "c-code"), project("p2", "c-home"), project("p3", "c-code")],
      categories,
    );
    expect(groups.map((group) => group.category?.id)).toEqual(["c-home", "c-code"]);
    expect(groups[0]?.projects.map((p) => p.id)).toEqual(["p2"]);
    expect(groups[1]?.projects.map((p) => p.id)).toEqual(["p1", "p3"]);
  });

  test("the uncategorized group comes last", () => {
    const groups = groupProjectsByCategory(
      [project("p1", null), project("p2", "c-home")],
      categories,
    );
    expect(groups.map((group) => group.category?.id ?? null)).toEqual(["c-home", null]);
    expect(groups[1]?.projects.map((p) => p.id)).toEqual(["p1"]);
  });

  test("projects with an unknown category fall into the uncategorized group", () => {
    const groups = groupProjectsByCategory([project("p1", "c-deleted")], categories);
    expect(groups).toHaveLength(1);
    expect(groups[0]?.category).toBeNull();
    expect(groups[0]?.projects.map((p) => p.id)).toEqual(["p1"]);
  });

  test("categories without projects get no group", () => {
    const groups = groupProjectsByCategory([project("p1", "c-home")], categories);
    expect(groups.map((group) => group.category?.id)).toEqual(["c-home"]);
  });

  test("no projects means no groups", () => {
    expect(groupProjectsByCategory([], categories)).toEqual([]);
  });
});
