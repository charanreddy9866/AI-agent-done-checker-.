import { expect, it } from "vitest";
import { formatDay, formatSize, guessKind } from "@/lib/format";

it.each([
  ["screenshot.PNG", "image"],
  ["change.patch", "diff"],
  ["README.md", "document"],
  ["test-results.txt", "test_results"],
  ["server.log", "log"],
  ["src/auth.py", "source_file"],
])("guesses that %s is %s", (name, kind) => {
  expect(guessKind(name)).toBe(kind);
});

it("formats sizes and days", () => {
  expect([formatSize(12), formatSize(4200), formatSize(2_500_000)]).toEqual(["12 bytes", "4 kB", "2.5 MB"]);
  expect(formatDay("2026-01-31")).toBe("Jan 31");
});
