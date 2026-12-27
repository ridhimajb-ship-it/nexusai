import { NextRequest, NextResponse } from "next/server";
const api = process.env.NEXUS_BACKEND || "http://127.0.0.1:8000";
const origin = process.env.NEXUS_PUBLIC_ORIGIN;
function validOrigin(value: string, host: string | null) {
  try {
    const parsed = new URL(value);
    return (
      parsed.protocol === "https:" &&
      parsed.origin === value &&
      parsed.host === host
    );
  } catch {
    return false;
  }
}
const session = "nexus_session";
const id = "[a-f0-9-]{36}";
const allowed = new RegExp(
  "^/(workspace|evaluations(/" +
    id +
    "(/resume)?)?|knowledge-bases(/" +
    id +
    "/(documents|compare|chat|conversations/" +
    id +
    "))?|documents/" +
    id +
    "(/reindex)?)$",
);
async function proxy(
  req: NextRequest,
  { params }: { params: Promise<{ path: string[] }> },
) {
  const path = "/" + (await params).path.join("/");
  const auth = path === "/auth/login" || path === "/auth/register";
  const error = (detail: string, status: number) =>
    NextResponse.json({ detail }, { status });
  if (
    req.method !== "GET" &&
    req.headers.get("origin") !==
      (origin || req.nextUrl.protocol + "//" + req.headers.get("host"))
  )
    return error("Origin denied", 403);
  if (origin && !validOrigin(origin, req.headers.get("host")))
    return error("Invalid public origin", 403);
  if (
    !origin &&
    process.env.NODE_ENV === "production" &&
    !/^(127[.]0[.]0[.]1|localhost)(:[0-9]+)?$/.test(
      req.headers.get("host") || "",
    )
  )
    return error("Configure HTTPS public origin", 403);
  if (path === "/logout" && req.method === "POST") {
    const out = NextResponse.json({ ok: true });
    out.cookies.delete(session);
    return out;
  }
  if (!auth && !allowed.test(path)) return error("Unknown route", 404);
  const jwt = req.cookies.get(session)?.value;
  if (!auth && !jwt) return error("Sign in again", 401);
  const headers = new Headers();
  if (!auth) headers.set("Authorization", "Bearer " + jwt);
  const type = req.headers.get("content-type");
  if (type) headers.set("content-type", type);
  try {
    const suffix = path.endsWith("/chat") ? "?stream=true" : "";
    const upstream = await fetch(api + path + suffix, {
      headers,
      method: req.method,
      body: req.body,
      duplex: "half",
      cache: "no-store",
      redirect: "error",
      signal: AbortSignal.timeout(300000),
    } as RequestInit);
    if (auth && upstream.ok) {
      const { access_token } = await upstream.json();
      if (!access_token) return error("Invalid session", 502);
      const out = NextResponse.json({ ok: true });
      out.cookies.set(session, access_token, {
        httpOnly: true,
        sameSite: "strict",
        secure: Boolean(origin) || req.nextUrl.protocol === "https:",
        path: "/",
      });
      return out;
    }
    const mime = upstream.headers.get("content-type") || "";
    if (
      !mime.startsWith("application/json") &&
      !mime.startsWith("text/event-stream")
    )
      return error("API unavailable", 502);
    const out = new NextResponse(upstream.body, {
      status: upstream.status,
      headers: {
        "Content-Type": mime,
        "Cache-Control": "no-store",
        "X-Accel-Buffering": "no",
      },
    });
    if (upstream.status === 429)
      out.headers.set(
        "Retry-After",
        upstream.headers.get("retry-after") || "60",
      );
    if (!auth && upstream.status === 401) out.cookies.delete(session);
    return out;
  } catch {
    return error(
      "Cannot reach the API. Check the local server and retry.",
      503,
    );
  }
}
export { proxy as GET, proxy as POST, proxy as DELETE };
