export type Base = { id: string; name: string };
export type Doc = {
  id: string;
  base_id: string;
  filename: string;
  size_bytes: number;
  created_at: string;
  pages: number;
  status: "processing" | "ready" | "failed";
  chunk_count: number;
};
export type Summary = {
  chat: {
    queries: number;
    timed: number;
    mean_ms: number | null;
    p95_ms: number | null;
  };
  account: { role: string; user_id: string; workspace_id: string };
  email: string;
  bases: Base[];
  documents: Doc[];
  conversations: {
    id: string;
    base_id: string;
    title: string;
    updated_at: string | null;
  }[];
  gemini_model: string | null;
  max_upload_mb: number;
};
export type Citation = {
  reference: number;
  chunk_id: string;
  document_id: string;
  filename: string;
  page: number;
  passage: string;
  quote: string;
};
export type Turn = { question: string; answer: string; citations: Citation[] };
export const strategies = {
  vector: "Dense",
  hybrid: "Hybrid",
  hybrid_rerank: "Hybrid + reranker",
};
export type Strategy = keyof typeof strategies;
export type Chunk = {
  chunk_id: string;
  filename: string;
  content: string;
  page: number;
  dense?: number;
  dense_rank?: number;
  bm25?: number;
  bm25_rank?: number;
  rrf?: number;
  rerank?: number;
};
export type Comparison = Record<
  Strategy,
  { chunks: Chunk[]; retrieval_ms: number; rerank_ms: number }
>;
type Timing = {
  conversation_id: string;
  generation_ms: number;
  retrieval_ms: number;
  rerank_ms: number;
  rewrite_ms: number;
};
const unavailable = "Connection lost. Check the server and retry.";
function failure(status: number, body: string, auth = false) {
  if (status === 401 && !auth) location.replace("/login?expired=1");
  let detail;
  try {
    detail = JSON.parse(body).detail;
  } catch {}
  const msg = typeof detail === "string" ? detail : detail?.error;
  return new Error(
    status === 429
      ? "Rate limit reached. Retry in a minute."
      : status === 504
        ? "The provider timed out. Try Local."
        : msg || unavailable,
  );
}
async function send(
  path: string,
  data?: unknown,
  method = data ? "POST" : "GET",
) {
  let res;
  try {
    res = await fetch("/api" + path, {
      method,
      cache: "no-store",
      headers: data ? { "Content-Type": "application/json" } : {},
      body: data ? JSON.stringify(data) : undefined,
    });
  } catch {
    throw Error(unavailable);
  }
  if (!res.ok)
    throw failure(res.status, await res.text(), path.startsWith("/auth/"));
  return res;
}
async function json<T>(
  path: string,
  data?: unknown,
  method?: string,
): Promise<T> {
  return (await send(path, data, method)).json();
}
const base = (id: string) => "/knowledge-bases/" + id;
export const api = {
  auth: (mode: "login" | "register", email: string, password: string) =>
    json("/auth/" + mode, { email, password }),
  logout: () => json("/logout", {}),
  overview: () => json<Summary>("/workspace"),
  create: (name: string) => json<Base>("/knowledge-bases", { name }),
  reindex: (id: string) => json<Doc>("/documents/" + id + "/reindex", {}),
  remove: (id: string) => json("/documents/" + id, undefined, "DELETE"),
  history: (id: string, cid: string) =>
    json<Turn[]>(base(id) + "/conversations/" + cid),
  compare: (id: string, question: string, candidates: number, top_k: number) =>
    json<Comparison>(base(id) + "/compare", { question, candidates, top_k }),
  upload: (id: string, file: File, progress: (n: number) => void) =>
    new Promise<Doc>((resolve, reject) => {
      const xhr = new XMLHttpRequest(),
        form = new FormData();
      form.set("file", file);
      xhr.open("POST", "/api" + base(id) + "/documents");
      xhr.upload.onprogress = (e) => {
        if (e.lengthComputable)
          progress(Math.floor((e.loaded * 100) / e.total));
      };
      xhr.onerror = () => reject(Error(unavailable));
      xhr.onload = () => {
        if (xhr.status === 201) resolve(JSON.parse(xhr.responseText));
        else reject(failure(xhr.status, xhr.responseText));
      };
      xhr.send(form);
    }),
  async chat(
    id: string,
    payload: {
      question: string;
      conversation_id?: string;
      provider: string;
      strategy: Strategy;
    },
    update: (turn: Turn) => void,
  ) {
    const response = await send(base(id) + "/chat", payload);
    if (!response.body) throw Error(unavailable);
    const reader = response.body
      .pipeThrough(new TextDecoderStream())
      .getReader();
    let buffer = "",
      citations: Citation[] = [];
    const lines: string[] = [];
    while (true) {
      const { value, done } = await reader.read();
      if (done)
        throw Error("Answer stream interrupted. Check conversation history.");
      buffer += value;
      const events = buffer.split("\n\n");
      buffer = events.pop() || "";
      for (const event of events) {
        const [name, raw] = event.split("\ndata: ");
        const data = JSON.parse(raw);
        if (name === "event: citations") citations = data;
        if (name === "event: text") {
          lines.push(data);
          update({
            question: payload.question,
            answer: lines.join("\n"),
            citations,
          });
        }
        if (name === "event: done") return data as Timing;
      }
    }
  },
};
export type EvalRow = {
  reference: string;
  support: { id: string; passage: string }[];
  failure_reasons: string[];
  case_id: string;
  strategy: Strategy;
  category: string;
  question: string;
  answer: string;
  citations: Citation[];
  sources: string[];
  facts: string[];
  metrics: {
    passed: boolean;
    rr: number | null;
    recall: number | null;
    refused: boolean;
  };
  chunks: Chunk[];
  total_ms: number;
};
export type Run = {
  reference?: boolean;
  id: string;
  created_at: string;
  finished_at: string | null;
  failures: { error_type: string; case_id: string | null }[];
  config: {
    strategies: Strategy[];
    dataset: string;
    questions: number;
    documents: number;
    top_k: number;
    candidates: number;
    sha256: string;
  };
  summary: Record<
    Strategy,
    Record<string, number | null> & {
      latency: Record<
        string,
        { mean: number; median: number; p95: number; n: number }
      >;
    }
  > | null;
  results: EvalRow[];
};
export type Saved = Omit<Run, "results"> & { completed: number };
export const evaluation = {
  list: () => json<Saved[]>("/evaluations"),
  reference: async (): Promise<Run> => {
    const response = await fetch("/benchmarks/cedar.json");
    if (!response.ok) throw Error("Reference export unavailable");
    return { ...(await response.json()), reference: true };
  },
  get: (id: string) => json<Run>("/evaluations/" + id),
  create: (top_k: number, candidates: number, strategies: Strategy[]) =>
    json<Run>("/evaluations", { top_k, candidates, strategies }),
  resume: (id: string) => json<Run>("/evaluations/" + id + "/resume", {}),
};
