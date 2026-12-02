// A test double of the Authenticator interface (ADR-019, condition 12): the
// same contract as each implementation, answers and calls kept in memory.
import { vi } from "vitest";
import type { Authenticator, SessionState } from "../../src/auth/types";

export type FakeOptions = {
  readonly kind?: Authenticator["kind"];
  readonly state?: SessionState;
  readonly token?: string | undefined;
  readonly reauthStarts?: boolean;
};

export function fakeAuthenticator(options: FakeOptions = {}) {
  const authenticator = {
    kind: options.kind ?? "oidc",
    start: vi.fn(async (): Promise<SessionState> => options.state ?? { status: "signedIn" }),
    signIn: vi.fn(async () => undefined),
    signOut: vi.fn(async () => undefined),
    getAccessToken: vi.fn(async () => ("token" in options ? options.token : "test-access-token")),
    reauthenticate: vi.fn(async () => options.reauthStarts ?? true),
  } satisfies Authenticator;
  return authenticator;
}
