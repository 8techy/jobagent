import { expect, test, type Locator, type Page } from "@playwright/test";
import { signUp, uniqueEmail } from "./helpers";

// M1: paste-a-URL, drag-and-drop between columns (persisted), Find jobs -> Add to Inbox.
// Expects the catalog to contain jobs (CI seeds it with `python -m app.ingest --fixtures`).

function column(page: Page, id: string): Locator {
  return page.locator(`[data-column="${id}"]`);
}

async function drag(page: Page, card: Locator, target: Locator) {
  const from = await card.boundingBox();
  const to = await target.boundingBox();
  if (!from || !to) throw new Error("not visible");
  await page.mouse.move(from.x + from.width / 2, from.y + 12);
  await page.mouse.down();
  await page.mouse.move(from.x + from.width / 2 + 10, from.y + 20, { steps: 3 });
  await page.mouse.move(to.x + to.width / 2, to.y + 60, { steps: 12 });
  await page.mouse.up();
}

test("paste a URL, then drag the card across the board", async ({ page }, info) => {
  test.skip(info.project.name === "mobile", "mouse drag is covered on desktop; mobile uses Move to…");
  await signUp(page, uniqueEmail("board", info.project.name));

  await page.getByLabel("Add any job by URL").fill("https://boards.greenhouse.io/examplecorp/jobs/4242");
  await page.getByLabel("Title (optional)").fill("Platform Intern");
  await page.getByRole("button", { name: "Add to Inbox" }).click();

  const card = column(page, "inbox").getByTestId("kanban-card").filter({ hasText: "Platform Intern" });
  await expect(card).toBeVisible();
  await expect(card).toContainText("Examplecorp");
  await expect(card).toContainText("greenhouse");

  await drag(page, card, column(page, "applied"));
  await expect(column(page, "applied").getByText("Platform Intern")).toBeVisible();

  // Agent-only columns reject drops: the card stays put.
  await drag(page, column(page, "applied").getByTestId("kanban-card").first(), column(page, "needs_you"));
  await expect(column(page, "applied").getByText("Platform Intern")).toBeVisible();

  await page.reload();
  await expect(column(page, "applied").getByText("Platform Intern")).toBeVisible();
});

test("move a card with the Move to… menu and filter the board", async ({ page }, info) => {
  await signUp(page, uniqueEmail("menu", info.project.name));
  await page.getByLabel("Add any job by URL").fill("https://jobs.lever.co/samplelabs/abc-123");
  await page.getByRole("button", { name: "Add to Inbox" }).click();
  const card = page.getByTestId("kanban-card").filter({ hasText: "Samplelabs" });
  await expect(card).toBeVisible();

  await card.getByRole("combobox").selectOption("closed");
  await expect(column(page, "closed").getByText("Samplelabs")).toBeVisible();
  await page.reload();
  await expect(column(page, "closed").getByText("Samplelabs")).toBeVisible();

  await page.getByLabel("Search board").fill("no-such-company");
  await expect(page.getByTestId("kanban-card")).toHaveCount(0);
  await page.getByRole("button", { name: "Clear" }).click();
  await expect(page.getByTestId("kanban-card")).toHaveCount(1);
});

test("find jobs, filter, and add one to the Inbox", async ({ page }, info) => {
  await signUp(page, uniqueEmail("jobs", info.project.name));
  await page.getByRole("link", { name: "Find jobs" }).click();
  await expect(page.getByTestId("job-row").first()).toBeVisible();

  await page.getByLabel("ATS").selectOption({ index: 1 });
  await page.getByRole("button", { name: "Search" }).click();
  await expect(page).toHaveURL(/ats=/);
  const row = page.getByTestId("job-row").first();
  const company = (await row.locator(".font-medium").first().textContent())?.split("·")[0]?.trim() ?? "";
  await row.getByRole("button", { name: "Add to Inbox" }).click();
  await expect(row.getByText("On your board")).toBeVisible();

  await page.getByRole("link", { name: "Board" }).click();
  await expect(column(page, "inbox").getByTestId("kanban-card").filter({ hasText: company })).toHaveCount(1);
});
