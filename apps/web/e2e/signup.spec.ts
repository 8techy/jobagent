import { expect, test } from "@playwright/test";
import { signUp, uniqueEmail } from "./helpers";

// M0 acceptance: two users can sign up by magic link and each lands on their own empty board.

test("two users sign up and each sees their own empty dashboard", async ({ browser }, info) => {
  const users = [uniqueEmail("alice", info.project.name), uniqueEmail("bob", info.project.name)];

  for (const email of users) {
    const context = await browser.newContext();
    const page = await context.newPage();
    await signUp(page, email);

    await expect(page.getByTestId("kanban-column")).toHaveCount(7);
    await expect(page.getByTestId("kanban-card")).toHaveCount(0);
    for (const other of users.filter((u) => u !== email)) {
      await expect(page.getByText(other)).toHaveCount(0);
    }
    await context.close();
  }
});

test("unauthenticated visitors are redirected to login", async ({ page }) => {
  await page.goto("/");
  await expect(page).toHaveURL(/\/login/);
  await expect(page.getByRole("heading", { name: "Sign in to jobagent" })).toBeVisible();
});
