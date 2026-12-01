# Health Claim Checklist Assistant

A local prototype for Indian health insurance claims. Work through the guided chat, use the category tabs to check off your documents, and ask questions such as “Do I need a cancelled cheque?”, “What’s missing?” or “Explain R23”. Warning summaries can be expanded for details.

Once the claim questions are complete and all required documents are marked received, a dismissible confirmation appears. It does not indicate insurer approval.

**Rule source:** [Claim Checklist Assistant.html](<./Claim Checklist Assistant.html>). This implementation uses only the HTML sample, not the Word implementation checklist. Sample requirements, timing and readiness are not coverage determinations. Confirm them against your insurer's actual policy.

## Run on Windows

Use Python 3.11+ with SQLite FTS5 and Node.js 20.19+ or 22.12+. From this folder in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

Open [the app](http://127.0.0.1:8000) or [the API docs](http://127.0.0.1:8000/docs). For React development, leave FastAPI running and run `npm.cmd --prefix frontend run dev` in a second terminal; Vite proxies `/api` to FastAPI.

## Streamlit assignment demo

The Streamlit version embeds the same React interface and uses the same sample checklist and chat rules. Filename matching runs in the browser; file contents and filenames are not uploaded.

To run it locally after installing `requirements.txt`:

```powershell
.\.venv\Scripts\python.exe -m streamlit run streamlit_app.py
```

For Streamlit Community Cloud, commit and push the changes, select this repository and branch, and set **Main file path** to `streamlit_app.py`. The cloud service installs `requirements.txt`; the checked-in `Claim Checklist Assistant.html` and `frontend/streamlit_build` are also required. After editing the React interface, rebuild the Streamlit component with `npm.cmd --prefix frontend run build:streamlit` and commit the updated build.

This is a public demonstration, not a secure claims service. Do not enter real names, personal identifiers, account numbers, medical details, or other sensitive information. Claim details and chat questions are sent to the server for evaluation. Refreshing or starting over clears the interface. The prototype has no authentication and does not guarantee claim approval.

## How it works

- At startup, FastAPI creates a read-only, in-memory SQLite catalog with the original HTML and its SHA-256 digest, 29 document specifications and their sample rules, six warnings, a route explainer, and an FTS5 search index. The checked-in seed is the auditable mapping from the prototype to structured rules; editing the HTML does not automatically change the mapped rules.
- The checklist engine evaluates structured claim details against SQLite predicates and keeps required and suggested documents separate. Unknown fields do not trigger rules that require them. The rupee and deadline thresholds follow the executable HTML prototype; dates use the India calendar. Readiness measures marked documents, not insurer approval.
- Chat retrieves curated passages using exact rule IDs or SQLite FTS5/BM25 and assembles deterministic, citation-backed answers. It uses no LLM, embedding service or external data source. It cannot change claim details or mark documents; users confirm intake choices and checklist state in the interface. The UI shows the server's answer instructions.
- In the React version, the browser keeps claim state and chat history in memory, sends claim inputs and questions to local FastAPI for evaluation, and sends only rule IDs for marked documents. File contents and filenames never leave the browser. Refresh or **Start over** clears the session. Do not enter real identifiers or medical details. The prototype has no authentication; use it only with fictional examples.

## Validate

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
npm.cmd --prefix frontend test
npm.cmd --prefix frontend run build
```
