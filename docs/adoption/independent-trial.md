# Test Agent Project Builder locally

Generate a LangGraph RAG app and check that it answers from a document you add. Use Git, Python 3.11 or 3.12, and an internet connection for package installation. The mock provider runs locally without credentials.

## 1. Set up

In a fresh working directory, run:

```text
git clone https://github.com/AdityaSreevatsaK/agentic-engineering-toolkit.git
cd agentic-engineering-toolkit
```

Create and activate a virtual environment. Choose your terminal:

**Windows PowerShell**
```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**Linux Bash**
```bash
python3.12 -m venv .venv
source .venv/bin/activate
```

If using Python 3.11, substitute `3.11` for `3.12`. In the same terminal, install Agent Project Builder and run the preflight:

```text
python -m pip install -e .
python scripts/adoption_preflight.py
```

## 2. Generate, test and start the app

Start recording hands-on time here. Record download waits separately.

```text
agentkit list
agentkit new pilot-rag --template langgraph-rag --provider mock
agentkit doctor pilot-rag
cd pilot-rag
python -m pip install -e ".[dev]"
python -m pytest -q
python -c "from pathlib import Path; print(Path('data/knowledge.jsonl').resolve())"
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Check that Doctor and pytest pass. Keep the server running and save the printed file path for the next step.

## 3. Check both answers

1. Open [the local API](http://127.0.0.1:8000/docs). Expand **POST /ask**, select **Try it out**, replace the request body with the JSON below and select **Execute**.

   ```json
   {"question":"What is the sample return policy?"}
   ```

   Expect HTTP 200, an answer containing **30 days**, and `returns` in `source_ids`.

2. In a text editor, open the file at the printed path. Keep the existing lines and append this record on its own line. Save as UTF-8. Editing the corpus does not require a server restart.

   ```json
   {"id":"violet-manual","text":"Violet reference manuals are indexed on Thursday."}
   ```

3. Submit the following body to **POST /ask**:

   ```json
   {"question":"Which day are violet reference manuals indexed?"}
   ```

   Expect HTTP 200, an answer containing **Thursday**, and `violet-manual` in `source_ids`.

4. Press **Ctrl+C** in the server terminal. Once the prompt returns, run `python -m pytest -q` again.

**Finish:** Record both responses' pass/fail results, test outcome, hands-on minutes, fixes, blockers and any help in a private copy of the [reviewer form](reviewer-notes-template.md). An independent pass requires both answers and both test runs to succeed without author intervention.

[Common errors and fixes](trial-help.md) · [Trial protocol and evidence guidance](README.md)
