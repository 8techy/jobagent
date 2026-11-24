import "server-only";
import { SignJWT } from "jose";
import { auth } from "@/auth";

// Server-side API client. Mints a 5-minute token for the signed-in user; the browser never
// sees it (docs/DECISIONS.md D5).

export class ApiError extends Error {
  constructor(
    public readonly status: number,
    message: string,
  ) {
    super(message);
  }
}

async function mintToken(email: string, name: string | null, sub: string): Promise<string> {
  const secret = process.env.API_JWT_SECRET;
  if (!secret || secret.length < 32) throw new Error("API_JWT_SECRET is not configured");
  return new SignJWT({ email, name })
    .setProtectedHeader({ alg: "HS256" })
    .setIssuer("jobagent-web")
    .setAudience("jobagent-api")
    .setSubject(sub)
    .setIssuedAt()
    .setExpirationTime("5m")
    .sign(new TextEncoder().encode(secret));
}

export async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const session = await auth();
  const email = session?.user?.email;
  if (!email) throw new ApiError(401, "not signed in");
  const token = await mintToken(email, session.user?.name ?? null, session.user?.id ?? email);
  const res = await fetch(`${process.env.API_INTERNAL_URL ?? "http://localhost:8000"}${path}`, {
    ...init,
    headers: {
      ...init.headers,
      Authorization: `Bearer ${token}`,
      "Content-Type": "application/json",
    },
    cache: "no-store",
  });
  if (!res.ok) throw new ApiError(res.status, await res.text());
  return (await res.json()) as T;
}
