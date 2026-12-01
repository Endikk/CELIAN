// Entry point of the front, loaded by index.html.
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { AuthGate } from "./auth/AuthGate";
import { buildAuthenticator } from "./auth/build";
import { useAuthenticator } from "./auth/session";
import { NotesScreen } from "./screens/NotesScreen";
import "./styles.css";

const container = document.getElementById("root");
if (container === null) {
  throw new Error("index.html has no element with the id root.");
}
const root = createRoot(container);

void buildAuthenticator().then((authenticator) => {
  useAuthenticator(authenticator);
  root.render(
    <StrictMode>
      <AuthGate authenticator={authenticator}>
        <NotesScreen />
      </AuthGate>
    </StrictMode>,
  );
});
