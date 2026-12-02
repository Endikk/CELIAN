// U02, AU20 and AU21 (ADR-019, conditions 2 and 12): the token goes with every
// call of /api, and a 401 starts one new sign-in, never a loop.
import { afterEach, describe, expect, it, vi } from "vitest";
import { listNotes, readNote } from "../../src/api";
import { useAuthenticator } from "../../src/auth/session";
import { json, problem, stubFetch } from "../fakeApi";
import { fakeAuthenticator } from "./fakeAuthenticator";

afterEach(() => {
  useAuthenticator(undefined);
  vi.unstubAllGlobals();
});

describe("the token on calls of /api (AU20)", () => {
  it("adds the bearer header to a call", async () => {
    useAuthenticator(fakeAuthenticator({ token: "abc.def.ghi" }));
    const fetchMock = stubFetch({ "GET /api/notes": [() => json(200, { items: [] })] });

    await listNotes();

    const headers = fetchMock.mock.calls[0]?.[1]?.headers as Record<string, string>;
    expect(headers.Authorization).toBe("Bearer abc.def.ghi");
  });

  it("adds the same header to every route", async () => {
    useAuthenticator(fakeAuthenticator({ token: "abc.def.ghi" }));
    const id = "3f2b8c1e-5d4a-4e6b-9a7c-1d2e3f4a5b6c";
    const fetchMock = stubFetch({
      "GET /api/notes": [() => json(200, { items: [] })],
      [`GET /api/notes/${id}`]: [() => problem(404, "No note has this id.")],
    });

    await listNotes();
    await readNote(id);

    const sent = fetchMock.mock.calls.map((call) => (call[1]?.headers as Record<string, string>).Authorization);
    expect(sent).toEqual(["Bearer abc.def.ghi", "Bearer abc.def.ghi"]);
  });

  it("sends no Authorization header when the implementation holds no token (lite profile)", async () => {
    useAuthenticator(fakeAuthenticator({ kind: "none", token: undefined }));
    const fetchMock = stubFetch({ "GET /api/notes": [() => json(200, { items: [] })] });

    await listNotes();

    const headers = fetchMock.mock.calls[0]?.[1]?.headers as Record<string, string>;
    expect(headers).not.toHaveProperty("Authorization");
  });
});

describe("a 401 (AU21)", () => {
  it("starts one new sign-in and tells the user", async () => {
    const authenticator = fakeAuthenticator();
    useAuthenticator(authenticator);
    stubFetch({ "GET /api/notes": [() => problem(401, "A valid access token is required.")] });

    const result = await listNotes();

    expect(authenticator.reauthenticate).toHaveBeenCalledTimes(1);
    expect(result.ok).toBe(false);
  });

  it("starts that sign-in once, however many calls answer 401", async () => {
    const authenticator = fakeAuthenticator();
    useAuthenticator(authenticator);
    stubFetch({
      "GET /api/notes": [() => problem(401, "x"), () => problem(401, "x"), () => problem(401, "x")],
    });

    await listNotes();
    await listNotes();
    await listNotes();

    expect(authenticator.reauthenticate).toHaveBeenCalledTimes(1);
  });

  it("does not start a sign-in for another error", async () => {
    const authenticator = fakeAuthenticator();
    useAuthenticator(authenticator);
    stubFetch({ "GET /api/notes": [() => problem(500, "x")] });

    await listNotes();

    expect(authenticator.reauthenticate).not.toHaveBeenCalled();
  });
});
