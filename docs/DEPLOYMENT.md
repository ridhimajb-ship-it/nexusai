# Deployment decision

**Local demonstration only.** Publishing this repository makes the code and synthetic examples available. No public application, database, external vector service or billing account was provisioned.

## Free hosting review

Reviewed 27 December 2026. Quotas and eligibility change. Confirm terms again before provisioning anything.

| Candidate | What fits | Remaining constraint |
|---|---|---|
| [Vercel Hobby](https://vercel.com/docs/plans/hobby) | Next.js for an eligible personal project | The API, local models and persistent stores still need a separate host. Review personal-use conditions and proxy timeouts. |
| [Render free web service](https://render.com/docs/free) | A FastAPI web process | Idle suspension and ephemeral files make a local Qdrant directory and downloaded weights unreliable. |
| [Hugging Face CPU Basic](https://huggingface.co/docs/hub/spaces-overview) | Two vCPUs and 16 GB of RAM can accommodate the measured CPU model footprint | [Default storage is ephemeral](https://huggingface.co/docs/hub/main/spaces-storage). Sleep, cold starts and durable state remain concerns. |
| [Neon Free](https://neon.com/pricing) | Managed PostgreSQL within free quotas | Source bytes, chunks, turns and evaluation rows all consume storage. Check suspend behavior, pooling and migrations. |
| [Qdrant Cloud Free](https://qdrant.tech/pricing/) | Single node with 1 GB RAM and 4 GB disk for a prototype | No high availability. The current code opens a local directory. Remote access needs a server client, authentication, TLS and a re-index and isolation test. |

A split prototype may be feasible. None of these services alone provides a verified, durable, no-billing deployment of this Windows setup. Combining them adds failure modes and network trust boundaries. The cost-conscious choice is the [reproducible local setup](../README.md#run-locally-on-windows), [two-minute demonstration](DEMO_SCRIPT.md) and [saved runs](benchmarks/cedar.md). No live provider comparison or uptime test was performed.

## Release gates

1. Budget for model startup. The two model directories occupied 226,226,875 bytes. A Windows Python worker reached about 792 MiB in a snapshot. Start load testing at 4 GiB available API RAM, accounting separately for Node, database and peak parsing memory. This is an estimate. Keep a single writer for embedded Qdrant.
2. Keep PostgreSQL and vector files on persistent storage. Configure least-privilege database access, encrypted backups, restore drills and a recovery path for interrupted indexing. The bundled development PostgreSQL bootstrap user is unsuitable for public use.
3. Enforce private API networking, canonical HTTPS host, origin validation, secure cookies, upstream request/time limits, per-identity quotas, controlled registration and secret rotation. Never expose database or provider credentials to the browser. Isolate PDF parsing. Verify production headers, forwarded hosts and session expiry under a real TLS proxy.
4. Both Python dependency audits flagged [Pillow CVE-2026-137940](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9) in 13.0.0. No fixed version appeared in the audit output. The affected integer ImageMath operations can crash a process. The PDF/TXT workflow does not use these operations. Keep image arithmetic and image uploads disabled, isolate any future image worker and check whether an optional dependency can be removed before adding OCR. Monitor releases, update both locks when a fix is available and repeat the PDF, model, evaluation and browser suites. Do not suppress the finding.
5. Reassess document privacy, prompt injection, unsupported claims, log retention and optional provider consent. Run independent security and concurrency testing. See [security report](SECURITY_REPORT.md) and [performance report](PERFORMANCE_REPORT.md).
