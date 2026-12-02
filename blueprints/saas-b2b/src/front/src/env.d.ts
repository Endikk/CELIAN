interface ImportMetaEnv {
  // oidc, none or google: the sign-in that this build carries (src/auth/build.ts).
  readonly VITE_AUTH_IMPL?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
