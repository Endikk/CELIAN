// Picks the implementation that the build names, and fails closed: a build with
// no implementation, or with one this build does not carry, gets an authenticator
// that says so and holds no token (ADR-019, condition 7).
import type { Authenticator } from "./types";

export type Loaders = Readonly<Record<string, () => Promise<Authenticator>>>;

export const UNAVAILABLE_MESSAGE =
  "This build of the front has no sign-in for its target. The application cannot be used.";

export async function pickAuthenticator(implementation: string | undefined, loaders: Loaders): Promise<Authenticator> {
  const load = implementation !== undefined && Object.hasOwn(loaders, implementation) ? loaders[implementation] : undefined;
  return load === undefined ? unavailable() : load();
}

function unavailable(): Authenticator {
  return {
    kind: "unavailable",
    start: async () => ({ status: "failed", message: UNAVAILABLE_MESSAGE }),
    signIn: async () => undefined,
    signOut: async () => undefined,
    getAccessToken: async () => undefined,
    reauthenticate: async () => false,
  };
}
