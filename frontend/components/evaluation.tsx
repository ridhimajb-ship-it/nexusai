"use client";
import { useEffect, useState, useRef } from "react";
import { ChartColumn, Download, Play, Pause } from "lucide-react";
import {
  evaluation,
  strategies,
  type Strategy,
  type Saved,
  type Run,
} from "@/lib/api";
import { Button } from "./ui/button";

const keys = Object.keys(strategies) as Strategy[];
const metrics = [
  ["recall", "Recall@K"],
  ["hit", "Hit rate@K"],
  ["precision", "Precision@K"],
  ["rr", "MRR@K"],
  ["ndcg", "nDCG@K"],
  ["context_precision", "Context precision (rank)"],
  ["context_recall", "Context fact recall"],
  ["answer_f1", "Answer word F1"],
  ["faithfulness_proxy", "Quote support"],
  ["relevance_cosine", "Query / answer cosine"],
  ["fact_coverage", "Reference facts"],
  ["citation_precision", "Citation precision"],
  ["citation_recall", "Citation recall"],
  ["validity", "Valid references"],
  ["refusal_correct", "Correct refusals"],
  ["passed", "Strict pass rate"],
  ["retrieval_ms", "Retrieval"],
  ["rerank_ms", "Reranking"],
  ["generation_ms", "Local generation"],
  ["total_ms", "Mean total"],
  ["p50_ms", "Median total"],
  ["p95_ms", "P95 total"],
];
function fmt(v: number | null, unit = false) {
  return v === null
    ? "n/a"
    : unit
      ? v.toFixed(1) + " ms"
      : (100 * v).toFixed(1) + "%";
}
function download(run: Run, csv = false) {
  const header = [
    "case_id",
    "strategy",
    "category",
    "question",
    "answer",
    "total_ms",
    "retrieval_ms",
    "generation_ms",
    "rerank_ms",
    "sources",
    "reference",
    "support",
    "failure_reasons",
    "facts",
    "metrics",
    "citations",
    "chunks",
  ];
  const quote = (x: unknown) =>
    '"' +
    (typeof x === "string" ? x : JSON.stringify(x)).replaceAll('"', '""') +
    '"';
  const content = csv
    ? [
        header.join(","),
        ...run.results.map((r) =>
          header.map((h) => quote(r[h as keyof typeof r])).join(","),
        ),
      ].join("\r\n")
    : JSON.stringify(run, null, 2);
  const link = document.createElement("a");
  link.href = URL.createObjectURL(
    new Blob([content], { type: csv ? "text/csv" : "application/json" }),
  );
  link.download = "cedar-" + run.id + (csv ? ".csv" : ".json");
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 2000);
}
function Results({ run }: { run: Run }) {
  const keys = run.config.strategies;
  const [strategy, choose] = useState<Strategy>(keys[keys.length - 1]),
    [category, select] = useState("all"),
    [failures, filter] = useState(false);
  const rows = run.results.filter(
    (x) =>
      x.strategy === strategy &&
      (category === "all" || x.category === category) &&
      (!failures || !x.metrics.passed),
  );
  const s = run.summary;
  if (!s) return null;
  const count = s[keys[0]];
  return (
    <>
      <div className="row between flex-wrap">
        <div>
          <h2>{run.config.dataset}</h2>
          <p>
            {count.answerable} answerable &middot;{" "}
            {Number(count.questions) - Number(count.answerable)} unsupported
            &middot; Top {run.config.top_k} of {run.config.candidates}{" "}
            candidates
          </p>
        </div>
        <div className="row">
          <Button variant="outline" onClick={() => download(run)}>
            <Download />
            JSON
          </Button>
          <Button variant="outline" onClick={() => download(run, true)}>
            CSV
          </Button>
        </div>
      </div>
      <div className="measurements">
        {[
          ["passed", "Strict pass rate"],
          ["recall", "Recall@K"],
          ["p95_ms", "P95 latency"],
        ].map(([m, name]) => {
          const time = m.endsWith("_ms"),
            max = time ? Math.max(1, ...keys.map((k) => s[k][m] || 0)) : 1;
          return (
            <section className="box" key={m}>
              <h3>{name}</h3>
              {keys.map((k, i) => (
                <div key={k}>
                  <div className="row between">
                    <span>{strategies[k]}</span>
                    <strong>{fmt(s[k][m], time)}</strong>
                  </div>
                  <div className="track">
                    <div
                      className={"bar b" + i}
                      style={{ width: ((s[k][m] || 0) * 100) / max + "%" }}
                    />
                  </div>
                </div>
              ))}
            </section>
          );
        })}
      </div>
      <details className="breakdown">
        <summary>All metrics and methodology</summary>
        <div className="overflow-x-auto">
          <table>
            <thead>
              <tr>
                <th>Metric</th>
                {keys.map((k) => (
                  <th key={k}>{strategies[k]}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {metrics.map(([m, label]) => (
                <tr key={m}>
                  <th>{label}</th>
                  {keys.map((k) => (
                    <td key={k}>
                      {m === "relevance_cosine"
                        ? (s[k][m]?.toFixed(3) ?? "n/a")
                        : fmt(s[k][m], m.endsWith("_ms"))}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
          <h3>Stage latency in milliseconds</h3>
          <table>
            <thead>
              <tr>
                <th>Strategy</th>
                <th>Stage</th>
                <th>N</th>
                <th>Mean</th>
                <th>Median</th>
                <th>P95</th>
              </tr>
            </thead>
            <tbody>
              {keys.flatMap((k) =>
                Object.entries(s[k].latency).map(([stage, v]) => (
                  <tr key={k + stage}>
                    <th>{strategies[k]}</th>
                    <td>{stage.replace("_ms", "")}</td>
                    <td>{v.n}</td>
                    <td>{v.mean.toFixed(2)}</td>
                    <td>{v.median.toFixed(2)}</td>
                    <td>{v.p95.toFixed(2)}</td>
                  </tr>
                )),
              )}
            </tbody>
          </table>
        </div>
        <p>
          Answer overlap, quote support and cosine are proxies. No judge or
          generative tokens were used. Retrieval and reference facts use only
          answerable questions. A strict pass requires every expected phrase and
          exactly the labeled sources with valid references, or a refusal on
          unsupported questions. This checks text and source matching, not
          factual truth. Timings exclude setup, index construction, database and
          network overhead. Lower latency is preferable.
        </p>
        <small>Dataset SHA-256 {run.config.sha256}</small>
      </details>
      <div className="row between flex-wrap audit">
        <h2>Question review ({rows.length})</h2>
        <div className="row flex-wrap">
          <select
            aria-label="Review strategy"
            value={strategy}
            onChange={(e) => choose(e.target.value as Strategy)}
          >
            {keys.map((k) => (
              <option key={k} value={k}>
                {strategies[k]}
              </option>
            ))}
          </select>
          <select
            aria-label="Question type"
            value={category}
            onChange={(e) => select(e.target.value)}
          >
            <option value="all">All categories</option>
            {Array.from(new Set(run.results.map((r) => r.category))).map(
              (c) => (
                <option key={c}>{c}</option>
              ),
            )}
          </select>
          <label className="row">
            <input
              type="checkbox"
              checked={failures}
              onChange={(e) => filter(e.target.checked)}
            />
            Failures only
          </label>
        </div>
      </div>
      {rows.length === 0 && <p>No matching questions.</p>}
      {rows.map((r) => (
        <details key={r.case_id + strategy} className="case">
          <summary>
            <span
              className={"badge " + (r.metrics.passed ? "ready" : "failed")}
            >
              {r.metrics.passed ? "Pass" : "Fail"}
            </span>{" "}
            {r.case_id} &middot; {r.question}
          </summary>
          <p>
            <b>Expected</b> {r.facts.join(" / ") || "Refusal"}
            <br />
            <b>Reference</b> {r.reference}
            <br />
            {r.failure_reasons.join(" / ")}
            <br />
            {r.support.map((x) => (
              <span className="block" key={x.id}>
                {x.id} &middot; {x.passage}
              </span>
            ))}
            <b>Gold sources</b> {r.sources.join(", ") || "None"}
          </p>
          <p>
            <b>Answer</b> {r.answer}
          </p>
          <p>
            <b>Cited</b>{" "}
            {r.citations.map((c) => c.filename).join(", ") || "None"}
          </p>
          <small>
            Recall {fmt(r.metrics.recall)} &middot; {fmt(r.total_ms, true)}
          </small>
          {r.chunks.map((c, i) => (
            <p key={c.chunk_id}>
              <strong>
                #{i + 1} {c.filename}
              </strong>{" "}
              {c.content}
            </p>
          ))}
        </details>
      ))}
    </>
  );
}

export function Evaluation({ owner }: { owner: boolean }) {
  const [runs, list] = useState<Saved[]>([]),
    [active, set] = useState<Run>(),
    [busy, status] = useState(true),
    [error, fail] = useState(""),
    [k, top] = useState(3),
    [n, count] = useState(10),
    [chosen, pick] = useState(keys);
  const paused = useRef(false);
  useEffect(() => {
    let ignore = false;
    async function load() {
      try {
        const data = await evaluation.list();
        if (ignore) return;
        list(data);
        const run = data.length
          ? await evaluation.get(data[0].id)
          : await evaluation.reference();
        if (!ignore) set(run);
      } catch (e) {
        if (!ignore) fail((e as Error).message);
      } finally {
        if (!ignore) status(false);
      }
    }
    void load();
    return () => {
      ignore = true;
      paused.current = true;
    };
  }, []);
  async function run(mode: "new" | "resume" | "view", id?: string) {
    status(true);
    fail("");
    paused.current = false;
    try {
      let current =
        mode === "new"
          ? await evaluation.create(k, n, chosen)
          : id === "reference"
            ? await evaluation.reference()
            : await evaluation.get(id!);
      set(current);
      while (mode !== "view" && !current.finished_at && !paused.current) {
        current = await evaluation.resume(current.id).catch(async (e) => {
          set(await evaluation.get(current.id));
          list(await evaluation.list());
          throw e;
        });
        set(current);
      }
      list(await evaluation.list());
    } catch (e) {
      fail((e as Error).message);
    } finally {
      status(false);
    }
  }
  return (
    <div className="analytics">
      <form
        className="box compare"
        onSubmit={(e) => {
          e.preventDefault();
          void run("new");
        }}
      >
        <label className="spacer">
          Saved runs
          <select
            disabled={busy}
            value={active?.reference ? "reference" : active?.id || ""}
            onChange={(e) => run("view", e.target.value)}
          >
            <option value="reference">Reference run - synthetic data</option>
            {!active?.reference && !runs.some((r) => r.id === active?.id) && (
              <option
                value={active?.reference ? "reference" : active?.id || ""}
              >
                {busy ? "Loading..." : "No runs yet"}
              </option>
            )}
            {runs.map((r) => (
              <option key={r.id} value={r.id}>
                {new Date(r.created_at).toLocaleString()} &middot; K=
                {r.config.top_k} {r.finished_at ? "" : "(partial)"}
              </option>
            ))}
          </select>
        </label>
        {owner && (
          <>
            <label>
              Candidates
              <input
                type="number"
                disabled={busy}
                required
                min={1}
                max={24}
                value={n || ""}
                onChange={(e) => count(+e.target.value)}
              />
            </label>
            <label>
              Top K
              <input
                type="number"
                disabled={busy}
                min={1}
                max={Math.min(n, 10)}
                value={k || ""}
                required
                onChange={(e) => top(+e.target.value)}
              />
            </label>
            <Button disabled={busy || !chosen.length}>
              <Play />
              Run benchmark
            </Button>
          </>
        )}
      </form>
      {owner && (
        <fieldset disabled={busy} className="row flex-wrap my-3">
          <legend className="sr-only">Strategies for new run</legend>
          {keys.map((key) => (
            <label key={key} className="row">
              <input
                type="checkbox"
                checked={chosen.includes(key)}
                onChange={(e) =>
                  pick(
                    e.target.checked
                      ? [...chosen, key]
                      : chosen.filter((x) => x !== key),
                  )
                }
              />
              {strategies[key]}
            </label>
          ))}
        </fieldset>
      )}
      {active?.failures?.map((x, i) => (
        <p className="error" key={i}>
          Interrupted at {x.case_id ?? "setup"} ({x.error_type})
        </p>
      ))}
      {error && (
        <p role="alert" className="error">
          {error}
        </p>
      )}
      {active && !active.finished_at ? (
        <section className="box intro">
          <div role="status">
            <h2>{busy ? "Evaluating locally" : "Partial run"}</h2>
            <p>
              {active.results.length} /{" "}
              {active.config.questions * active.config.strategies.length} trials
              stored. Progress is saved after each batch.
            </p>
            <progress
              max={active.config.questions * active.config.strategies.length}
              value={active.results.length}
            />
          </div>
          {owner &&
            (busy ? (
              <Button variant="outline" onClick={() => (paused.current = true)}>
                <Pause />
                Pause after batch
              </Button>
            ) : (
              <Button onClick={() => run("resume", active.id)}>
                Resume run
              </Button>
            ))}
        </section>
      ) : active ? (
        <>
          {active.reference && (
            <p className="reference">
              Recorded local benchmark &middot; This read-only example is
              separate from your workspace runs.
            </p>
          )}
          <Results key={active.id} run={active} />
        </>
      ) : (
        <div className="empty">
          <ChartColumn />
          <h2>{busy ? "Loading results..." : "Cedar operations"}</h2>
          <p>
            54 labeled questions across 24 synthetic documents. All three
            strategies run locally, separate from your uploads.
          </p>
          {!owner && <small>Only owners can start runs.</small>}
        </div>
      )}
    </div>
  );
}
