// Sign-in of the lite profile (ADR-019): there is no identity provider, the API
// runs with AUTH_MODE Disabled and a fixed subject. The gate shows a banner.
import type { Authenticator } from "./types";

export function createNoAuthenticator(): Authenticator {
  return {
    kind: "none",
    start: async () => ({ status: "unprotected" }),
    signIn: async () => undefined,
    signOut: async () => undefined,
    getAccessToken: async () => undefined,
    reauthenticate: async () => false,
  };
}
