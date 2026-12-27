"use client";
import { useState, useRef } from "react";
import * as Dialog from "@radix-ui/react-dialog";
import {
  UploadCloud,
  Plus,
  FileText,
  RefreshCw,
  Trash2,
  Library,
  Files,
} from "lucide-react";
import { toast } from "sonner";
import { api, Doc } from "@/lib/api";
import { Button } from "./ui/button";
import { type Context, date } from "./workspace";

export function Create({ done }: { done: (id: string) => Promise<void> }) {
  const [open, setOpen] = useState(false),
    [busy, setBusy] = useState(false);
  return (
    <Dialog.Root open={open} onOpenChange={setOpen}>
      <Dialog.Trigger asChild>
        <Button variant="outline">
          <Plus />
          New knowledge base
        </Button>
      </Dialog.Trigger>
      <Dialog.Portal>
        <Dialog.Overlay className="cover" />
        <Dialog.Content className="modal box">
          <Dialog.Title>New knowledge base</Dialog.Title>
          <Dialog.Description>
            Choose a name for this collection of documents.
          </Dialog.Description>
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              const name = String(
                new FormData(e.currentTarget).get("name"),
              ).trim();
              if (!name) return toast.error("Enter a name");
              setBusy(true);
              try {
                const b = await api.create(name);
                await done(b.id);
                setOpen(false);
                toast.success("Knowledge base created");
              } catch (e) {
                toast.error((e as Error).message);
              } finally {
                setBusy(false);
              }
            }}
          >
            <label>
              Name
              <input
                name="name"
                required
                maxLength={120}
                placeholder="e.g. Research papers"
              />
            </label>
            <div className="row justify-end">
              <Dialog.Close asChild>
                <Button type="button" variant="outline">
                  Cancel
                </Button>
              </Dialog.Close>
              <Button disabled={busy}>Create</Button>
            </div>
          </form>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
export function LibraryView({ data, base, select, refresh }: Context) {
  const [busy, setBusy] = useState(""),
    [percent, setPercent] = useState(0),
    [drag, setDrag] = useState(false),
    [error, setError] = useState("");
  const input = useRef<HTMLInputElement>(null);
  const docs = data.documents.filter((x) => x.base_id === base);
  const owner = data.account.role === "owner";
  async function run(
    label: string,
    job: () => Promise<unknown>,
    message: string,
  ) {
    setBusy(label);
    setError("");
    setPercent(0);
    try {
      await job();
      toast.success(message);
    } catch (e) {
      const msg = (e as Error).message;
      setError(msg);
      toast.error(msg);
    } finally {
      await refresh();
      setBusy("");
    }
  }
  async function upload(files: FileList) {
    if (busy) return;
    for (const f of Array.from(files)) {
      if (
        !/\.(txt|pdf)$/i.test(f.name) ||
        !f.size ||
        f.size > data.max_upload_mb * 1048576
      ) {
        const msg =
          "Choose a nonempty PDF or TXT up to " + data.max_upload_mb + " MB.";
        setError(msg);
        toast.error(msg);
        continue;
      }
      await run(
        "Uploading " + f.name,
        () => api.upload(base, f, setPercent),
        "Document indexed",
      );
    }
  }
  function remove(d: Doc) {
    if (confirm("Delete " + d.filename + " and its indexed chunks?"))
      void run(
        "Deleting " + d.filename,
        () => api.remove(d.id),
        "Document deleted",
      );
  }
  if (!data.bases.length)
    return (
      <div className="empty">
        <Library />
        {owner
          ? "Create your first knowledge base to upload documents."
          : "Your workspace has no knowledge bases yet."}
      </div>
    );
  return (
    <>
      <div className="row selector">
        <Library />
        <label htmlFor="library">Knowledge base</label>
        <select
          id="library"
          value={base}
          disabled={!!busy}
          onChange={(e) => {
            select(e.target.value);
            setError("");
          }}
        >
          {data.bases.map((b) => (
            <option key={b.id} value={b.id}>
              {b.name}
            </option>
          ))}
        </select>
      </div>
      {owner ? (
        <>
          <input
            hidden
            ref={input}
            aria-label="Upload documents"
            type="file"
            multiple
            accept=".txt,.pdf"
            onChange={(e) => {
              if (e.target.files) void upload(e.target.files);
              e.target.value = "";
            }}
          />
          <button
            className={"drop " + (drag ? "drag" : "")}
            disabled={!!busy}
            onClick={() => input.current?.click()}
            onDragOver={(e) => {
              e.preventDefault();
              setDrag(true);
            }}
            onDragLeave={() => setDrag(false)}
            onDrop={(e) => {
              e.preventDefault();
              setDrag(false);
              void upload(e.dataTransfer.files);
            }}
          >
            <UploadCloud />
            <strong>
              {busy
                ? percent === 100
                  ? "Processing and indexing..."
                  : busy
                : "Drop documents here or browse files"}
            </strong>
            {busy.startsWith("Uploading") ? (
              <progress value={percent} max="100" />
            ) : (
              <small>
                PDF or TXT &middot; Up to {data.max_upload_mb} MB per file
              </small>
            )}
          </button>
        </>
      ) : (
        <p>View only. Owners manage documents.</p>
      )}
      {error && (
        <p role="alert" className="error">
          {error}
        </p>
      )}
      <h2>
        Documents <small>{docs.length}</small>
      </h2>
      {!docs.length ? (
        <div className="empty">
          <Files />
          No documents in this knowledge base.
        </div>
      ) : (
        <div className="box docs">
          {docs.map((d) => (
            <div key={d.id} className="row document">
              <FileText />
              <div className="spacer min-w-0">
                <strong>{d.filename}</strong>
                <small>
                  {date(d.created_at)} &middot;{" "}
                  {d.size_bytes < 1024
                    ? d.size_bytes + " B"
                    : (d.size_bytes / 1024).toFixed(1) + " KB"}{" "}
                  &middot; {d.pages} {d.pages === 1 ? "page" : "pages"} &middot;{" "}
                  {d.chunk_count} {d.chunk_count === 1 ? "chunk" : "chunks"}
                </small>
              </div>
              <span className={"badge " + d.status}>{d.status}</span>
              {owner && (
                <div className="row">
                  <button
                    className="icon"
                    title="Re-index"
                    aria-label={"Re-index " + d.filename}
                    disabled={!!busy}
                    onClick={() =>
                      run(
                        "Re-indexing " + d.filename,
                        () => api.reindex(d.id),
                        "Document re-indexed",
                      )
                    }
                  >
                    <RefreshCw />
                  </button>
                  <button
                    disabled={!!busy}
                    className="icon danger"
                    title="Delete"
                    aria-label={"Delete " + d.filename}
                    onClick={() => remove(d)}
                  >
                    <Trash2 />
                  </button>
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </>
  );
}
