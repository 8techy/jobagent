import { expect, test, type Page } from "@playwright/test";

// M0 acceptance: two users can sign up by magic link and each lands on their own empty dashboard.
// Magic-link emails are read from the local Mailpit sink, never a real inbox.

const MAILPIT = process.env.MAILPIT_URL ?? "http://localhost:8025";

interface MailpitSearch {
  messages: { ID: string }[];
}

async function magicLinkFor(email: string): Promise<string> {
  const query = encodeURIComponent(`to:"${email}"`);
  for (let i = 0; i < 30; i++) {
    const search = (await (await fetch(`${MAILPIT}/api/v1/search?query=${query}`)).json()) as MailpitSearch;
    const id = search.messages[0]?.ID;
    if (id) {
      const msg = (await (await fetch(`${MAILPIT}/api/v1/message/${id}`)).json()) as { Text: string };
      const link = msg.Text.match(/https?:\/\/\S+\/api\/auth\/callback\/nodemailer\S+/)?.[0];
      if (link) return link;
    }
    await new Promise((r) => setTimeout(r, 500));
  }
  throw new Error(`no magic link for ${email}`);
}

async function signUp(page: Page, email: string) {
  await page.goto("/");
  await expect(page).toHaveURL(/\/login/);
  await page.getByLabel("Email").fill(email);
  await page.getByRole("button", { name: "Email me a sign-in link" }).click();
  await expect(page.getByText("Check your email")).toBeVisible();
  await page.goto(await magicLinkFor(email));
}

test("two users sign up and each sees their own empty dashboard", async ({ browser }, info) => {
  const run = `${info.project.name}-${Date.now()}`;
  const users = [`alice-${run}@example.com`, `bob-${run}@example.com`];

  for (const email of users) {
    const context = await browser.newContext();
    const page = await context.newPage();
    await signUp(page, email);

    await expect(page.getByTestId("user-email")).toHaveText(email);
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
