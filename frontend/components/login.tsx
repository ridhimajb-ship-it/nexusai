"use client";
import { useState } from "react";
import { ArrowRight, ShieldCheck, Eye, EyeOff } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Logo, Art } from "@/components/brand";
import { api } from "@/lib/api";

export default function Login({ expired }: { expired: boolean }) {
  const [signup, setSignup] = useState(false),
    [busy, setBusy] = useState(false),
    [show, setShow] = useState(false),
    [error, setError] = useState("");
  return (
    <main className="login">
      <section className="welcome">
        <Logo />
        <Art />
        <div>
          <h2>Answers with a paper trail.</h2>
          <p>
            Search your documents, compare retrieval methods and trace every
            answer back to its source.
          </p>
        </div>
      </section>
      <section className="credentials">
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            const form = new FormData(e.currentTarget);
            setBusy(true);
            setError("");
            try {
              await api.auth(
                signup ? "register" : "login",
                String(form.get("email")).trim(),
                String(form.get("password")),
              );
              location.replace("/");
            } catch (e) {
              setError((e as Error).message);
              setBusy(false);
            }
          }}
        >
          <div className="compact">
            <Logo />
          </div>
          {expired && (
            <p role="status" className="error">
              Your session expired. Sign in again.
            </p>
          )}
          <h1>{signup ? "Create your account" : "Welcome back"}</h1>
          <p>
            {signup
              ? "Set up a private knowledge workspace."
              : "Sign in to your NexusAI workspace."}
          </p>
          <label>
            Email address
            <input
              type="email"
              required
              autoComplete="email"
              name="email"
              placeholder="you@company.com"
            />
          </label>
          <label>
            Password
            <div className="relative">
              <input
                aria-label="Password"
                name="password"
                minLength={12}
                maxLength={256}
                type={show ? "text" : "password"}
                required
                autoComplete={signup ? "new-password" : "current-password"}
                placeholder={
                  signup ? "At least 12 characters" : "Enter your password"
                }
              />
              <button
                type="button"
                aria-label={show ? "Hide password" : "Show password"}
                className="reveal"
                onClick={() => setShow(!show)}
              >
                {show ? <EyeOff /> : <Eye />}
              </button>
            </div>
          </label>
          {error && (
            <p className="error" role="alert">
              {error}
            </p>
          )}
          <Button disabled={busy} className="w-full">
            {busy ? "Please wait..." : signup ? "Create account" : "Sign in"}{" "}
            <ArrowRight />
          </Button>
          <p className="text-center">
            {signup ? "Already registered?" : "New to NexusAI?"}{" "}
            <button
              disabled={busy}
              className="link"
              type="button"
              onClick={() => {
                setSignup(!signup);
                setError("");
              }}
            >
              {signup ? "Sign in" : "Create account"}
            </button>
          </p>
          <small className="row justify-center">
            <ShieldCheck /> Workspace access is restricted to members
          </small>
        </form>
      </section>
    </main>
  );
}
