// U02, AU25 (ADR-019, conditions 7 and 12): the gate shows what the session
// state says, and the build picks the implementation or fails closed.
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AuthGate } from "../../src/auth/AuthGate";
import { pickAuthenticator } from "../../src/auth/pick";
import { fakeAuthenticator } from "./fakeAuthenticator";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

function app() {
  return <p>The notes screen</p>;
}

describe("the gate", () => {
  it("shows the application once the user is signed in, with a sign-out button", async () => {
    const authenticator = fakeAuthenticator({ state: { status: "signedIn" } });

    render(<AuthGate authenticator={authenticator}>{app()}</AuthGate>);

    expect(await screen.findByText("The notes screen")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Sign out" }));
    expect(authenticator.signOut).toHaveBeenCalledTimes(1);
  });

  it("shows nothing of the application while the session is read", () => {
    const authenticator = fakeAuthenticator();
    authenticator.start.mockReturnValue(new Promise(() => undefined));

    render(<AuthGate authenticator={authenticator}>{app()}</AuthGate>);

    expect(screen.queryByText("The notes screen")).toBeNull();
    expect(screen.getByText("Checking your session")).toBeTruthy();
  });

  it("starts the sign-in by itself when nobody is signed in", async () => {
    const authenticator = fakeAuthenticator({ state: { status: "signedOut" } });

    render(<AuthGate authenticator={authenticator}>{app()}</AuthGate>);

    await waitFor(() => expect(authenticator.signIn).toHaveBeenCalledTimes(1));
    expect(screen.queryByText("The notes screen")).toBeNull();
  });

  it("waits for a click after a sign-out instead of signing in again", async () => {
    const authenticator = fakeAuthenticator({ state: { status: "signedOut", afterSignOut: true } });

    render(<AuthGate authenticator={authenticator}>{app()}</AuthGate>);

    const button = await screen.findByRole("button", { name: "Sign in" });
    expect(authenticator.signIn).not.toHaveBeenCalled();
    fireEvent.click(button);
    expect(authenticator.signIn).toHaveBeenCalledTimes(1);
  });

  it("shows the error of a failed session and no application", async () => {
    const authenticator = fakeAuthenticator({ state: { status: "failed", message: "The sign-in was refused." } });

    render(<AuthGate authenticator={authenticator}>{app()}</AuthGate>);

    expect((await screen.findByRole("alert")).textContent).toContain("The sign-in was refused.");
    expect(screen.queryByText("The notes screen")).toBeNull();
  });

  it("shows a banner and the application when authentication is turned off (lite profile)", async () => {
    const authenticator = fakeAuthenticator({ kind: "none", state: { status: "unprotected" } });

    render(<AuthGate authenticator={authenticator}>{app()}</AuthGate>);

    expect(await screen.findByText("The notes screen")).toBeTruthy();
    expect(screen.getByRole("status").textContent).toContain("Authentication is turned off");
    expect(screen.queryByRole("button", { name: "Sign out" })).toBeNull();
  });
});

describe("the implementation of the build (AU25)", () => {
  const loaders = {
    oidc: async () => fakeAuthenticator({ kind: "oidc" }),
    none: async () => fakeAuthenticator({ kind: "none" }),
  };

  it("picks the implementation that the build names", async () => {
    expect((await pickAuthenticator("oidc", loaders)).kind).toBe("oidc");
    expect((await pickAuthenticator("none", loaders)).kind).toBe("none");
  });

  it("fails closed on an unknown or missing implementation", async () => {
    for (const impl of ["Disabled", "google", "", undefined]) {
      const authenticator = await pickAuthenticator(impl, loaders);
      expect(authenticator.kind).toBe("unavailable");
      expect((await authenticator.start()).status).toBe("failed");
      expect(await authenticator.getAccessToken()).toBeUndefined();
    }
  });
});
