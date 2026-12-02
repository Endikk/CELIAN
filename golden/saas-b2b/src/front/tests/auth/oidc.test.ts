// U02, AU22 to AU25 (ADR-019, conditions 1 and 2): the real oidc-client-ts
// with made-up metadata. The authorization address is the one the library
// builds; the token never reaches a Storage; the address is cleaned at return.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { createOidcAuthenticator } from "../../src/auth/oidc";

const ORIGIN = "http://localhost:18080";
const AUTHORITY = `${ORIGIN}/realms/app`;
const ACCESS_TOKEN = "access-token-that-must-stay-in-memory";

const metadata = {
  issuer: AUTHORITY,
  authorization_endpoint: `${AUTHORITY}/protocol/openid-connect/auth`,
  token_endpoint: `${AUTHORITY}/protocol/openid-connect/token`,
  end_session_endpoint: `${AUTHORITY}/protocol/openid-connect/logout`,
  jwks_uri: `${AUTHORITY}/protocol/openid-connect/certs`,
};

function base64Url(value: unknown): string {
  return btoa(JSON.stringify(value)).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

function idToken(nonce: string | null): string {
  const now = Math.floor(Date.now() / 1000);
  const claims = { iss: AUTHORITY, aud: "saas-b2b-front", sub: "user-1", iat: now, exp: now + 300, nonce };
  return `${base64Url({ alg: "RS256", typ: "JWT" })}.${base64Url(claims)}.c2ln`;
}

function make(navigated: string[]) {
  return createOidcAuthenticator({
    origin: ORIGIN,
    metadata,
    navigate: (url) => {
      navigated.push(url);
    },
  });
}

beforeEach(() => {
  window.history.replaceState(null, "", "/");
  sessionStorage.clear();
  localStorage.clear();
});

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

describe("the authorization address (AU23)", () => {
  it("asks for the code flow with a S256 challenge, for the front client, returning to /", async () => {
    const navigated: string[] = [];

    await make(navigated).signIn();

    const url = new URL(navigated[0] ?? "");
    expect(`${url.origin}${url.pathname}`).toBe(metadata.authorization_endpoint);
    expect(url.searchParams.get("response_type")).toBe("code");
    expect(url.searchParams.get("code_challenge_method")).toBe("S256");
    expect(url.searchParams.get("code_challenge")).toMatch(/^[A-Za-z0-9_-]{43}$/);
    expect(url.searchParams.get("client_id")).toBe("saas-b2b-front");
    expect(url.searchParams.get("redirect_uri")).toBe(`${ORIGIN}/`);
    expect(url.searchParams.get("scope")).toBe("openid");
    expect(url.searchParams.get("response_mode")).toBe("query");
  });

  it("never asks for an implicit or plain-challenge flow", async () => {
    const navigated: string[] = [];

    await make(navigated).signIn();

    const url = new URL(navigated[0] ?? "");
    expect(url.searchParams.get("response_type")).not.toMatch(/token/);
    expect(url.searchParams.get("code_challenge_method")).not.toBe("plain");
  });
});

async function completeSignIn(
  navigated: string[],
  authenticator = make(navigated),
  tokenFields: Record<string, unknown> = {},
) {
  await authenticator.signIn();
  const url = new URL(navigated[0] ?? "");
  const state = url.searchParams.get("state");
  const nonce = url.searchParams.get("nonce");
  vi.stubGlobal(
    "fetch",
    vi.fn(async () =>
      new Response(
        JSON.stringify({
          access_token: ACCESS_TOKEN,
          id_token: idToken(nonce),
          token_type: "Bearer",
          expires_in: 300,
          scope: "openid",
          ...tokenFields,
        }),
        { status: 200, headers: { "Content-Type": "application/json" } },
      ),
    ),
  );
  window.history.replaceState(null, "", `/?code=abc&state=${state}&session_state=s1&iss=${encodeURIComponent(AUTHORITY)}`);
  return authenticator;
}

describe("the return from the sign-in (AU24)", () => {
  it("signs the user in and removes code and state from the address", async () => {
    const navigated: string[] = [];
    const authenticator = await completeSignIn(navigated);

    const state = await authenticator.start();

    expect(state).toEqual({ status: "signedIn" });
    expect(window.location.search).toBe("");
    expect(window.location.pathname).toBe("/");
    expect(await authenticator.getAccessToken()).toBe(ACCESS_TOKEN);
  });

  it("reports a refused sign-in without keeping the error parameters in the address", async () => {
    const navigated: string[] = [];
    const authenticator = make(navigated);
    await authenticator.signIn();
    const state = new URL(navigated[0] ?? "").searchParams.get("state");
    window.history.replaceState(null, "", `/?error=access_denied&state=${state}`);

    const result = await authenticator.start();

    expect(result.status).toBe("failed");
    expect(window.location.search).toBe("");
  });

  it("reports a signed-out session when nothing is held and nothing came back", async () => {
    const result = await make([]).start();

    expect(result).toEqual({ status: "signedOut" });
  });
});

describe("where the token lives (AU22)", () => {
  it("writes no token to localStorage or sessionStorage, before, during and after the return", async () => {
    const written: string[] = [];
    const setItem = Storage.prototype.setItem;
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(function (this: Storage, key: string, value: string) {
      written.push(`${key}=${value}`);
      setItem.call(this, key, value);
    });
    const navigated: string[] = [];
    const authenticator = await completeSignIn(navigated);

    await authenticator.start();
    await authenticator.getAccessToken();

    const everything = [...written, JSON.stringify({ ...localStorage }), JSON.stringify({ ...sessionStorage })].join("\n");
    expect(everything).not.toContain(ACCESS_TOKEN);
    expect(everything).not.toContain("access_token");
    expect(everything).not.toContain("id_token");
    expect(localStorage.length).toBe(0);
  });

  it("keeps the interaction state in sessionStorage during the redirect, not in localStorage", async () => {
    await make([]).signIn();

    expect(sessionStorage.length).toBeGreaterThan(0);
    expect(localStorage.length).toBe(0);
  });

  it("loses the token on a new page load and signs in again by redirection", async () => {
    const navigated: string[] = [];
    const first = await completeSignIn(navigated);
    await first.start();

    const reloaded = make(navigated);

    expect(await reloaded.start()).toEqual({ status: "signedOut" });
    expect(await reloaded.getAccessToken()).toBeUndefined();
  });
});

describe("signing out and signing in again after a 401", () => {
  it("goes to the end-session address of the issuer and remembers the sign-out", async () => {
    const navigated: string[] = [];
    const authenticator = await completeSignIn(navigated);
    await authenticator.start();

    await authenticator.signOut();

    const url = new URL(navigated.at(-1) ?? "");
    expect(`${url.origin}${url.pathname}`).toBe(metadata.end_session_endpoint);
    expect(url.searchParams.get("post_logout_redirect_uri")).toBe(`${ORIGIN}/`);
    expect(await make([]).start()).toEqual({ status: "signedOut", afterSignOut: true });
  });

  it("starts one new sign-in after a 401, and no second one within the guard delay (no loop)", async () => {
    const navigated: string[] = [];
    const authenticator = make(navigated);

    const first = await authenticator.reauthenticate();
    const second = await authenticator.reauthenticate();

    expect(first).toBe(true);
    expect(second).toBe(false);
    expect(navigated).toHaveLength(1);
  });
});

const RENEWED_TOKEN = "renewed-access-token";

function tokenAnswer(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

// A signed-in user whose access token has expired, with a refresh token. The clock moves
// by Date only: the library reads Date.now, and the promises keep their own pace.
async function expiredSession() {
  const navigated: string[] = [];
  const authenticator = await completeSignIn(navigated, make(navigated), { expires_in: 1, refresh_token: "refresh-1" });
  await authenticator.start();
  vi.useFakeTimers({ toFake: ["Date"] });
  vi.setSystemTime(Date.now() + 10_000);
  return authenticator;
}

describe("renewing the access token (AU25, review of 2026-12-01)", () => {
  it("shares one renewal between callers that arrive together, never two in parallel", async () => {
    const authenticator = await expiredSession();
    let release: () => void = () => undefined;
    const gate = new Promise<void>((resolve) => {
      release = resolve;
    });
    const renewal = vi.fn(async () => {
      await gate;
      return tokenAnswer(200, { access_token: RENEWED_TOKEN, token_type: "Bearer", expires_in: 300, scope: "openid" });
    });
    vi.stubGlobal("fetch", renewal);

    const calls = [authenticator.getAccessToken(), authenticator.getAccessToken(), authenticator.getAccessToken()];
    await vi.waitFor(() => expect(renewal).toHaveBeenCalled());
    release();

    expect(await Promise.all(calls)).toEqual([RENEWED_TOKEN, RENEWED_TOKEN, RENEWED_TOKEN]);
    expect(renewal).toHaveBeenCalledTimes(1);
  });

  it("serves the renewed token afterwards without renewing again", async () => {
    const authenticator = await expiredSession();
    const renewal = vi.fn(async () =>
      tokenAnswer(200, { access_token: RENEWED_TOKEN, token_type: "Bearer", expires_in: 300, scope: "openid" }),
    );
    vi.stubGlobal("fetch", renewal);

    const first = await authenticator.getAccessToken();
    const second = await authenticator.getAccessToken();

    expect([first, second]).toEqual([RENEWED_TOKEN, RENEWED_TOKEN]);
    expect(renewal).toHaveBeenCalledTimes(1);
  });

  it("gives no token to every waiting caller when the renewal fails, and tries again on the next call", async () => {
    const authenticator = await expiredSession();
    const failing = vi.fn(async () => tokenAnswer(400, { error: "invalid_grant" }));
    vi.stubGlobal("fetch", failing);

    const failed = await Promise.all([authenticator.getAccessToken(), authenticator.getAccessToken()]);

    expect(failed).toEqual([undefined, undefined]);
    expect(failing).toHaveBeenCalledTimes(1);

    const working = vi.fn(async () =>
      tokenAnswer(200, { access_token: RENEWED_TOKEN, token_type: "Bearer", expires_in: 300, scope: "openid" }),
    );
    vi.stubGlobal("fetch", working);

    expect(await authenticator.getAccessToken()).toBe(RENEWED_TOKEN);
    expect(working).toHaveBeenCalledTimes(1);
  });
});
