import { readFileSync } from "node:fs";
import { test, expect, Page } from "@playwright/test";
import { randomUUID } from "node:crypto";
if (process.env.NEXUS_BROWSER_TEST !== "1")
  throw Error("Use scripts/test_backend.ps1 -Browser");
const password = randomUUID();
const email = "demo@example.com";
const nav = (p: Page, n: string) =>
  p
    .getByRole("navigation")
    .getByRole("button", { name: n, exact: true })
    .click();
const snap = async (p: Page, name: string) => {
  await p.evaluate(() => document.fonts.ready.then(() => true));
  await p.screenshot({
    path: "../docs/screenshots/" + name + ".png",
    animations: "disabled",
    fullPage: true,
  });
};
async function authenticate(p: Page, register = false, address = email) {
  await p.goto("/login");
  if (register) await p.getByText("Create account", { exact: true }).click();
  await p.getByLabel("Email address").fill(address);
  await p.getByLabel("Password", { exact: true }).fill(password);
  await p
    .getByRole("button", {
      name: register ? "Create account" : "Sign in",
      exact: true,
    })
    .click();
  await expect(p.getByRole("heading", { name: "Overview" })).toBeVisible();
}
test("Real workspace lifecycle", async ({ page: p }) => {
  const errors: string[] = [],
    requests: string[] = [];
  p.on("pageerror", (e) => errors.push(e.message));
  p.on("console", (m) => {
    if (
      m.type() === "error" &&
      !/Failed to load resource.*(409|422)/.test(m.text())
    )
      errors.push(m.text());
  });
  p.on("response", (r) => {
    if (r.url().includes("/api/")) {
      requests.push(
        r.status() +
          " " +
          r
            .url()
            .split("/api/")[1]
            .replace(/[a-f0-9-]{36}/g, ":id"),
      );
      if (r.status() >= 400 && ![409, 422].includes(r.status()))
        errors.push(String(r.status()));
    }
  });
  await p.goto("/");
  await expect(p).toHaveURL(/login/);
  console.log(
    "Login navigation ms",
    await p.evaluate(
      () => performance.getEntriesByType("navigation")[0].duration,
    ),
  );
  await snap(p, "login");
  await authenticate(p, true);
  const cookie = (await p.context().cookies()).find(
    (c) => c.name === "nexus_session",
  );
  expect(cookie?.httpOnly).toBeTruthy();
  expect(cookie?.sameSite).toBe("Strict");
  expect(
    (
      await p.request.post("/api/logout", {
        headers: { Origin: "https://example.invalid" },
      })
    ).status(),
  ).toBe(403);
  expect((await p.request.get("/api/unknown")).status()).toBe(404);
  expect(
    (await p.request.get("/api/workspace")).headers()["cache-control"],
  ).toContain("no-store");
  expect(
    await p.evaluate(() => document.cookie.includes("nexus_session")),
  ).toBe(false);
  await p.getByLabel("Log out").click();
  await expect(p).toHaveURL(/login/);
  await authenticate(p);
  await p.getByText("New knowledge base", { exact: true }).click();
  await p.getByRole("dialog").getByLabel("Name").fill("Mission handbook");
  await p.getByRole("button", { name: "Create", exact: true }).click();
  const input = p.getByLabel("Upload documents");
  const upload = (name: string, body: string) =>
    input.setInputFiles({
      name,
      mimeType: "text/plain",
      buffer: Buffer.from(body),
    });
  await upload("wrong.exe", "invalid");
  await expect(p.getByText(/Choose a nonempty/).first()).toBeVisible();
  await upload("empty.txt", "   ");
  await expect(p.getByText("No extractable text").first()).toBeVisible();
  const fact = "Saturn has rings made of ice particles, rock and dust.";
  await upload("Saturn field notes.txt", fact);
  await expect(p.getByText("ready", { exact: true })).toBeVisible();
  await upload("copy.txt", fact);
  await expect(p.getByText(/already exists/).first()).toBeVisible();
  const bytes = Array.from(readFileSync(process.env.DEMO_PDF!));
  const transfer = await p.evaluateHandle((data) => {
    const dt = new DataTransfer();
    dt.items.add(
      new File([new Uint8Array(data)], "Orbital mechanics.pdf", {
        type: "application/pdf",
      }),
    );
    return dt;
  }, bytes);
  await p.locator(".drop").dispatchEvent("drop", { dataTransfer: transfer });
  await expect(p.getByText("ready", { exact: true })).toHaveCount(2);
  await p.getByLabel("Re-index Saturn field notes.txt").click();
  await expect(p.getByText("Document re-indexed").first()).toBeVisible();
  await p.waitForTimeout(4400);
  await snap(p, "documents");
  await nav(p, "AI Assistant");
  const question = "What are Saturn's rings made of?";
  const ask = async (q: string) => {
    await p.getByLabel("Question", { exact: true }).fill(q);
    await p.getByLabel("Send question").click();
  };
  const stream = p.waitForResponse((r) => r.url().endsWith("/chat"));
  await ask(question);
  expect((await stream).headers()["content-type"]).toContain(
    "text/event-stream",
  );
  await expect(p.locator(".markdown").first()).toContainText("ice particles");
  await p
    .locator("summary")
    .filter({ hasText: "Saturn field notes.txt" })
    .first()
    .click();
  await expect(p.locator("details[open]")).toContainText(fact);
  await snap(p, "assistant");
  await p.setViewportSize({ width: 390, height: 844 });
  await expect(p.locator(".thread > small")).toBeInViewport({ ratio: 1 });
  await snap(p, "mobile-chat");
  await p.setViewportSize({ width: 1440, height: 950 });
  await ask("Who designed the first diesel engine?");
  await expect(p.getByText(/Insufficient context/)).toBeVisible();
  await nav(p, "Overview");
  await expect(p.locator(".stats b")).toHaveText(["1", "2", "2"]);
  await snap(p, "overview");
  await p.locator(".entry").first().click();
  await expect(p.locator("summary").first()).toContainText(
    "Saturn field notes",
  );
  await nav(p, "Retrieval Playground");
  await p.getByPlaceholder("Enter a question or exact keyword").fill(question);
  await p.getByLabel("Candidates").fill("8");
  await p.getByLabel("Top K").fill("2");
  await p.getByRole("button", { name: "Compare", exact: true }).click();
  await expect(p.locator(".lane")).toHaveCount(3);
  await expect(p.locator(".lane2")).toContainText("Reranker");
  await expect(p.locator(".lane1")).toContainText("BM25");
  await snap(p, "playground");
  await p.getByLabel("Toggle theme").click();
  await expect(p.locator("html")).toHaveClass(/dark/);
  await snap(p, "playground-dark");
  await p.getByLabel("Toggle theme").click();
  await nav(p, "RAG Evaluation");
  await expect(p.locator(".reference")).toBeVisible();
  await p.getByRole("button", { name: "Run benchmark" }).click();
  await expect(p.locator(".reference")).toHaveCount(0);
  await expect(p.locator(".measurements")).toBeVisible({ timeout: 240000 });
  const report = p.waitForEvent("download");
  await p.getByRole("button", { name: "JSON", exact: true }).click();
  expect(
    JSON.parse(readFileSync(await (await report).path(), "utf8")).results,
  ).toHaveLength(162);
  await nav(p, "Settings");
  await expect(p.getByText("Disabled", { exact: true })).toBeVisible();
  await snap(p, "settings");
  await p.getByLabel("Toggle sidebar").click();
  await expect(p.locator(".shell")).toHaveClass(/mini/);
  await p.getByLabel("Toggle sidebar").click();
  await nav(p, "Overview");
  await p.setViewportSize({ width: 390, height: 844 });
  await snap(p, "mobile");
  expect(
    await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
  ).toBe(true);
  await p.getByLabel("Toggle sidebar").click();
  await nav(p, "Knowledge bases");
  await p.setViewportSize({ width: 1440, height: 950 });
  p.once("dialog", (d) => d.accept());
  await p.getByLabel("Delete Saturn field notes.txt").click();
  await expect(p.getByLabel("Delete Saturn field notes.txt")).toHaveCount(0);
  await p.getByLabel("Log out").click();
  await expect(p).toHaveURL(/login/);
  expect((await p.request.get("/api/workspace")).status()).toBe(401);
  console.log(requests);
  expect(errors).toEqual([]);
});
test("unavailable backend", async ({ page: p }) => {
  await p.goto("http://127.0.0.1:13001/login");
  await p.getByLabel("Email address").fill(email);
  await p.getByLabel("Password", { exact: true }).fill(password);
  await p.getByRole("button", { name: "Sign in" }).click();
  await expect(p.locator("form [role=alert]")).toContainText("Cannot reach");
});
test("expired signed session", async ({ page: p }) => {
  await authenticate(p, true, "expiry@example.com");
  await p.waitForTimeout(62000);
  if (!p.url().includes("expired"))
    await p.getByLabel("Refresh workspace").click();
  await expect(p).toHaveURL(/login\?expired=1/);
  await expect(p.getByText(/session expired/)).toBeVisible();
  expect(
    (await p.context().cookies()).some((c) => c.name === "nexus_session"),
  ).toBe(false);
});
test("benchmark persists, charts and exports real trials", async ({
  page: p,
}) => {
  const errors: string[] = [];
  p.on("pageerror", (e) => errors.push(e.message));
  p.on("console", (m) => {
    if (m.type() === "error") errors.push(m.text());
  });
  await authenticate(p, true, "benchmark@example.com");
  await nav(p, "RAG Evaluation");
  await expect(p.locator(".reference")).toBeVisible();
  await p.evaluate(() => window.scrollTo(0, 0));
  await p.screenshot({
    path: "../docs/screenshots/evaluation.png",
    animations: "disabled",
  });
  await p.getByRole("button", { name: "Run benchmark" }).click();
  await expect(p.locator(".reference")).toHaveCount(0);
  await expect(p.locator(".measurements")).toBeVisible({ timeout: 240000 });
  await expect(p.locator(".bar")).toHaveCount(9);
  await expect(p.locator(".case")).toHaveCount(54);
  await p.reload();
  await nav(p, "RAG Evaluation");
  await expect(p.locator(".case")).toHaveCount(54);
  await expect(p.locator(".reference")).toHaveCount(0);
  await p.locator(".breakdown summary").click();
  await expect(
    p.locator(".breakdown table").last().locator("tbody tr"),
  ).toHaveCount(12);
  await p.locator(".breakdown summary").click();
  await p.getByLabel("Failures only").check();
  await p.screenshot({
    path: "../.local/filtered-evaluation.png",
    animations: "disabled",
  });
  await p.getByLabel("Failures only").uncheck();
  await p.locator(".case summary").first().click();
  await expect(p.locator(".case[open]")).toContainText("Gold sources");
  for (const kind of ["JSON", "CSV"]) {
    const file = p.waitForEvent("download");
    await p.getByRole("button", { name: kind, exact: true }).click();
    const download = await file;
    const path = await download.path();
    const text = readFileSync(path, "utf8");
    if (kind === "JSON") {
      const report = JSON.parse(text);
      expect(report.results).toHaveLength(162);
      expect(report.summary.vector.answerable).toBe(44);
      console.log(JSON.stringify(report.summary));
      await download.saveAs("../.local/cedar-run.json");
    } else expect(text.split("\r\n")).toHaveLength(163);
  }
  await p.setViewportSize({ width: 390, height: 844 });
  expect(
    await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
  ).toBe(true);
  expect(errors).toEqual([]);
});
