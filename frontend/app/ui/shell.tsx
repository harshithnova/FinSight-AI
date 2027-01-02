"use client";
import { usePathname } from "next/navigation";
import Link from "next/link";
import {
  FileText,
  LayoutDashboard,
  ChartColumn,
  ScanSearch,
  Files,
  FolderOpen,
  History,
  Activity,
  SquareArrowOutUpRight,
  Menu,
  ChevronRight,
  PanelLeft,
  ArrowUpRight,
} from "lucide-react";
import { useRouter } from "next/navigation";
import { Search } from "lucide-react";
import { useRef, useEffect, useState } from "react";
import { getHealth, base } from "../../lib/api";
import { Panel, Load } from "./shared";
const routes = [
  ["/", "Overview", LayoutDashboard],
  ["/compare", "Compare", ChartColumn],
  ["/research", "AI Research", ScanSearch],
  ["/library", "Document Library", Files],
  ["/documents", "Documents", FolderOpen],
  ["/history", "Research History", History],
  ["/reports", "Reports", FileText],
] as const;
const health = () => getHealth(new AbortController().signal);
function Status() {
  const [n, set] = useState(0);
  return (
    <>
      <Load key={n} load={health}>
        {(s) => (
          <>
            {s === "database_error" ? (
              <p>
                Backend connected. SQLite unavailable. Search and provider
                configuration unknown.
              </p>
            ) : (
              <>
                {[
                  "Backend API",
                  "SQLite database",
                  "FTS5 search",
                  "Gemini key",
                ].map((t, i) => (
                  <div className="line item" key={t}>
                    {t}
                    <strong>
                      {
                        [
                          "Connected",
                          "Available",
                          s.fts5 ? "Available" : "Unavailable",
                          s.agent_configured ? "Configured" : "Not configured",
                        ][i]
                      }
                    </strong>
                  </div>
                ))}
                <p>Key presence only. This check does not contact Gemini.</p>
              </>
            )}
          </>
        )}
      </Load>
      <button className="outline" onClick={() => set(n + 1)}>
        Refresh
      </button>
    </>
  );
}
function Commands() {
  const dialog = useRef<HTMLDialogElement>(null);
  const [query, setQuery] = useState(""),
    [status, setStatus] = useState(false);
  const router = useRouter();
  const [active, select] = useState(0);
  const options = [...routes, ["", "System status", Activity] as const].filter(
    ([, name]) => name.toLowerCase().includes(query.trim().toLowerCase()),
  );
  const open = () => {
    dialog.current?.showModal();
    dialog.current?.querySelector("input")?.focus();
  };
  useEffect(() => {
    function shortcut(e: KeyboardEvent) {
      if (
        !(e.ctrlKey || e.metaKey) ||
        e.key.toLowerCase() !== "k" ||
        document.querySelector("dialog[open]") ||
        (e.target instanceof Element &&
          e.target.closest("input,textarea,select,[contenteditable]"))
      )
        return;
      e.preventDefault();
      open();
    }
    document.addEventListener("keydown", shortcut);
    return () => document.removeEventListener("keydown", shortcut);
  }, []);
  function go(i: number) {
    if (!options[i]) return;
    const url = options[i][0];
    if (!url) {
      setStatus(true);
      return;
    }
    dialog.current?.close();
    router.push(url);
  }
  return (
    <>
      <button className="commandBtn" aria-label="Open commands" onClick={open}>
        <Search />
        <span>Commands</span>
        <kbd>Ctrl K</kbd>
      </button>
      <dialog
        className="palette"
        ref={dialog}
        aria-label="Workspace commands"
        onClose={() => {
          setStatus(false);
          setQuery("");
          select(0);
        }}
        onClick={(e) => {
          if (e.target === dialog.current) dialog.current.close();
        }}
      >
        <div className="padded">
          {status ? (
            <>
              <h2>System status</h2>
              <Status />
            </>
          ) : (
            <>
              <input
                type="search"
                aria-label="Find a command"
                role="combobox"
                aria-controls="commands"
                aria-expanded="true"
                aria-activedescendant={
                  options.length ? "cmd" + active : undefined
                }
                placeholder="Go to a page or check system status…"
                value={query}
                onChange={(e) => {
                  setQuery(e.target.value);
                  select(0);
                }}
                onKeyDown={(e) => {
                  if (e.key === "Escape") {
                    e.preventDefault();
                    dialog.current?.close();
                  }
                  if (!options.length) return;
                  if (e.key === "ArrowDown" || e.key === "ArrowUp") {
                    e.preventDefault();
                    select(
                      (active +
                        (e.key === "ArrowDown" ? 1 : -1) +
                        options.length) %
                        options.length,
                    );
                  }
                  if (e.key === "Enter") go(active);
                }}
              />
              <div role="listbox" id="commands" aria-label="Destinations">
                {options.map(([href, name, Icon], i) => (
                  <button
                    key={href}
                    id={"cmd" + i}
                    role="option"
                    tabIndex={-1}
                    aria-selected={i === active}
                    onClick={() => go(i)}
                  >
                    <Icon />
                    {name}
                  </button>
                ))}
              </div>
              {!options.length && <p>No matching commands.</p>}
            </>
          )}
          <button className="outline" onClick={() => dialog.current?.close()}>
            Close
          </button>
        </div>
      </dialog>
    </>
  );
}
export default function Shell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const path = pathname.startsWith('/documents/') ? '/documents' : pathname;
  const active = routes.find((r) => r[0] === path)?.[1] || "Workspace";
  const nav = (
    <nav
      aria-label="Workspace"
      onClick={(e) => {
        if ((e.target as Element).closest("a"))
          e.currentTarget.closest("dialog")?.close();
      }}
    >
      <div className="brand">
        <svg width="33" height="34" viewBox="0 0 33 34" aria-hidden>
          <path fill="#40dac5" d="M1 8L18 0H32L15 8ZM1 12L10 8V30L1 34Z" />
          <path
            fill="#f7ffff"
            d="M14 12L30 5V13L14 20ZM14 24L23 20V26L14 30Z"
          />
        </svg>
        FinSight<span>AI</span>
      </div>
      <small>Workspace</small>
      {routes.map(([href, label, Icon]) => (
        <Link
          aria-current={path === href ? "page" : undefined}
          key={href}
          href={href}
        >
          <Icon />
          {label}
        </Link>
      ))}
      <div className="navBase">
        <a href={base + "/docs"} target="_blank" rel="noopener">
          <SquareArrowOutUpRight />
          API documentation
        </a>
        <Panel
          title="System status"
          trigger={
            <>
              <Activity />
              System status
              <ChevronRight />
            </>
          }
        >
          <Status />
        </Panel>
      </div>
    </nav>
  );
  return (
    <>
      <aside>{nav}</aside>
      <div className="workspace">
        <header>
          <Panel
            title="Navigation"
            side="mobileNav"
            styleName="mobile"
            label="Open navigation"
            trigger={<Menu />}
          >
            {nav}
          </Panel>
          <span className="crumb">
            <PanelLeft /> Workspace <ChevronRight />
          </span>
          <strong>{active}</strong>
          <Commands />
          <Link
            className="primary"
            href={path === "/research" ? "/history" : "/research"}
          >
            {path === "/research" ? (
              <>
                <History />
                Saved research
              </>
            ) : (
              <>
                <ScanSearch />
                Ask FinSight
                <ArrowUpRight />
              </>
            )}
          </Link>
        </header>
        <main key={pathname}>{children}</main>
      </div>
    </>
  );
}
