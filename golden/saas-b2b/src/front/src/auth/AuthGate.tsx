// The gate in front of the application: it shows what the session says. Nothing of
// the application renders until the user is signed in, or until authentication is
// known to be off (lite profile), in which case a banner says so (ADR-019).
import { useEffect, useState, type ReactNode } from "react";
import type { Authenticator, SessionState } from "./types";

export function AuthGate({ authenticator, children }: { readonly authenticator: Authenticator; readonly children: ReactNode }) {
  const [session, setSession] = useState<SessionState>({ status: "loading" });

  useEffect(() => {
    let ignore = false;
    void authenticator.start().then((state) => {
      if (!ignore) {
        setSession(state);
      }
    });
    return () => {
      ignore = true;
    };
  }, [authenticator]);

  const signedOutOnItsOwn = session.status === "signedOut" && session.afterSignOut !== true;
  useEffect(() => {
    if (signedOutOnItsOwn) {
      void authenticator.signIn();
    }
  }, [authenticator, signedOutOnItsOwn]);

  switch (session.status) {
    case "loading":
      return <p className="gate">Checking your session</p>;
    case "failed":
      return (
        <p className="gate error" role="alert">
          {session.message}
        </p>
      );
    case "signedOut":
      return session.afterSignOut === true ? (
        <main className="gate">
          <h1>You are signed out</h1>
          <button type="button" onClick={() => void authenticator.signIn()}>
            Sign in
          </button>
        </main>
      ) : (
        <p className="gate">Redirecting to the sign-in page</p>
      );
    case "unprotected":
      return (
        <>
          <p className="banner" role="status">
            Authentication is turned off in this profile: the API checks no token and every call is the same anonymous user.
          </p>
          {children}
        </>
      );
    case "signedIn":
      return (
        <>
          <header className="session-bar">
            <button type="button" className="secondary" onClick={() => void authenticator.signOut()}>
              Sign out
            </button>
          </header>
          {children}
        </>
      );
  }
}
