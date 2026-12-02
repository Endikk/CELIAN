// U02, the none implementation (ADR-019, lite profile): no sign-in, a state
// that says so, no token.
import { describe, expect, it } from "vitest";
import { createNoAuthenticator } from "../../src/auth/none";

describe("none", () => {
  it("reports an unprotected session", async () => {
    const authenticator = createNoAuthenticator();

    expect(authenticator.kind).toBe("none");
    expect(await authenticator.start()).toEqual({ status: "unprotected" });
  });

  it("holds no token and starts no redirect", async () => {
    const authenticator = createNoAuthenticator();

    expect(await authenticator.getAccessToken()).toBeUndefined();
    expect(await authenticator.reauthenticate()).toBe(false);
    await expect(authenticator.signIn()).resolves.toBeUndefined();
    await expect(authenticator.signOut()).resolves.toBeUndefined();
  });
});
