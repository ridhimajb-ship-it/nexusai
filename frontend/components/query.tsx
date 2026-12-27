"use client";
import { useState, useEffect, useRef } from "react";
import Markdown from "react-markdown";
import { toast } from "sonner";
import {
  ArrowUp,
  Copy,
  FileText,
  Layers3,
  Plus,
  FlaskConical,
  Search,
  LoaderCircle,
  History,
  Timer,
} from "lucide-react";
import { type Context, Skeleton } from "./workspace";
import { api, strategies, Strategy, Comparison, Turn } from "@/lib/api";
import { Button } from "./ui/button";
const keys = Object.keys(strategies) as Strategy[];

function Answer({ turn: t }: { turn: Turn }) {
  return (
    <article className="answer">
      <p className="question">{t.question}</p>
      <div className="row">
        <span className="mark">
          <Layers3 />
        </span>
        <strong>NexusAI</strong>
        <button
          aria-label="Copy answer"
          title="Copy answer"
          className="icon"
          onClick={() =>
            navigator.clipboard.writeText(t.answer).then(
              () => toast.success("Answer copied"),
              () => toast.error("Clipboard unavailable"),
            )
          }
        >
          <Copy />
        </button>
      </div>
      <div className="markdown">
        <Markdown
          skipHtml
          allowedElements={[
            "p",
            "em",
            "strong",
            "blockquote",
            "ul",
            "ol",
            "li",
            "code",
            "pre",
            "br",
            "h3",
            "h4",
          ]}
          unwrapDisallowed
        >
          {t.answer}
        </Markdown>
      </div>
      {t.citations.length > 0 && <small className="caption">SOURCES</small>}
      {t.citations.map((c) => (
        <details key={c.reference}>
          <summary>
            <FileText /> [{c.reference}] {c.filename} &middot; Page {c.page}
          </summary>
          <p>{c.passage}</p>
          <small>Chunk {c.chunk_id}</small>
        </details>
      ))}
    </article>
  );
}
export function Assistant({
  data,
  base,
  initial,
  refresh,
}: Context & { initial: string }) {
  const [id, setId] = useState(initial),
    [turns, setTurns] = useState<Turn[]>([]),
    [question, setQuestion] = useState(""),
    [busy, setBusy] = useState(false),
    [loading, load] = useState(!!initial),
    [error, setError] = useState(""),
    [strategy, setStrategy] = useState<Strategy>("hybrid_rerank"),
    [provider, setProvider] = useState("local"),
    [pending, setPending] = useState(""),
    [timing, setTiming] = useState("");
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => {
    let alive = true;
    if (initial)
      api
        .history(base, initial)
        .then((t) => {
          if (alive) setTurns(t);
        })
        .catch((e) => {
          if (alive) setError(e.message);
        })
        .finally(() => {
          if (alive) load(false);
        });
    return () => {
      alive = false;
    };
  }, [initial, base]);
  useEffect(() => {
    end.current?.scrollIntoView({ block: "nearest" });
  }, [turns, pending]);
  const conversations = data.conversations.filter((c) => c.base_id === base);
  async function history(value: string) {
    setError("");
    setTiming("");
    setId(value);
    setTurns([]);
    setQuestion("");
    if (!value) return;
    load(true);
    try {
      setTurns(await api.history(base, value));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      load(false);
    }
  }
  async function ask() {
    const q = question.trim();
    if (busy || !q || loading) return;
    setBusy(true);
    setPending(q);
    setQuestion("");
    setError("");
    setTiming("");
    try {
      const info = await api.chat(
        base,
        { question: q, conversation_id: id || undefined, strategy, provider },
        (turn) => {
          setPending("");
          setTurns([...turns, turn]);
        },
      );
      setTiming(
        "Retrieval " +
          info.retrieval_ms.toFixed(1) +
          " ms  /  Rerank " +
          info.rerank_ms.toFixed(1) +
          " ms  /  Generation " +
          info.generation_ms.toFixed(1) +
          " ms",
      );
      setId(info.conversation_id);
      await refresh();
    } catch (e) {
      setQuestion(q);
      setError((e as Error).message);
      setTurns(turns);
    } finally {
      setBusy(false);
      setPending("");
    }
  }
  return (
    <section className="box chat">
      <div className="row toolbar">
        <History />
        <select
          aria-label="Conversation history"
          disabled={busy || loading}
          value={id}
          onChange={(e) => history(e.target.value)}
        >
          <option value="">New conversation</option>
          {conversations.map((c) => (
            <option key={c.id} value={c.id}>
              {c.title}
            </option>
          ))}
        </select>
        <div className="spacer" />
        <Button
          disabled={busy || loading}
          variant="ghost"
          onClick={() => history("")}
        >
          <Plus />
          New chat
        </Button>
      </div>
      <div className="thread" aria-live="polite">
        {loading ? (
          <Skeleton />
        ) : (
          turns.map((t, i) => <Answer key={i} turn={t} />)
        )}
        {!turns.length && !loading && !pending && (
          <div className="idle">
            <span className="mark">
              <Layers3 />
            </span>
            <h2>Ask about your documents</h2>
            <p>
              {data.documents.some(
                (d) => d.base_id === base && d.status === "ready",
              )
                ? "Each supported answer includes the passages it came from."
                : "Index a document in Knowledge bases to get started."}
            </p>
          </div>
        )}
        {pending && (
          <>
            <p className="question">{pending}</p>
            <p className="row">
              <LoaderCircle className="animate-spin" />
              Retrieving passages and validating the answer...
            </p>
          </>
        )}
        {timing && <small>{timing}</small>}
        {error && (
          <p role="alert" className="error">
            {error}
          </p>
        )}
        <div ref={end} />
      </div>
      <form
        className="composer"
        onSubmit={(e) => {
          e.preventDefault();
          void ask();
        }}
      >
        <textarea
          aria-label="Question"
          placeholder="Ask a question about your documents..."
          maxLength={1000}
          rows={2}
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          onKeyDown={(e) => {
            if (
              e.key === "Enter" &&
              !e.shiftKey &&
              !e.nativeEvent.isComposing
            ) {
              e.preventDefault();
              void ask();
            }
          }}
        />
        <div className="row flex-wrap">
          <select
            disabled={busy}
            aria-label="Retrieval strategy"
            value={strategy}
            onChange={(e) => setStrategy(e.target.value as Strategy)}
          >
            {keys.map((k) => (
              <option key={k} value={k}>
                {strategies[k]}
              </option>
            ))}
          </select>
          <select
            disabled={busy}
            aria-label="Provider"
            value={provider}
            onChange={(e) => setProvider(e.target.value)}
          >
            <option value="local">Local</option>
            <option value="gemini" disabled={!data.gemini_model}>
              Gemini{!data.gemini_model ? " (off)" : ""}
            </option>
          </select>
          <div className="spacer" />
          <Button
            size="icon"
            aria-label="Send question"
            disabled={busy || loading || !question.trim()}
          >
            <ArrowUp />
          </Button>
        </div>
        {provider === "gemini" && (
          <small>
            Selected passages and recent turns will be sent to Google.
          </small>
        )}
      </form>
    </section>
  );
}
export function Playground({ base }: Context) {
  const [query, setQuery] = useState(""),
    [n, count] = useState(20),
    [k, top] = useState(5),
    [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [results, show] = useState<Comparison>(),
    [submitted, setSubmitted] = useState("");
  return (
    <>
      <form
        className="box compare"
        onSubmit={async (e) => {
          e.preventDefault();
          if (!query.trim()) return;
          setBusy(true);
          setError("");
          show(undefined);
          try {
            show(await api.compare(base, query.trim(), n, k));
            setSubmitted(query.trim() + " / " + n + " candidates / Top " + k);
          } catch (e) {
            setError((e as Error).message);
          } finally {
            setBusy(false);
          }
        }}
      >
        <label className="spacer">
          Search query
          <div className="row">
            <Search />
            <input
              placeholder="Enter a question or exact keyword"
              required
              maxLength={1000}
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </div>
        </label>
        <label>
          Candidates
          <input
            required
            type="number"
            min={1}
            max={80}
            value={n || ""}
            onChange={(e) => count(+e.target.value)}
          />
        </label>
        <label>
          Top K
          <input
            required
            type="number"
            min={1}
            max={Math.min(n, 15)}
            value={k || ""}
            onChange={(e) => top(+e.target.value)}
          />
        </label>
        <Button disabled={busy || !query.trim()}>
          <FlaskConical />
          {busy ? "Comparing..." : "Compare"}
        </Button>
      </form>
      {error && (
        <p role="alert" className="error">
          {error}
        </p>
      )}
      {busy ? (
        <Skeleton />
      ) : !results ? (
        <div className="empty">
          <FlaskConical />
          Run a comparison to inspect passage ranks and latency.
        </div>
      ) : (
        <>
          <p className="sub">{submitted}</p>
          <div
            className="lanes"
            style={
              {
                "--rows":
                  2 + Math.max(...keys.map((k) => results[k].chunks.length), 1),
              } as React.CSSProperties
            }
          >
            {keys.map((key, i) => {
              const r = results[key];
              return (
                <section className={"lane lane" + i} key={key}>
                  <h2>{strategies[key]}</h2>
                  <small className="row">
                    <Timer /> {r.retrieval_ms.toFixed(1)} ms retrieval{" "}
                    {i === 2 && " + " + r.rerank_ms.toFixed(1) + " ms rerank"}
                  </small>
                  {!r.chunks.length && <p>No indexed passages found.</p>}
                  {r.chunks.map((c, j) => (
                    <article className="box hit" key={c.chunk_id}>
                      <div className="row">
                        <b>#{j + 1}</b>
                        <strong>{c.filename}</strong>
                      </div>
                      <small>Page {c.page}</small>
                      <p>{c.content}</p>
                      <dl>
                        {(
                          [
                            ["Cosine", c.dense, c.dense_rank],
                            ["BM25", c.bm25, c.bm25_rank],
                            ["RRF", c.rrf],
                            ["Reranker", c.rerank],
                          ] as const
                        ).map(([label, v, rank]) =>
                          v !== undefined && (i > 0 || label === "Cosine") ? (
                            <div key={label} className="row between">
                              <dt>
                                {label}
                                {rank ? " #" + rank : ""}
                              </dt>
                              <dd>{v.toFixed(5)}</dd>
                            </div>
                          ) : null,
                        )}
                      </dl>
                      <details>
                        <summary>Chunk ID</summary>
                        <small>{c.chunk_id}</small>
                      </details>
                    </article>
                  ))}
                </section>
              );
            })}
          </div>
          <small>
            Retrieval times share work across strategies. Scores express ranking
            signals, not factual confidence.
          </small>
        </>
      )}
    </>
  );
}
