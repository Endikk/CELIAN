// The implementation of this build. VITE_AUTH_IMPL is a build argument of the
// image, set by the target (oidc or none on local, google on gcp): Vite writes
// its value into the code, so the branches below of the other implementations
// are dropped and a build carries one implementation only (ADR-019, condition 11).
import { pickAuthenticator, type Loaders } from "./pick";

const implementation = import.meta.env.VITE_AUTH_IMPL;
const loaders: Record<string, Loaders[string]> = {};

if (implementation === "oidc") {
  loaders.oidc = async () => (await import("./oidc")).createOidcAuthenticator({ origin: window.location.origin });
}
if (implementation === "none") {
  loaders.none = async () => (await import("./none")).createNoAuthenticator();
}

export function buildAuthenticator() {
  return pickAuthenticator(implementation, loaders);
}
