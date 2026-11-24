import PostgresAdapter from "@auth/pg-adapter";
import NextAuth, { type NextAuthConfig } from "next-auth";
import Google from "next-auth/providers/google";
import Nodemailer from "next-auth/providers/nodemailer";
import { Pool } from "pg";
import { authConfig } from "./auth.config";

// Auth.js tables live in the `auth` schema, reached only through the app_auth role
// (docs/DECISIONS.md D4/D5).
let pool: Pool | undefined;
function getPool(): Pool {
  pool ??= new Pool({
    connectionString: process.env.AUTH_DATABASE_URL,
    options: "-c search_path=auth",
    max: 5,
  });
  return pool;
}

export function googleEnabled(): boolean {
  return Boolean(process.env.AUTH_GOOGLE_ID && process.env.AUTH_GOOGLE_SECRET);
}

// Lazy config: env is read per request, so `next build` doesn't need runtime secrets.
export const { handlers, auth, signIn, signOut } = NextAuth((): NextAuthConfig => {
  const providers: NextAuthConfig["providers"] = [
    Nodemailer({ server: process.env.EMAIL_SERVER, from: process.env.EMAIL_FROM }),
  ];
  if (googleEnabled()) providers.push(Google);
  return { ...authConfig, adapter: PostgresAdapter(getPool()), providers };
});
