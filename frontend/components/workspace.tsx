"use client";
import { useState, useEffect } from "react";
import { useTheme } from "next-themes";
import { toast } from "sonner";
import {
  PanelsTopLeft,
  Library,
  MessagesSquare,
  FlaskConical,
  ChartColumn,
  Settings,
  LogOut,
  PanelLeft,
  Sun,
  Moon,
  ChevronRight,
  Plus,
  Files,
  Layers3,
  FileText,
  Database,
  ArrowUpRight,
  MessageSquare,
  Monitor,
  RefreshCw,
  X,
} from "lucide-react";
import { api, Summary } from "@/lib/api";
import { Evaluation } from "./evaluation";
import { Logo } from "./brand";
import { Button } from "./ui/button";
import { LibraryView, Create } from "./library";
import { Assistant, Playground } from "./query";
const pages = [
  "Overview",
  "Knowledge bases",
  "AI Assistant",
  "Retrieval Playground",
  "RAG Evaluation",
  "Settings",
] as const;
const icons = [
  PanelsTopLeft,
  Library,
  MessagesSquare,
  FlaskConical,
  ChartColumn,
  Settings,
];
export const date = (s: string | null) =>
  s
    ? new Date(s).toLocaleString(undefined, {
        month: "short",
        day: "numeric",
        hour: "numeric",
        minute: "2-digit",
      })
    : "Earlier";
