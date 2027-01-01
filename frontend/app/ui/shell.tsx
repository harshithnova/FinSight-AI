"use client";
import { usePathname } from "next/navigation";
import Link from "next/link";
import {
  LayoutDashboard,
  ChartColumn,
  ScanSearch,
  Files,
  History,
  Activity,
  SquareArrowOutUpRight,
  Menu,
  ChevronRight,
  PanelLeft,
  ArrowUpRight,
} from "lucide-react";
import { useState } from "react";
import { getHealth, base } from "../../lib/api";
import { Panel, Load } from "./shared";
const routes = [
  ["/", "Overview", LayoutDashboard],
  ["/compare", "Compare", ChartColumn],
  ["/research", "AI Research", ScanSearch],
  ["/library", "Document Library", Files],
  ["/history", "Research History", History],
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
export default function Shell({ children }: { children: React.ReactNode }) {
  const path = usePathname();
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
        <main key={path}>{children}</main>
      </div>
    </>
  );
}
