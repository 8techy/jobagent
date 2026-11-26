import { expect, type Page } from "@playwright/test";

// Magic-link emails are read from the local Mailpit sink, never a real inbox.
const MAILPIT = process.env.MAILPIT_URL ?? "http://localhost:8025";

interface MailpitSearch {
  messages: { ID: string }[];
}

export async function magicLinkFor(email: string): Promise<string> {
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

export async function signUp(page: Page, email: string) {
  await page.goto("/");
  await expect(page).toHaveURL(/\/login/);
  await page.getByLabel("Email").fill(email);
  await page.getByRole("button", { name: "Email me a sign-in link" }).click();
  await expect(page.getByText("Check your email")).toBeVisible();
  await page.goto(await magicLinkFor(email));
  await expect(page.getByTestId("user-email")).toHaveText(email);
}

export function uniqueEmail(prefix: string, project: string): string {
  return `${prefix}-${project}-${Date.now()}-${Math.floor(Math.random() * 1e6)}@example.com`;
}
