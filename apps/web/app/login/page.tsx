import Link from "next/link";
import { googleEnabled, signIn } from "@/auth";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";

export const dynamic = "force-dynamic";

const ERRORS: Record<string, string> = {
  OAuthAccountNotLinked: "That email already signed in another way. Use the email link instead.",
  Verification: "That sign-in link has expired or was already used. Request a new one.",
};

export default async function LoginPage({
  searchParams,
}: {
  searchParams: Promise<{ error?: string }>;
}) {
  const { error } = await searchParams;

  async function emailSignIn(formData: FormData) {
    "use server";
    await signIn("nodemailer", { email: String(formData.get("email") ?? ""), redirectTo: "/" });
  }

  async function googleSignIn() {
    "use server";
    await signIn("google", { redirectTo: "/" });
  }

  return (
    <main className="flex min-h-screen items-center justify-center p-4">
      <Card className="w-full max-w-sm">
        <CardHeader>
          <CardTitle>Sign in to jobagent</CardTitle>
          <p className="text-sm text-muted-foreground">New here? Signing in creates your account.</p>
        </CardHeader>
        <CardContent className="space-y-4">
          {error && (
            <p role="alert" className="rounded-md bg-warning p-2 text-sm text-warning-foreground">
              {ERRORS[error] ?? "Sign-in failed. Please try again."}
            </p>
          )}
          <form action={emailSignIn} className="space-y-2">
            <label htmlFor="email" className="text-sm font-medium">
              Email
            </label>
            <Input id="email" name="email" type="email" required autoComplete="email" />
            <Button type="submit" className="w-full">
              Email me a sign-in link
            </Button>
          </form>
          {googleEnabled() && (
            <form action={googleSignIn}>
              <Button type="submit" variant="outline" className="w-full">
                Continue with Google
              </Button>
            </form>
          )}
          <p className="text-xs text-muted-foreground">
            By continuing you agree to the <Link href="/legal/terms" className="underline">Terms</Link>{" "}
            and <Link href="/legal/privacy" className="underline">Privacy Policy</Link>.
          </p>
        </CardContent>
      </Card>
    </main>
  );
}
