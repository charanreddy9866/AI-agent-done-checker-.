import { describe, expect, it, vi } from "vitest";
import { api, ApiError, errorMessage } from "@/lib/api";

const reply = (status: number, body: unknown) => new Response(JSON.stringify(body), { status });

function stub(...responses: Response[]) {
  const mock = vi.fn<typeof fetch>();
  for (const response of responses) mock.mockResolvedValueOnce(response);
  vi.stubGlobal("fetch", mock);
  return mock;
}

describe("api", () => {
  it("sends the CSRF token from the session with every change", async () => {
    const fetch = stub(reply(200, { user: { id: "u" }, csrf_token: "abc" }), reply(201, { id: "t" }));
    await api.login("a@example.com", "password");
    await api.createTask({ title: "T", description: "D", expected_outcome: "", criteria: [] });
    expect(fetch.mock.calls[1]?.[1]?.headers).toMatchObject({ "X-CSRF-Token": "abc" });
  });

  it("lets the browser set the content type of uploads", async () => {
    const fetch = stub(reply(201, {}));
    await api.upload("t", "log", new File(["x"], "a.log"));
    const options = fetch.mock.calls[0]?.[1];
    expect(options?.headers).not.toHaveProperty("Content-Type");
    expect((options?.body as FormData).get("kind")).toBe("log");
  });

  it("encodes identifiers in paths", async () => {
    const fetch = stub(reply(200, {}));
    await api.task("../admin/users");
    expect(fetch.mock.calls[0]?.[0]).toBe("/api/v1/tasks/..%2Fadmin%2Fusers");
  });

  it("reports server errors and lost connections", async () => {
    stub(reply(404, { detail: "Task not found." }));
    await expect(api.task("x")).rejects.toEqual(new ApiError(404, "Task not found."));
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("failed")));
    await expect(api.task("x")).rejects.toThrow("The server cannot be reached.");
  });
});

describe("errorMessage", () => {
  it("names the field of a validation error", () => {
    const body = { detail: [{ loc: ["body", "expected_outcome"], msg: "Value error, must be text" }] };
    expect(errorMessage(422, body)).toBe("expected outcome: must be text");
  });
  it.each([null, "oops", {}, { detail: [] }])("has a fallback for %j", (body) => {
    expect(errorMessage(502, body)).toBe("The server answered with an error (502). Try again.");
  });
});
