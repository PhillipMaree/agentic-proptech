import NextAuth from "next-auth";
import Keycloak from "next-auth/providers/keycloak";

/**
 * Auth.js (NextAuth v5) with the Keycloak provider — Authorization Code + PKCE.
 * The user's access token is carried in the JWT and exposed on the session so the
 * server-side /api/chat route can forward it (Bearer) to the orchestrator, which
 * then performs token exchange down the chain.
 */
export const { handlers, auth, signIn, signOut } = NextAuth({
  providers: [
    Keycloak({
      clientId: process.env.AUTH_KEYCLOAK_ID!,
      clientSecret: process.env.AUTH_KEYCLOAK_SECRET!,
      issuer: process.env.AUTH_KEYCLOAK_ISSUER!,
    }),
  ],
  callbacks: {
    async jwt({ token, account }) {
      if (account?.access_token) {
        token.accessToken = account.access_token;
        token.expiresAt = account.expires_at;
      }
      return token;
    },
    async session({ session, token }) {
      // Surface the raw access token + tenant claim to the app (server-side use).
      (session as Record<string, unknown>).accessToken = token.accessToken;
      return session;
    },
  },
});
