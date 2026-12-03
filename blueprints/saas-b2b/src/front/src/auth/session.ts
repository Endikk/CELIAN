// The authenticator that api.ts uses, set once at start (main.tsx) and read at
// each call. The token goes with every call of /api; a 401 starts one new
// sign-in per page load (ADR-019, condition 2).
import type { Authenticator } from "./types";

let current: Authenticator | undefined;
let reauthRequested = false;

export function useAuthenticator(authenticator: Authenticator | undefined): void {
  current = authenticator;
  reauthRequested = false;
}

export async function accessToken(): Promise<string | undefined> {
  try {
    return await current?.getAccessToken();
  } catch {
    return undefined;
  }
}

export async function onUnauthorized(): Promise<void> {
  if (current === undefined || reauthRequested) {
    return;
  }
  reauthRequested = true;
  await current.reauthenticate();
}
