"use client";

import { LayoutDashboard, ListChecks, LogOut, Moon, Settings, ShieldCheck, Sun } from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { api, ApiError, messageOf } from "@/lib/api";
import type { User } from "@/lib/types";
import { ErrorNote, Loading } from "./ui";

interface SessionState {
  user: User | null;
  setUser: (user: User | null) => void;
}
const SessionContext = createContext<SessionState>({ user: null, setUser: () => {} });
export const useSession = () => useContext(SessionContext);

function ThemeButton() {
  const toggle = () => {
    const root = document.documentElement;
    const dark = root.dataset.theme
      ? root.dataset.theme === "dark"
      : matchMedia("(prefers-color-scheme: dark)").matches;
    root.dataset.theme = dark ? "light" : "dark";
    try {
      localStorage.setItem("theme", root.dataset.theme);
    } catch {
      // Storage can be blocked. The theme still changes for this visit.
    }
  };
  return (
    <button type="button" className="nav-link" onClick={toggle} aria-label="Switch between light and dark">
      <Sun size={18} aria-hidden className="only-dark" />
      <Moon size={18} aria-hidden className="only-light" />
    </button>
  );
}

const LINKS = [
  { href: "/", label: "Overview", icon: LayoutDashboard, admin: false },
  { href: "/tasks", label: "Tasks", icon: ListChecks, admin: false },
  { href: "/settings", label: "API tokens", icon: Settings, admin: false },
  { href: "/admin", label: "Admin", icon: ShieldCheck, admin: true },
];

export function Shell({ children }: { children: ReactNode }) {
  const path = usePathname().replace(/(.)\/$/, "$1");
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);
  const [ready, setReady] = useState(false);
  const [error, setError] = useState("");
  const isLogin = path === "/login";

  useEffect(() => {
    api
      .me()
      .then(setUser)
      .catch((caught: unknown) => {
        if (!(caught instanceof ApiError && caught.status === 401)) setError(messageOf(caught));
      })
      .finally(() => setReady(true));
  }, []);

  useEffect(() => {
    if (!ready || error) return;
    if (!user && !isLogin) router.replace("/login");
    if (user && isLogin) router.replace("/");
  }, [ready, error, user, isLogin, router]);

  const signOut = () => {
    api.logout().then(
      () => setUser(null),
      (caught: unknown) => setError(messageOf(caught)),
    );
  };

  return (
    <SessionContext.Provider value={{ user, setUser }}>
      <a href="#main" className="skip">
        Skip to content
      </a>
      <header className="border-b border-line">
        <div className="wrap flex flex-wrap items-center gap-x-6 gap-y-1 py-2">
          <Link href="/" className="py-2 text-lg font-extrabold">
            Done Checker
          </Link>
          {user && (
            <nav
              aria-label="Main"
              className="order-last flex w-full gap-1 overflow-x-auto sm:order-none sm:w-auto"
            >
              {LINKS.filter((link) => !link.admin || user.role === "admin").map(
                ({ href, label, icon: Icon }) => {
                  const active =
                    href === "/"
                      ? path === "/"
                      : path.startsWith(href) || (href === "/tasks" && path === "/report");
                  return (
                    <Link
                      key={href}
                      href={href}
                      className="nav-link"
                      aria-current={active ? "page" : undefined}
                    >
                      <Icon size={18} aria-hidden />
                      {label}
                    </Link>
                  );
                },
              )}
            </nav>
          )}
          <div className="ml-auto flex items-center gap-1">
            <ThemeButton />
            {user && (
              <button type="button" className="nav-link" onClick={signOut} title={user.email}>
                <LogOut size={18} aria-hidden />
                Sign out
              </button>
            )}
          </div>
        </div>
      </header>
      <main id="main" className="wrap py-8">
        <ErrorNote message={error} retry={() => location.reload()} />
        {!error && (ready && (user !== null) !== isLogin ? children : <Loading label="Loading" />)}
      </main>
    </SessionContext.Provider>
  );
}
