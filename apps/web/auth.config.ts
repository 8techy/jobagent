import type { NextAuthConfig } from "next-auth";

// Edge-safe part of the Auth.js config (used by middleware). No adapter/DB imports here.

const PUBLIC_PREFIXES = ["/login", "/legal", "/sms-consent"];

export const authConfig = {
  pages: { signIn: "/login", verifyRequest: "/login/check-email", error: "/login" },
  session: { strategy: "jwt", maxAge: 30 * 24 * 60 * 60 },
  providers: [],
  callbacks: {
    authorized({ auth, request }) {
      const { pathname } = request.nextUrl;
      const isPublic = PUBLIC_PREFIXES.some((p) => pathname === p || pathname.startsWith(`${p}/`));
      return isPublic || Boolean(auth?.user?.email);
    },
    session({ session, token }) {
      if (token.sub && session.user) session.user.id = token.sub;
      return session;
    },
  },
} satisfies NextAuthConfig;
