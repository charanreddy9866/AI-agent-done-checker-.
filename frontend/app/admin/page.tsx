"use client";

import { useSession } from "@/components/shell";
import { Button, ErrorNote, Loading, PageTitle } from "@/components/ui";
import { api } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { useAction, useLoad } from "@/lib/hooks";

function Users() {
  const me = useSession().user;
  const { data, error, reload } = useLoad("users", api.users);
  const action = useAction();
  const change = (id: string, part: { role?: string; is_active?: boolean }) =>
    action.run(async () => {
      await api.updateUser(id, part);
      reload();
    });
  if (error) return <ErrorNote message={error} retry={reload} />;
  if (!data) return <Loading label="Loading users" />;
  return (
    <>
      <ErrorNote message={action.error} />
      <ul className="rows">
        {data.map((user) => (
          <li key={user.id} className="flex flex-wrap items-center justify-between gap-2">
            <span className="min-w-0">
              <span className="break-all font-semibold">{user.email}</span>
              <span className="block text-sm text-mute">
                {user.is_active ? "Active" : "Disabled"}, joined {formatDate(user.created_at)}
              </span>
            </span>
            {user.id === me?.id ? (
              <span className="text-mute">This is you</span>
            ) : (
              <span className="flex gap-2">
                <select
                  aria-label={`Role of ${user.email}`}
                  value={user.role}
                  disabled={action.busy}
                  onChange={(e) => change(user.id, { role: e.target.value })}
                >
                  <option value="admin">Admin</option>
                  <option value="member">Member</option>
                  <option value="viewer">Viewer</option>
                </select>
                <Button busy={action.busy} onClick={() => change(user.id, { is_active: !user.is_active })}>
                  {user.is_active ? "Disable" : "Enable"}
                </Button>
              </span>
            )}
          </li>
        ))}
      </ul>
    </>
  );
}

function Audit() {
  const { data, error, reload } = useLoad("audit", api.audit);
  if (error) return <ErrorNote message={error} retry={reload} />;
  if (!data) return <Loading label="Loading the audit log" />;
  return (
    <div className="overflow-x-auto">
      <table className="w-full">
        <thead>
          <tr>
            <th scope="col">Time</th>
            <th scope="col">Action</th>
            <th scope="col">Address</th>
            <th scope="col">User ID</th>
          </tr>
        </thead>
        <tbody>
          {data.map((event) => (
            <tr key={event.id}>
              <td className="whitespace-nowrap">{formatDate(event.created_at)}</td>
              <td>{event.action}</td>
              <td>{event.ip}</td>
              <td className="font-mono text-sm">{event.actor_id ?? "Unknown"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default function AdminPage() {
  if (useSession().user?.role !== "admin")
    return <ErrorNote message="Only administrators can open this page." />;
  return (
    <>
      <PageTitle title="Admin" />
      <div className="grid gap-10">
        <section>
          <h2 className="mb-3">Users</h2>
          <Users />
        </section>
        <section>
          <h2 className="mb-3">Latest audit events</h2>
          <Audit />
        </section>
      </div>
    </>
  );
}
