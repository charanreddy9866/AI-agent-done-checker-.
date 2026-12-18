import { act, renderHook, waitFor } from "@testing-library/react";
import { expect, it } from "vitest";
import { useLoad } from "@/lib/hooks";

it("ignores an old answer that arrives after a newer one", async () => {
  const finish: Record<string, (value: string) => void> = {};
  const load = (key: string) => new Promise<string>((resolve) => (finish[key] = resolve));
  const { result, rerender } = renderHook(({ key }) => useLoad(key, () => load(key)), {
    initialProps: { key: "old" },
  });
  rerender({ key: "new" });
  await act(async () => finish["new"]!("new data"));
  await act(async () => finish["old"]!("old data"));
  await waitFor(() => expect(result.current).toMatchObject({ data: "new data", loading: false }));
});
