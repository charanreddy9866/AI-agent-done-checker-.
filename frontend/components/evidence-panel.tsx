"use client";

import { useState, type FormEvent } from "react";
import { api } from "@/lib/api";
import { formatSize, guessKind, KIND } from "@/lib/format";
import { useAction } from "@/lib/hooks";
import type { EvidenceKind, Task } from "@/lib/types";
import { Button, ConfirmButton, Empty, ErrorNote, Field } from "./ui";

type Way = "file" | "text" | "url";
const WAYS: [Way, string][] = [
  ["file", "Upload a file"],
  ["text", "Paste text"],
  ["url", "Add a URL"],
];
const TEXT_KINDS = (Object.keys(KIND) as EvidenceKind[]).filter((kind) => kind !== "url" && kind !== "image");

function KindSelect({
  value,
  kinds,
  onChange,
}: {
  value: EvidenceKind;
  kinds: EvidenceKind[];
  onChange: (kind: EvidenceKind) => void;
}) {
  return (
    <Field label="Kind">
      <select value={value} onChange={(e) => onChange(e.target.value as EvidenceKind)}>
        {kinds.map((kind) => (
          <option key={kind} value={kind}>
            {KIND[kind]}
          </option>
        ))}
      </select>
    </Field>
  );
}

function AddEvidence({ task, onChange }: { task: string; onChange: () => void }) {
  const [way, setWay] = useState<Way>("file");
  const [kind, setKind] = useState<EvidenceKind>("test_results");
  const [formKey, setFormKey] = useState(0);
  const [file, setFile] = useState<File>();
  const { busy, error, run } = useAction();

  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const text = (name: string) => String(form.get(name) ?? "");
    void run(async () => {
      if (way === "file") {
        if (file) await api.upload(task, kind, file);
        setFile(undefined);
      } else if (way === "url") await api.addUrl(task, text("name"), text("url"));
      else await api.addText(task, kind, text("name"), text("content"));
      setFormKey((key) => key + 1);
      onChange();
    });
  };

  return (
    <div className="rounded-lg bg-panel p-4">
      <fieldset className="mb-4 flex flex-wrap gap-x-5 gap-y-2">
        <legend className="mb-2 font-semibold">Add evidence</legend>
        {WAYS.map(([value, label]) => (
          <label key={value} className="flex min-h-8 items-center gap-2">
            <input
              type="radio"
              name="way"
              checked={way === value}
              onChange={() => {
                setWay(value);
                setFile(undefined);
                if (kind === "image") setKind("test_results");
              }}
            />
            {label}
          </label>
        ))}
      </fieldset>
      <form key={`${way}${formKey}`} onSubmit={submit} className="grid gap-4">
        {way === "file" && (
          <>
            <Field label="File" hint="Text, code, PNG or JPEG, up to 1 MB">
              <input
                type="file"
                onChange={(e) => {
                  const chosen = e.target.files?.[0];
                  setFile(chosen);
                  if (chosen) setKind(guessKind(chosen.name));
                }}
              />
            </Field>
            <KindSelect value={kind} kinds={[...TEXT_KINDS, "image"]} onChange={setKind} />
          </>
        )}
        {way === "text" && (
          <>
            <KindSelect value={kind} kinds={TEXT_KINDS} onChange={setKind} />
            <Field label="Name" hint="For code, use the file path, such as src/auth.py">
              <input name="name" required maxLength={200} />
            </Field>
            <Field label="Content">
              <textarea name="content" required rows={8} className="font-mono text-sm" spellCheck={false} />
            </Field>
          </>
        )}
        {way === "url" && (
          <>
            <Field label="Name">
              <input name="name" required maxLength={200} />
            </Field>
            <Field
              label="Public https URL"
              hint="The server opens it on every verification. A GitHub commit URL proves a push."
            >
              <input
                name="url"
                type="url"
                required
                pattern="https://.+"
                maxLength={2000}
                placeholder="https://"
              />
            </Field>
          </>
        )}
        <ErrorNote message={error} />
        <div>
          <Button type="submit" busy={busy} disabled={way === "file" && !file}>
            Add evidence
          </Button>
        </div>
      </form>
    </div>
  );
}

export function EvidencePanel({
  task,
  canEdit,
  onChange,
}: {
  task: Task;
  canEdit: boolean;
  onChange: () => void;
}) {
  const { busy, error, run } = useAction();
  return (
    <div className="grid gap-4">
      {task.evidence.length === 0 ? (
        <Empty title="No evidence yet">Without evidence, nothing the agent says can be verified.</Empty>
      ) : (
        <ul className="rows">
          {task.evidence.map((item) => (
            <li key={item.id} className="flex flex-wrap items-center justify-between gap-2">
              <span className="min-w-0">
                {item.url ? (
                  <span className="break-all font-semibold">{item.name}</span>
                ) : (
                  <a className="break-all font-semibold" href={api.evidenceLink(task.id, item.id)} download>
                    {item.name}
                  </a>
                )}
                <span className="block break-all text-sm text-mute">
                  {KIND[item.kind]}, {item.url ?? formatSize(item.size)}
                </span>
              </span>
              {canEdit && (
                <ConfirmButton
                  label="Delete"
                  question="Delete this evidence?"
                  busy={busy}
                  onConfirm={() =>
                    run(async () => {
                      await api.deleteEvidence(task.id, item.id);
                      onChange();
                    })
                  }
                />
              )}
            </li>
          ))}
        </ul>
      )}
      <ErrorNote message={error} />
      {canEdit && <AddEvidence task={task.id} onChange={onChange} />}
    </div>
  );
}