export type Context = {
  data: Summary;
  base: string;
  refresh: () => Promise<void>;
  select: (s: string) => void;
};
export function Skeleton() {
  return (
    <div
      className="animate-pulse space-y-5"
      role="status"
      aria-label="Loading workspace"
    >
      {[68, 170, 70, 70].map((n, i) => (
        <div
          key={i}
          style={{ height: n, background: "var(--soft)", borderRadius: 12 }}
        />
      ))}
    </div>
  );
}
export default function Workspace() {
  const [data, setData] = useState<Summary>(),
    [failure, setFailure] = useState(""),
    [page, setPage] = useState(0),
    [selected, select] = useState(""),
    [conversation, open] = useState(""),
    [collapsed, collapse] = useState(false),
    [mobile, toggle] = useState(false);
  const { resolvedTheme, setTheme, theme } = useTheme();
  async function refresh() {
    try {
      setData(await api.overview());
      setFailure("");
    } catch (e) {
      setFailure((e as Error).message);
    }
  }
  useEffect(() => {
    void refresh();
    const timer = setInterval(() => {
      if (!document.hidden) void refresh();
    }, 60000);
    return () => clearInterval(timer);
  }, []);
  const base = selected || data?.bases[0]?.id || "";
  function go(n: number, b = base, c = "") {
    setPage(n);
    select(b);
    open(c);
    toggle(false);
    window.scrollTo(0, 0);
  }
  const logout = async () => {
    try {
      await api.logout();
      location.replace("/login");
    } catch {
      toast.error("Logout failed. Retry when connected.");
    }
  };
  const owner = data?.account.role === "owner";
  const context = data && { base, data, refresh, select };
  const title = pages[page];
  const start = async (id: string) => {
    await refresh();
    go(1, id);
  };
  return (
    <div
      className={
        "shell " + (collapsed ? "mini " : "") + (mobile ? "opened" : "")
      }
    >
      {mobile && (
        <button
          aria-label="Dismiss menu"
          className="cover"
          onClick={() => toggle(false)}
        />
      )}
      <aside>
        <div className="row between">
          <Logo />
          <button
            className="compact"
            aria-label="Close menu"
            onClick={() => toggle(false)}
          >
            <X />
          </button>
        </div>
        <nav aria-label="Workspace">
          <small>WORKSPACE</small>
          {pages.map((p, i) => {
            const Icon = icons[i];
            return (
              <button
                key={p}
                title={p}
                aria-label={p}
                aria-current={page === i ? "page" : undefined}
                onClick={() => go(i)}
              >
                <Icon />
                <span>{p}</span>
              </button>
            );
          })}
        </nav>
        <div className="spacer" />
        {data && (
          <>
            <div className="identity row">
              <b className="avatar">{data.email.slice(0, 2).toUpperCase()}</b>
              <div className="min-w-0">
                <strong className="truncate block">{data.email}</strong>
                <small className="capitalize">{data.account.role}</small>
              </div>
            </div>
            <button
              className="row signout"
              aria-label="Log out"
              title="Log out"
              onClick={logout}
            >
              <LogOut />
              <span>Log out</span>
            </button>
          </>
        )}
      </aside>
      <div className="desk">
        <header className="row">
          <button
            aria-label="Toggle sidebar"
            className="icon"
            onClick={() =>
              matchMedia("(max-width: 800px)").matches
                ? toggle(!mobile)
                : collapse(!collapsed)
            }
          >
            <PanelLeft />
          </button>
          <span className="crumb">Workspace</span>
          <ChevronRight className="crumb" />
          <strong>{title}</strong>
          <div className="spacer" />
          <button
            aria-label="Refresh workspace"
            className="icon"
            onClick={refresh}
          >
            <RefreshCw />
          </button>
          <button
            aria-label="Toggle theme"
            className="icon"
            onClick={() =>
              setTheme(resolvedTheme === "dark" ? "light" : "dark")
            }
          >
            <Sun className="hidden dark:block" />
            <Moon className="dark:hidden" />
          </button>
        </header>
        <main key={page} className="content">
          {failure && (
            <div role="alert" className="row between error">
              {failure}
              <Button onClick={refresh}>Retry</Button>
            </div>
          )}
          {!data || !context ? (
            !failure && <Skeleton />
          ) : (
            <>
              <div className="row between head">
                <div>
                  <h1>{title}</h1>
                  <p>
                    {
                      [
                        "Your knowledge, documents and recent work.",
                        "Organize and index the sources your assistant can use.",
                        "Ask questions grounded in your indexed documents.",
                        "Compare how three strategies rank the same passages.",
                        "Benchmark three pipelines on a labeled synthetic corpus.",
                        "Manage your account and workspace preferences.",
                      ][page]
                    }
                  </p>
                </div>
                {page < 2 && owner && <Create done={start} />}
                {page === 0 && data.bases.length > 0 && (
                  <Button onClick={() => go(2)}>
                    <Plus />
                    New chat
                  </Button>
                )}
              </div>
              {page === 0 && <Overview data={data} go={go} />}
              {page === 1 && <LibraryView {...context} />}
              {(page === 2 || page === 3) &&
                (data.bases.length ? (
                  <>
                    <div className="row selector">
                      <Database />
                      <label htmlFor="base">Knowledge base</label>
                      <select
                        id="base"
                        value={base}
                        onChange={(e) => go(page, e.target.value)}
                      >
                        {data.bases.map((b) => (
                          <option key={b.id} value={b.id}>
                            {b.name}
                          </option>
                        ))}
                      </select>
                    </div>
                    {page === 2 ? (
                      <Assistant
                        key={base + conversation}
                        {...context}
                        initial={conversation}
                      />
                    ) : (
                      <Playground key={base} {...context} />
                    )}
                  </>
                ) : (
                  <div className="empty">
                    <Library />
                    Select a knowledge base to get started.
                    <Button onClick={() => go(1)}>Knowledge bases</Button>
                  </div>
                ))}
              {page === 4 && <Evaluation owner={owner} />}
              {page === 5 && (
                <section className="box preferences">
                  <h2>Account</h2>
                  {[
                    ["Email", data.email],
                    ["Access", data.account.role],
                    ["Workspace ID", data.account.workspace_id],
                  ].map(([k, v]) => (
                    <div className="row between" key={k}>
                      <span>{k}</span>
                      <strong>{v}</strong>
                    </div>
                  ))}
                  <h2>Appearance</h2>
                  <div className="row flex-wrap">
                    {[Sun, Moon, Monitor].map((Icon, i) => {
                      const t = ["light", "dark", "system"][i];
                      return (
                        <Button
                          className="capitalize"
                          key={t}
                          variant={t === theme ? "default" : "outline"}
                          onClick={() => setTheme(t)}
                        >
                          <Icon />
                          {t}
                        </Button>
                      );
                    })}
                  </div>
                  <h2>Answer providers</h2>
                  <div className="row between">
                    Local extractive{" "}
                    <span className="badge ready">Available</span>
                  </div>
                  <div className="row between">
                    Gemini <strong>{data.gemini_model || "Disabled"}</strong>
                  </div>
                  <p>
                    Provider credentials are managed on the API server. Local
                    answers stay on this machine.
                  </p>
                </section>
              )}
            </>
          )}
        </main>
      </div>
    </div>
  );
}
function Overview({
  data: d,
  go,
}: {
  data: Summary;
  go: (i: number, b?: string, c?: string) => void;
}) {
  const name = (id: string) => d.bases.find((b) => b.id === id)?.name;
  const stats = [
    d.bases.length,
    d.documents.length,
    d.documents.reduce((s, x) => s + x.chunk_count, 0),
  ];
  const activity = [
    ...d.documents.map((x) => ({
      time: x.created_at,
      label: x.filename,
      base: x.base_id,
      c: "",
    })),
    ...d.conversations.map((x) => ({
      time: x.updated_at,
      label: x.title,
      base: x.base_id,
      c: x.id,
    })),
  ].sort((a, b) => (b.time || "").localeCompare(a.time || ""));
  return (
    <>
      <div className="stats box">
        {[Library, Files, Layers3].map((Icon, i) => (
          <div key={i}>
            <span className="row">
              <Icon />
              {["Knowledge bases", "Documents", "Indexed chunks"][i]}
            </span>
            <b>{stats[i].toLocaleString()}</b>
          </div>
        ))}
      </div>
      <p className="my-4 text-sm">
        Your assistant queries &middot; {d.chat.queries} total &middot;{" "}
        {d.chat.timed ? (
          <>
            {d.chat.timed} timed &middot; Mean {d.chat.mean_ms?.toFixed(1)} ms
            &middot; P95 {d.chat.p95_ms?.toFixed(1)} ms
          </>
        ) : (
          "No timings yet"
        )}
      </p>
      {!d.bases.length && (
        <section className="intro box">
          <div>
            <h2>Start with a knowledge base</h2>
            <p>
              Group related sources, then upload a PDF or text file to ask your
              first question.
            </p>
            <Button onClick={() => go(1)} variant="outline">
              Open library <ArrowUpRight />
            </Button>
          </div>
          <Layers3 />
        </section>
      )}
      <div className="two">
        <section>
          <div className="row between">
            <h2>Recent conversations</h2>
            <button className="link" onClick={() => go(2)}>
              Assistant <ArrowUpRight />
            </button>
          </div>
          {d.conversations.length ? (
            <div className="box">
              {d.conversations.slice(0, 5).map((x) => (
                <button
                  className="entry"
                  key={x.id}
                  onClick={() => go(2, x.base_id, x.id)}
                >
                  <MessageSquare />
                  <div>
                    <strong>{x.title}</strong>
                    <small>
                      {name(x.base_id)} &middot; {date(x.updated_at)}
                    </small>
                  </div>
                  <ChevronRight />
                </button>
              ))}
            </div>
          ) : (
            <div className="empty">
              <MessagesSquare />
              Your conversations will appear here.
            </div>
          )}
        </section>
        <section>
          <h2>Recent activity</h2>
          {!activity.length ? (
            <div className="empty">
              <Files />
              No uploads or chats yet.
            </div>
          ) : (
            activity.slice(0, 6).map((x, i) => (
              <button
                className="entry activity"
                key={i}
                onClick={() => go(x.c ? 2 : 1, x.base, x.c)}
              >
                {x.c ? <MessageSquare /> : <FileText />}
                <div>
                  <strong>
                    {x.c ? "Chat" : "Upload"} &middot; {x.label}
                  </strong>
                  <small>{date(x.time)}</small>
                </div>
              </button>
            ))
          )}
        </section>
      </div>
    </>
  );
}
