import { afterEach, describe, expect, test } from "bun:test";

import { cleanup, render, screen } from "@testing-library/react";

import { LocaleProvider } from "@/i18n/locale";

import { BlockedBadge } from "./blocked-badge";

afterEach(cleanup);

const renderBadge = (titles?: string[]) =>
  render(
    <LocaleProvider>
      <BlockedBadge titles={titles} />
    </LocaleProvider>,
  );

describe("BlockedBadge", () => {
  test("renders nothing for unblocked tasks", () => {
    const { container } = renderBadge([]);
    expect(container.textContent).toBe("");
    const { container: container2 } = renderBadge(undefined);
    expect(container2.textContent).toBe("");
  });

  test("shows the badge with the blocker titles as tooltip", () => {
    renderBadge(["Buy material", "Get permit"]);
    const badge = screen.getByText("Blocked");
    expect(badge.getAttribute("title")).toBe("Blocked by: Buy material, Get permit");
  });
});
