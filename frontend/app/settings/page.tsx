"use client";

import { useState, type FormEvent } from "react";
import { useSession } from "@/components/shell";
import { Button, ConfirmButton, Empty, ErrorNote, Field, Loading, PageTitle } from "@/components/ui";
import { api } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { useAction, useLoad } from "@/lib/hooks";

export default function SettingsPage() {
  const canEdit = useSession().user?.role !== "viewer";
  const { data, error, reload } = useLoad("tokens", api.tokens);
  const [token, setToken] = useState("");
  const action = useAction();

  const create = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = event.currentTarget;
    const name = String(new FormData(form).get("name"));
    void action.run(async () => {
      setToken((await api.createToken(name)).token);
      form.reset();
      reload();
    });
  };

  return (
    <>
      <PageTitle title="API tokens" />
      <div className="grid max-w-3xl gap-6">
        <p>
          Scripts and CI jobs use a token to send results to this server. The{" "}
          <a href="/api/docs" className="underline">
            API documentation
          </a>{" "}
          lists every endpoint.
        </p>
        {canEdit && (
          <form onSubmit={create} className="flex flex-wrap items-end gap-3">
            <div className="flex-1 basis-60">
              <Field label="Name of the new token">
                <input name="name" required maxLength={80} />
              </Field>
            </div>
            <Button type="submit" look="main" busy={action.busy}>
              Create token
            </Button>
          </form>
        )}
        {token && (
          <div className="note" data-tone="good" role="status">
            <div className="min-w-0 text-ink">
              <p className="font-semibold">Copy this token now. It is not shown again.</p>
              <code className="break-all">{token}</code>
            </div>
          </div>
        )}
        <ErrorNote message={action.error} />
        <ErrorNote message={error} retry={reload} />
        {!data && !error && <Loading label="Loading tokens" />}
        {data?.length === 0 && (
          <Empty title="No tokens yet">Create one for each script, so you can remove it alone.</Empty>
        )}
        {data && data.length > 0 && (
          <ul className="rows">
            {data.map((item) => (
              <li key={item.id} className="flex flex-wrap items-center justify-between gap-2">
                <span className="min-w-0">
                  <span className="break-words font-semibold">{item.name}</span>
                  <span className="block text-sm text-mute">
                    Created {formatDate(item.created_at)}
                    {item.last_used_at ? `, last used ${formatDate(item.last_used_at)}` : ", never used"}
                  </span>
                </span>
                <ConfirmButton
                  label="Delete"
                  question="Delete this token?"
                  busy={action.busy}
                  onConfirm={() =>
                    action.run(async () => {
                      await api.deleteToken(item.id);
                      setToken("");
                      reload();
                    })
                  }
                />
              </li>
            ))}
          </ul>
        )}
      </div>
    </>
  );
}
