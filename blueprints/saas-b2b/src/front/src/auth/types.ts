// The sign-in interface of the front (ADR-019). The common code knows this
// interface and nothing else: no provider address, no SDK of a target. Each
// implementation lives in its own file and a build carries one of them.

export type SessionState =
  | { readonly status: "loading" }
  | { readonly status: "signedIn" }
  // Nobody is signed in. afterSignOut is true when the user has just asked to leave.
  | { readonly status: "signedOut"; readonly afterSignOut?: boolean }
  // The lite profile: authentication is turned off, the API checks no token.
  | { readonly status: "unprotected" }
  | { readonly status: "failed"; readonly message: string };

export interface Authenticator {
  readonly kind: "oidc" | "none" | "google" | "unavailable";
  // Reads where the session stands, and finishes a sign-in that comes back from the provider.
  start(): Promise<SessionState>;
  // Leaves the page for the sign-in of the provider.
  signIn(): Promise<void>;
  signOut(): Promise<void>;
  // The access token of the signed-in user, or undefined. Never written to a Storage.
  getAccessToken(): Promise<string | undefined>;
  // After a 401: starts a new sign-in and says true, or says false when it must not (no
  // provider, or one was started a moment ago, which would make a loop).
  reauthenticate(): Promise<boolean>;
}
