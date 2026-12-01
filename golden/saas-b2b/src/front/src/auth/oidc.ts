// Sign-in on the local target: the authorization code flow with PKCE S256 against
// the identity provider of the realm app, by oidc-client-ts (ADR-019). The token stays in the memory of the page:
// userStore is InMemoryWebStorage. The interaction state, the PKCE verifier among
// it, goes to sessionStorage for the length of the redirect. This file never
// turns PKCE off, and the library asks for the code flow only.
import {
  InMemoryWebStorage,
  OidcClient,
  UserManager,
  WebStorageStateStore,
  type OidcMetadata,
  type UserManagerSettings,
} from "oidc-client-ts";
import type { Authenticator, SessionState } from "./types";

export const CLIENT_ID = "saas-b2b-front";
// The provider and the front share an origin behind the gateway: the realm sits under /realms/app.
export const REALM_PATH = "/realms/app";
const SIGNED_OUT_KEY = "saas-b2b.signed-out";
const REAUTH_KEY = "saas-b2b.reauth";
const REAUTH_GUARD_MS = 60_000;

export const SIGN_IN_FAILED_MESSAGE = "The sign-in did not complete. Try again.";

export type OidcOptions = {
  readonly origin: string;
  // Made-up metadata for the tests; the build reads the discovery document of the realm.
  readonly metadata?: Partial<OidcMetadata>;
  readonly navigate?: (url: string) => void;
};

export function createOidcAuthenticator(options: OidcOptions): Authenticator {
  const returnAddress = `${options.origin}/`;
  const navigate = options.navigate ?? ((url: string) => window.location.assign(url));
  const settings: UserManagerSettings = {
    authority: `${options.origin}${REALM_PATH}`,
    client_id: CLIENT_ID,
    redirect_uri: returnAddress,
    post_logout_redirect_uri: returnAddress,
    response_type: "code",
    response_mode: "query",
    scope: "openid",
    loadUserInfo: false,
    automaticSilentRenew: false,
    monitorSession: false,
    metadata: options.metadata,
    userStore: new WebStorageStateStore({ store: new InMemoryWebStorage() }),
    stateStore: new WebStorageStateStore({ store: window.sessionStorage }),
  };
  // The address builders sit on a private client inside UserManager and cannot give a
  // URL without leaving the page. A second client with the same settings and the same
  // state store builds the addresses; UserManager finishes the return and holds the user.
  const manager = new UserManager(settings);
  const client = new OidcClient(settings);

  // The renewal in flight, shared by every caller that needs a token meanwhile.
  let renewal: Promise<string | undefined> | undefined;

  // Reads the user again first: a caller that saw an expired token just before
  // another renewal ended finds the renewed one, and sends nothing.
  async function renewAccessToken(): Promise<string | undefined> {
    const user = await manager.getUser();
    if (user === null) {
      return undefined;
    }
    if (!user.expired) {
      return user.access_token;
    }
    if (user.refresh_token === undefined) {
      return undefined;
    }
    try {
      return (await manager.signinSilent())?.access_token;
    } catch {
      return undefined;
    }
  }

  async function signIn(): Promise<void> {
    window.sessionStorage.removeItem(SIGNED_OUT_KEY);
    const request = await client.createSigninRequest({});
    navigate(request.url);
  }

  async function finishSignIn(): Promise<SessionState> {
    try {
      await manager.signinRedirectCallback(window.location.href);
      return { status: "signedIn" };
    } catch {
      return { status: "failed", message: SIGN_IN_FAILED_MESSAGE };
    } finally {
      cleanAddress();
    }
  }

  return {
    kind: "oidc",
    signIn,

    async start() {
      const params = new URLSearchParams(window.location.search);
      if (params.has("state") && (params.has("code") || params.has("error"))) {
        return finishSignIn();
      }
      const user = await manager.getUser();
      if (user !== null && !user.expired) {
        return { status: "signedIn" };
      }
      return window.sessionStorage.getItem(SIGNED_OUT_KEY) === null
        ? { status: "signedOut" }
        : { status: "signedOut", afterSignOut: true };
    },

    async signOut() {
      const user = await manager.getUser();
      window.sessionStorage.setItem(SIGNED_OUT_KEY, "1");
      await manager.removeUser();
      try {
        const request = await client.createSignoutRequest({
          id_token_hint: user?.id_token,
          post_logout_redirect_uri: returnAddress,
        });
        navigate(request.url);
      } catch {
        navigate(returnAddress);
      }
    },

    async getAccessToken() {
      const user = await manager.getUser();
      if (user === null) {
        return undefined;
      }
      if (!user.expired) {
        return user.access_token;
      }
      if (user.refresh_token === undefined) {
        return undefined;
      }
      // One renewal at a time: with refresh token rotation, a second renewal sent with
      // the same refresh token would be refused and could end the session.
      renewal ??= renewAccessToken().finally(() => {
        renewal = undefined;
      });
      return renewal;
    },

    async reauthenticate() {
      const last = Number(window.sessionStorage.getItem(REAUTH_KEY));
      if (Number.isFinite(last) && Date.now() - last < REAUTH_GUARD_MS) {
        return false;
      }
      window.sessionStorage.setItem(REAUTH_KEY, String(Date.now()));
      await manager.removeUser();
      await signIn();
      return true;
    },
  };
}

// Removes code, state and the other parameters of the return from the address,
// without a new history entry.
function cleanAddress(): void {
  window.history.replaceState(window.history.state, "", window.location.pathname);
}
