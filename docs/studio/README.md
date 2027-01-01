# Agent Project Builder Studio (local engineering preview)

Use Python 3.11 or 3.12 on Windows/Linux. From the repository, activate an isolated environment and install Agent Project Builder:

~~~bash
python -m pip install .
agentkit studio --workspace .
~~~

Open the private URL printed by Studio (do not share it). Select the framework, template, provider and a new project name. Review the plan, approve filesystem changes and package downloads, then generate. All four templates and 23 declared provider configurations are available for generation. Mock projects can also create a fresh project-local .venv, install development dependencies from PyPI, run pip check, run generated tests and launch a temporary loopback server for a synthetic HTTP smoke test. The server stops after verification.

## Python selection and provider settings

Studio starts with its own Python interpreter available. Add another trusted executable using `agentkit studio --workspace . --python /absolute/path/to/python` (repeat --python for multiple interpreters), or opt in to probing absolute PATH entries with --discover-python. Only Python 3.11 and 3.12 are supported. Discovery is bounded and skips relative PATH entries and Windows Store aliases. No Python installation is performed automatically. Only enable discovery if you trust your PATH. Select a listed interpreter before reviewing the plan. The interpreter path is rechecked before provisioning. Exported configuration intentionally omits machine-specific interpreter IDs.

Ollama projects support an optional local model identifier. Cloud providers expose optional model, deployment, region and endpoint fields according to the selected template. They populate only .env.example. Review the [provider configuration contract](../provider-configuration.md). Never enter credentials in these fields; Studio does not collect credentials or make live provider calls.

## RAG settings and your own documents

Templates that answer from documents (langgraph-rag and llamaindex-rag) show a Retrieval (RAG) section, with any provider:

1. Set **Passages retrieved per question (top-k)**, from 1 to 5. The default is 2.
2. Optionally choose your own .md or .txt files. The status line lists the files in use and the number of passages. Without files, the project uses the bundled sample documents.
3. Review the plan. It shows the number of files, passages and bytes, a SHA-256 hash and the destination path, but no document names or text. Changing top-k or the documents needs a fresh review.

| Limit | Value |
| --- | --- |
| Files | 1 to 30, .md or .txt, valid UTF-8 |
| Size | 200 KB per file, 2 MB per upload request |
| Passages | Split at up to 600 characters; at most 200 passages and 1 MB in total |
| Practical total | About 120 KB of ordinary text across all files (200 passages of 600 characters) |

The browser checks file count, type, size and encoding before uploading, and Studio checks them again. Only Studio checks the passage limits, after the upload. If a new selection is rejected, the previous one stays in use. **Remove documents** returns to the samples. Documents cannot be changed while a job is running or an agent is active.

Search matches only the letters a-z and the digits 0-9, so questions in other scripts find nothing, and text written without spaces can be rejected as one overlong word.

The documents are written to data/documents.jsonl in the new project. That file and the chosen top-k become the app's own defaults, so the app uses them as soon as it starts, without a .env file. Set AET_KNOWLEDGE_PATH or AET_TOP_K to override them. The sample data/knowledge.jsonl stays, because the generated tests use it. The managed mock agent answers from your documents by quoting the best-matching passage; this tests retrieval, not the quality of a live model's answers.

If the documents file is missing or unreadable, questions and /ready return HTTP 503; the app never falls back to the sample. In hardened mode, each tenant's file has the same name as the configured one: `data/tenants/<tenant>/documents.jsonl` for these projects.

Projects built with documents before 1 January 2027 may not have these defaults: if `app/config.py` names data/knowledge.jsonl, they still start with the sample documents. They do not update themselves. In such a project, set AET_KNOWLEDGE_PATH=data/documents.jsonl, and AET_TOP_K to your chosen number, in the environment or in .env.

**Privacy:** Studio holds the documents in memory, and keeps them after generation so that you can build another project with them. After a page reload, Studio still lists them and you can still remove them. Removing or replacing them, or closing Studio, discards that copy. Document text and names are never added to the job journal, the plan or an exported configuration.

The generated project keeps your document text in data/documents.jsonl, inside the project folder. The project's .gitignore and .dockerignore exclude that file by default, so Git does not commit it and a Docker image built from the project does not contain it: copy or mount the file wherever else you run the app. A copy or archive of the whole folder does contain it. Do not add secrets or confidential text.

The command-line equivalent reads the documents from a directory. Add --execute to generate:

~~~bash
agentkit build demo --workspace . --template langgraph-rag --top-k 3 --documents ./my-docs
~~~

## Headless equivalent

Preview without writes:

~~~bash
agentkit build demo --workspace . --template langgraph-rag --provision
~~~

