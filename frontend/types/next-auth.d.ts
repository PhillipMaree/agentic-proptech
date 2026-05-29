// Module augmentation: the Keycloak access token (and its expiry) are carried
// on the JWT and surfaced on the Session so server-side routes can forward it.
import "next-auth";
import "next-auth/jwt";

declare module "next-auth" {
  interface Session {
    accessToken?: string;
  }
}

declare module "next-auth/jwt" {
  interface JWT {
    accessToken?: string;
    expiresAt?: number;
  }
}
