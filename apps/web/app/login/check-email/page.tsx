import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

export default function CheckEmailPage() {
  return (
    <main className="flex min-h-screen items-center justify-center p-4">
      <Card className="w-full max-w-sm">
        <CardHeader>
          <CardTitle>Check your email</CardTitle>
        </CardHeader>
        <CardContent className="text-sm text-muted-foreground">
          We sent you a sign-in link. It expires in 24 hours and can be used once.
        </CardContent>
      </Card>
    </main>
  );
}
