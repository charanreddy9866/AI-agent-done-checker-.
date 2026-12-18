"use client";

import { Plus, X } from "lucide-react";
import { useId, useState, type FormEvent } from "react";
import { api } from "@/lib/api";
import { useAction } from "@/lib/hooks";
import type { CriterionInput, TaskInput } from "@/lib/types";
import { Button, ErrorNote, Field } from "./ui";

interface Row extends CriterionInput {
  key: number;
}

export function TaskForm({
  initial,
  submitLabel,
  onSubmit,
}: {
  initial?: TaskInput;
  submitLabel: string;
  onSubmit: (input: TaskInput) => Promise<void>;
}) {
  const [title, setTitle] = useState(initial?.title ?? "");
  const [description, setDescription] = useState(initial?.description ?? "");
  const [outcome, setOutcome] = useState(initial?.expected_outcome ?? "");
  const [rows, setRows] = useState<Row[]>(() =>
    (initial?.criteria ?? []).map(({ text, weight }, key) => ({ text, weight, key })),
  );
  const [nextKey, setNextKey] = useState(rows.length);
  const [found, setFound] = useState("");
  const save = useAction();
  const suggest = useAction();
  const heading = useId();

  const add = (texts: string[]) => {
    setRows((old) => [...old, ...texts.map((text, i) => ({ text, weight: 1, key: nextKey + i }))]);
    setNextKey((key) => key + texts.length);
  };
  const change = (key: number, part: Partial<CriterionInput>) =>
    setRows((old) => old.map((row) => (row.key === key ? { ...row, ...part } : row)));

  const findCriteria = () =>
    suggest.run(async () => {
      setFound("");
      const { criteria } = await api.suggest(description, outcome);
      const known = new Set(rows.map((row) => row.text.trim().toLowerCase()));
      const fresh = criteria.filter((text) => !known.has(text.toLowerCase()));
      add(fresh);
      setFound(
        fresh.length
          ? `Criteria added: ${fresh.length}. Check them before you save.`
          : "No new criteria found in the task.",
      );
    });

  const submit = (event: FormEvent) => {
    event.preventDefault();
    const criteria = rows
      .filter((row) => row.text.trim())
      .map(({ text, weight }) => ({ text: text.trim(), weight }));
    void save.run(() => onSubmit({ title, description, expected_outcome: outcome, criteria }));
  };

  return (
    <form onSubmit={submit} className="grid max-w-3xl gap-6">
      <Field label="Title">
        <input required maxLength={200} value={title} onChange={(e) => setTitle(e.target.value)} />
      </Field>
      <Field label="What was the agent asked to do?">
        <textarea
          required
          rows={7}
          maxLength={50000}
          value={description}
          onChange={(e) => setDescription(e.target.value)}
        />
      </Field>
      <Field label="Expected outcome (optional)">
        <textarea rows={3} maxLength={50000} value={outcome} onChange={(e) => setOutcome(e.target.value)} />
      </Field>

      <section aria-labelledby={heading} className="grid gap-3">
        <div>
          <h2 id={heading}>Acceptance criteria</h2>
          <p className="text-mute">
            Each one is checked against the evidence. A higher weight counts more in the score.
          </p>
        </div>
        {rows.map((row, index) => (
          <div key={row.key} className="flex flex-wrap items-center gap-2">
            <input
              className="min-w-0 flex-1 basis-60"
              aria-label={`Criterion ${index + 1}`}
              minLength={3}
              maxLength={500}
              value={row.text}
              onChange={(e) => change(row.key, { text: e.target.value })}
            />
            <label className="flex items-center gap-2 text-sm">
              Weight
              <select
                value={row.weight}
                onChange={(e) => change(row.key, { weight: Number(e.target.value) })}
              >
                {[1, 2, 3, 4, 5].map((weight) => (
                  <option key={weight}>{weight}</option>
                ))}
              </select>
            </label>
            <Button
              aria-label={`Remove criterion ${index + 1}`}
              onClick={() => setRows((old) => old.filter((other) => other.key !== row.key))}
            >
              <X size={18} aria-hidden />
            </Button>
          </div>
        ))}
        <div className="flex flex-wrap gap-2">
          <Button onClick={() => add([""])} disabled={rows.length >= 50}>
            <Plus size={18} aria-hidden />
            Add criterion
          </Button>
          <Button
            onClick={findCriteria}
            busy={suggest.busy}
            disabled={!description.trim() || rows.length >= 50}
          >
            Find criteria in the task
          </Button>
        </div>
        <p role="status" className="text-sm text-mute">
          {found}
        </p>
        <ErrorNote message={suggest.error} />
      </section>

      <ErrorNote message={save.error} />
      <div>
        <Button type="submit" look="main" busy={save.busy}>
          {submitLabel}
        </Button>
      </div>
    </form>
  );
}