Add --execute to authorise the plan and package downloads. Without --provision the operation is generation plus structural Doctor only. agentkit list --json exposes the same registered capability inventory.

## Troubleshooting decision path

| Symptom | Next action |
| --- | --- |
| Studio cannot open / invalid session | Use the printed private URL; if port occupied relaunch with --port 0. Never share the token. |
| Interpreter rejected | Use a trusted absolute Python 3.11/3.12 executable; verify venv/ensurepip and relaunch. |
| Plan rejected | Check template/provider compatibility, reserved names, destination existence and allowlisted example fields; review again. |
| Documents rejected | Read the message: check the file type, UTF-8 encoding and the limits under RAG settings. Split or shorten large documents. |
| Plan rejected after uploading documents | Studio may have restarted or received newer documents from another tab. Reload the page to see the documents it holds, choose files again if needed, and review. |
| Installation or test stage fails | Inspect retained project locally, rerun the failed stage in its .venv, or choose a fresh name. No automatic destructive retry. |
| Journal interrupted / agent cannot start after restart | Inspect retained project/processes; journal is status only. Build a fresh verified mock project to use managed testing. |
| No cloud agent launch | Expected: cloud/Ollama source generation only. Follow generated README for separately authorised manual setup. |

## Boundaries and troubleshooting

- Choose an existing private, trusted workspace. Studio does not sandbox local filesystem access or protect against other processes modifying the workspace concurrently. Do not run it with administrator privileges or in an untrusted directory.
- Existing projects are never overwritten, reused or removed. Failed projects are retained; choose a fresh name for retry. Inspect the generated README for manual recovery.
- Installation is from PyPI using development dependency ranges, not a hashed production lock. Offline inference does not imply offline installation. Corporate mirrors, offline wheelhouses and locked Studio installation are deferred.
- Live providers are generation-only; credentials and actual model connectivity are not checked. No paid inference is initiated.
- Progress is actual stage status, polled from the local server. Tab reconnection restores the current job while Studio remains running. The last job and stage events are journalled in the workspace .aet-studio directory. Only one Studio session may hold that workspace journal at a time. An unfinished job is marked interrupted on restart; it is never automatically resumed. Cancellation and timeouts stop owned subprocesses using a Linux process group or a Windows Job Object. Abrupt Linux backend termination can still leave children running; inspect the retained project and processes before retrying.
- After a successful mock provisioning job, choose Start mock agent, ask a question, inspect the actual answer/tool/source fields and select Stop agent. Only the newest verified project in the current Studio process can be launched. The session expires after 30 minutes and is stopped when Studio closes normally. The child listens on an ephemeral loopback port, with its own private bearer token; requests are proxied through the authenticated Studio API. Questions and responses are not journalled. There is no automatic launch or restart from a stored job. Live-provider projects are generation-only.
- Logs expose stage/exit status, not raw child output. For detailed diagnostics rerun the failed stage manually in the generated project environment.
- Use the same printed URL again if a session becomes invalid. If the port is busy, use --port 0 for an automatically assigned port. Ctrl+C stops the Studio server and requests cancellation of owned subprocesses. Generation itself remains atomic and completes before cancellation takes effect.

## Security

Loopback binding, an unguessable session token, strict Host/Origin validation, no CORS, restrictive content security policy, fixed operation catalogue, explicit approval, clean subprocess environments and atomic non-overwriting generation reduce the local threat surface. A virtual environment is not a sandbox. Only trusted bundled templates and package sources should be used. This preview is not intended for shared hosting, untrusted clients or production deployment.

## Verification

The standard branch CI retains its existing four-platform test matrix. The Python 3.12 Linux and Windows legs additionally exercise the shared Studio lifecycle through the headless CLI, with real isolated installation, generated tests and a temporary localhost HTTP probe. The Python 3.12 jobs also run an actual Chromium browser workflow for compatible selections, cloud example configuration, import/export, explicit approval, source generation, session reload, unauthenticated API rejection, RAG settings with synthetic documents, real mock provisioning, managed application launch, interactive invocation (including an answer from an uploaded document) and shutdown. This is automated browser acceptance, not an independent developer trial.

## Outstanding milestones

Configuration import accepts the exported version-1 JSON (with optional Ollama model, provider settings and RAG top-k) and still requires fresh plan review and approval. Uploaded documents are never part of that file: an imported configuration uses the documents Studio currently holds, or the samples if it holds none. Automatic resume, wider interpreter discovery (including Windows launcher registry), configurable tools, structured output, deployment profiles, broader browser coverage, independent trials and production acceptance (issue #50) remain separate gates. See the existing developer trial and release documentation for evidence requirements.
