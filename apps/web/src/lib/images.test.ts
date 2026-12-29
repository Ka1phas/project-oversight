import { describe, expect, test } from "bun:test";

import { fitDimensions, projectImageUrl } from "./images";

describe("fitDimensions", () => {
  test("a large landscape image is scaled to the max dimension", () => {
    expect(fitDimensions(4000, 3000)).toEqual({ width: 1024, height: 768 });
  });

  test("a large portrait image is scaled by its height", () => {
    expect(fitDimensions(3000, 4000)).toEqual({ width: 768, height: 1024 });
  });

  test("a small image is never upscaled", () => {
    expect(fitDimensions(800, 600)).toEqual({ width: 800, height: 600 });
  });

  test("a custom max dimension is honored", () => {
    expect(fitDimensions(2000, 1000, 500)).toEqual({ width: 500, height: 250 });
  });

  test("degenerate sizes stay at least 1px", () => {
    expect(fitDimensions(0, 0)).toEqual({ width: 1, height: 1 });
  });
});

describe("projectImageUrl", () => {
  test("builds the API path from the configured base URL", () => {
    // The test env has no VITE_API_URL override, so the base is same-origin ("").
    expect(projectImageUrl("p1")).toBe("/api/projects/p1/image");
  });
});
