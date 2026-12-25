# Local developer trial help

| Symptom | What to do |
| --- | --- |
| Python 3.12 command is missing | On Windows, run `py -0p` to see installed versions. On Linux, try `python3.11 --version`. Create the environment with either supported version. |
| PowerShell blocks activation | Stay in the repository root. Run `$env:Path = "$(Resolve-Path .venv\Scripts);$env:Path"` for this terminal, then check `python -c "import sys; print(sys.executable)"` points inside `.venv`. |
| `agentkit` is missing | With the environment active, run `python -m pip install -e .` from the repository root. Use `python -m aet_scaffolder list` to check the installation. |
| `pilot-rag` already exists | For a fresh trial, start in a new working directory. To resume, enter the existing generated project and continue from the interrupted step. |
| pytest or Uvicorn cannot import an app dependency | From the generated `pilot-rag` directory, run `python -m pip install -e ".[dev]"` using the same environment as the server. |
| Port 8000 is busy | Use `--port 8001` in the server command and open `http://127.0.0.1:8001/docs`. |
| HTTP 422 | In **POST /ask**, replace the entire request body with the example JSON, including the `question` key and double quotes. |
| The second answer is wrong or the corpus fails to load | Open the printed path ending in `pilot-rag/data/knowledge.jsonl`. Check the new record appears exactly once, on one line, with plain double quotes and no trailing comma. Save as UTF-8 and repeat the second request. |

If still blocked, record the step and the error category in the [private reviewer form](reviewer-notes-template.md). [Return to the trial](independent-trial.md).
