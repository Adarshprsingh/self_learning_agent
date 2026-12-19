# Fabson · Personal study workspace

Fabson combines a Python tool-calling assistant with a study planner, searchable notes, flashcards, a focus timer and a calculator. Run the dashboard locally without an API key. Enable Groq for conversational AI and learning from corrections.

![Fabson dashboard](docs/workspace.png)

## Start the dashboard

Use Python 3.11 or 3.12. From the project folder, run the following in a terminal.

```sh
python -m venv venv
# Windows PowerShell
.\venv\Scripts\python.exe -m pip install -r requirements-web.txt
.\venv\Scripts\python.exe -m uvicorn server:app --host 127.0.0.1 --port 8000
```

On macOS or Linux, use these commands instead.

```sh
python3 -m venv venv
venv/bin/python -m pip install -r requirements-web.txt
venv/bin/python -m uvicorn server:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000 for the ThreeUI Kibori workshop. Choose **Open Fabson** at any time or bookmark http://127.0.0.1:8000/workspace to go straight to your study tools. The workshop requires WebGL 2 and can take a while on software graphics. Its commission form is a demo and sends no data.

The verified ThreeUI files are in `landing/src/shaders` and `landing/public`. FastAPI serves the sandboxed scene with a local copy of Three.js 0.169.0. A small script in `web/kibori-form.js` triggers the original local validation inside the sandbox, which blocks native form submissions. The React wrapper is prebuilt. To rebuild it after source changes, run `npm ci` and `npm run build` in `landing/`.

The dashboard uses plain JavaScript and CSS. No Node build is required. Stop the server with Ctrl+C. For development, append `--reload`.

If you already have a Chroma database or legacy memory.json, install **requirements.txt** instead. This also supports the original Streamlit chat via `python -m streamlit run app.py` inside the activated environment.

## Try a study session

1. In Assistant, enter `/task Revise binary search`. Check Tasks and start the 25-minute timer from Overview. Keep the tab open during the session.
2. Enter `/note Binary search requires sorted input`, then `/find sorted`.
3. Enter `/card What is the time complexity of binary search? | O(log n)`. Reveal the answer in Flashcards. **Again** makes it due immediately. **Got it** schedules reviews after 1, 3, 7, 14, 30 and 60 days.
4. Try `/calc (45 + 15) / 3`, `/tasks` or `/remember I prefer worked examples`. Commands execute locally. The tool name and status appear below the answer.

## Optional AI and memory

Set GROQ_API_KEY in your environment or a private .env file using .env.example as a template. Restart the server. MODEL and AGENT_NAME are optional. Choose a Groq model that supports function calls and JSON responses. Try asking “Make two flashcards about binary search and add a revision task.” Use **Teach a correction** on an AI reply to generate a structured lesson. Review or forget lessons under Memory.

New workspaces use SQLite and keyword overlap for recall. Set FABSON_MEMORY=chroma for semantic retrieval with the full dependencies. Chroma downloads its model from chroma-onnx-models.s3.amazonaws.com on first embedding. Existing chroma_db/chroma.sqlite3 or memory.json selects Chroma by default. Switching modes changes the active fact and lesson store without copying data between them. Legacy notes.txt lines are imported once into SQLite on first use.

## How the Python agent works

- **agent/core.py** builds a prompt, calls the model and routes up to eight tool requests per round for up to five rounds. The dashboard sends the last six AI exchanges as history. Failed turns are discarded. Completed tool writes can survive a failed turn, so check saved items before retrying.
- **agent/tools.py** exposes eight functions to both the model and local commands. The calculator evaluates a restricted Python syntax tree.
- **agent/reflection.py** checks the model's JSON with Pydantic. **agent/memory.py** retrieves saved facts and lessons for later prompts.
- **agent/workspace.py** handles SQLite operations. **server.py** validates HTTP requests and serves **web/**. The model loop uses the OpenAI-compatible SDK directly. The original practice scripts remain in learning_steps/.

## Privacy and backup

This app is single-user with no login. Keep it on loopback. Anyone with access to the server can view and modify the workspace. Groq receives AI questions, recent AI history, relevant memories, requested tool results and submitted feedback. Local slash commands are excluded from AI history, but their saved items can later be retrieved by tools or memory. Clear chat and delete saved items separately.

Local records are unencrypted. Stop the app before backing up fabson.sqlite3 (existing installations keep their original .sqlite3 filename) and, when applicable, chroma_db. Keep the live database outside synced folders. Store a closed backup or a source ZIP in OneDrive. Do not share .env, logs or personal study data with source code.

## Tests

With the environment activated, run `python -m unittest discover -s tests -v`. Tests use temporary databases and simulated model responses. No Groq key is needed.

## Document library

![Search and page citations](docs/library.png)

Open **Library** and import a trusted, text-based PDF, DOCX, saved HTML, Markdown or UTF-8 text file. Each upload supports 5 MiB, 500,000 extracted characters and up to 150 PDF pages. Scanned pages require external OCR. HTML imports use saved files and do not fetch remote links. Only the filename, digest and extracted passages are persisted. Use Python with SQLite FTS5.

Search directly or type `/docs chlorophyll` in Assistant. Groq can also call search_documents for questions about uploaded materials. Check generated citations against Library results. Excerpts and filenames may be sent to Groq when that tool is used. Removing a source leaves previous chat excerpts and saved memories intact. Only connect trusted clients and use documents you trust.

The local search engine combines SQLite BM25 rankings and character TF-IDF cosine similarity using reciprocal rank fusion. When there are at least 12 passages and 12 features, truncated SVD projects the vectors into a smaller latent space. This is a local statistical model without pretrained neural embeddings. It works best with a small study library. The first query after an import or deletion rebuilds the vector cache.

Run `python evaluate.py` in the activated environment for Recall@3 and mean reciprocal rank over six fixed queries in a temporary database. It measures retrieval only. Use additional representative questions from your subject before drawing conclusions about quality.

## Optional Model Context Protocol server

Install `python -m pip install -r requirements-mcp.txt`. In a trusted MCP client, configure a stdio server with the absolute path to this project's virtual environment Python executable as the command and the absolute path to mcp_server.py as its only argument. No HTTP listener or Groq key is required. The client can call calculate, search_notes and search_documents. Read access includes private study materials. Do not connect untrusted clients.
