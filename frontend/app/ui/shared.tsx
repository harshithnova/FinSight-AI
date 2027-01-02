"use client";
import { useState, useEffect, useRef, useId, type ReactNode } from "react";
import { X, ChevronDown, ArrowUpRight } from "lucide-react";
import { pdfUrl } from "../../lib/api";

import { issuers } from "./format";
export const names: Record<string, string> = issuers;
export const human = (s: string) =>
  s.replaceAll("_", " ").replace(/^./, (c) => c.toUpperCase());
export function Load<T>({
  load,
  children,
}: {
  load: () => Promise<T>;
  children: (data: T) => ReactNode;
}) {
  const [state, set] = useState<{ data?: T; error?: string }>({});
  const [attempt, retry] = useState(0);
  useEffect(() => {
    let alive = true;
    load()
      .then((data) => {
        if (alive) set({ data });
      })
      .catch((e) => {
        if (alive)
          set({
            error:
              e?.name === "TimeoutError"
                ? "Request timed out."
                : e.message?.includes("404")
                  ? "Saved research not found."
                  : e.message?.startsWith("Use up")
                    ? e.message
                    : "Unable to load data. Check the backend connection.",
          });
      });
    return () => {
      alive = false;
    };
  }, [load, attempt]);
  if (state.error)
    return (
      <div role="alert" className="notice">
        {state.error}{" "}
        <button
          onClick={() => {
            set({});
            retry(attempt + 1);
          }}
        >
          Retry
        </button>
      </div>
    );
  if (state.data === undefined)
    return (
      <div className="skeleton" role="status">
        Loading…
      </div>
    );
  return children(state.data);
}
export function Panel({
  title,
  children,
  trigger,
  styleName = "",
  label,
  side = "",
}: {
  title: string;
  children: ReactNode;
  trigger: ReactNode;
  styleName?: string;
  label?: string;
  side?: string;
}) {
  const ref = useRef<HTMLDialogElement>(null),
    opener = useRef<HTMLButtonElement>(null),
    id = useId();
  const [open, set] = useState(false);
  return (
    <>
      <button
        type="button"
        ref={opener}
        className={styleName}
        aria-label={label}
        aria-haspopup="dialog"
        onClick={() => {
          set(true);
          ref.current?.showModal();
        }}
      >
        {trigger}
      </button>
      <dialog
        ref={ref}
        className={side}
        aria-labelledby={id}
        onClose={() => {
          set(false);
          opener.current?.focus({ preventScroll: true });
        }}
        onClick={(e) => {
          if (e.target === ref.current) ref.current.close();
        }}
      >
        <div className="sheet">
          <div className="line sheetHead">
            <h2 id={id}>{title}</h2>
            <button aria-label="Close" onClick={() => ref.current?.close()}>
              <X />
            </button>
          </div>
          {open && children}
        </div>
      </dialog>
    </>
  );
}
export function Select({
  label,
  value,
  change,
  children,
}: {
  label: string;
  value: string | number;
  change: (s: string) => void;
  children: ReactNode;
}) {
  return (
    <span className="select">
      <select
        aria-label={label}
        value={value}
        onChange={(e) => change(e.target.value)}
      >
        {children}
      </select>
      <ChevronDown />
    </span>
  );
}
export function Years({ years }: { years: number[] }) {
  return years.map((y) => (
    <option key={y} value={y}>
      FY{y}
    </option>
  ));
}
export function Heading({
  title,
  subtitle,
  children,
}: {
  title: string;
  subtitle: string;
  children?: ReactNode;
}) {
  return (
    <div className="line heading">
      <div>
        <h1>{title}</h1>
        <p>{subtitle}</p>
      </div>
      <div className="inline">{children}</div>
    </div>
  );
}
export function Pdf({ id, page }: { id: number; page?: number }) {
  return (
    <a
      className="action"
      target="_blank"
      rel="noopener"
      href={pdfUrl(id, page)}
    >
      Open PDF{page ? " · p. " + page : ""} <ArrowUpRight />
    </a>
  );
}
export function series(code: string) {
  let hash = 0;
  for (const c of code) hash = (hash * 31 + c.charCodeAt(0)) % 360;
  return "hsl(" + hash + " 54% 38%)";
}
export function Issuer({ code }: { code: string }) {
  return (
    <span className={"issuer " + code}>
      <i style={{ background: series(code) }} />
      {code}
    </span>
  );
}
