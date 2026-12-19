"""Fabson's single-user HTTP interface. Run on loopback."""

from datetime import date
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool
from starlette.middleware.trustedhost import TrustedHostMiddleware

from agent import config, library, workspace
from agent.core import new_conversation, run_agent
from agent.memory import LocalMemory, get_store
from agent.reflection import reflect
from agent.tools import calculate, local_command

app = FastAPI(title="Fabson", version="2.1")
app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"]
)
Kind = Literal["notes", "tasks", "cards"]
MemoryKind = Literal["facts", "lessons"]


class Entry(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    text: str = Field(min_length=1, max_length=4000)
    detail: str = Field(default="", max_length=4000)


@app.middleware("http")
async def protect(request: Request, call_next):
    if request.method != "GET" and request.headers.get("x-fabson") != "1":
        return JSONResponse({"detail": "Missing request header"}, status_code=403)
    response = await call_next(request)
    response.headers.setdefault(
        "Content-Security-Policy",
        "default-src 'self'; frame-ancestors 'none'; base-uri 'none'",
    )
    # Module and font requests from the sandbox have an opaque origin.
    if (
        request.url.path.startswith("/landing-pages/kibori-assets/")
        or request.url.path == "/three.module.min.js"
    ):
        response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/api/state")
def state():
    store = get_store()
    return {
        "name": config.AGENT_NAME,
        "documents": library.catalog(),
        "online": bool(config.API_KEY),
        "model": config.MODEL,
        "today": date.today(),
        "memory": "Keyword" if isinstance(store, LocalMemory) else "Semantic",
        "facts": store.list_facts(),
        "lessons": store.list_lessons(),
        **{k: workspace.records(k) for k in ("tasks", "notes", "cards", "turns")},
    }


@app.post("/api/items/{kind}")
def create(kind: Kind, item: Entry):
    if kind == "cards" and not item.detail:
        raise HTTPException(422, "An answer is required.")
    return {"id": workspace.add(kind, item.text, item.detail)}


@app.post("/api/items/{kind}/{key}/{action}")
def change(kind: Kind, key: int, action: Literal["delete", "toggle", "again", "known"]):
    try:
        if not workspace.update(kind, key, action):
            raise HTTPException(404, "Item no longer exists.")
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return {"ok": True}


@app.post("/api/memory")
def remember(item: Entry):
    get_store().add_fact(item.text)
    return {"ok": True}


@app.delete("/api/memory/{kind}/{key}")
def forget(kind: MemoryKind, key: str):
    store = get_store()
    (store.delete_fact if kind == "facts" else store.delete_lesson)(key)
    return {"ok": True}


@app.post("/api/calculate")
def compute(item: Entry):
    return {"answer": calculate(item.text)}


@app.delete("/api/chat")
def reset():
    with workspace.database() as db:
        db.execute("DELETE FROM items WHERE kind='turns'")
    return {"ok": True}


@app.post("/api/chat")
def chat(item: Entry):
    if item.text.startswith("/"):
        answer, trace = local_command(item.text)
        workspace.add("turns", item.text, answer, " / ".join(trace))
        return {"trace": trace}
    if not config.API_KEY:
        raise HTTPException(503, "Set GROQ_API_KEY and restart Fabson to enable chat.")
    messages = new_conversation()
    with workspace.database() as db:
        history = db.execute(
            "SELECT text, detail FROM items WHERE kind='turns' AND text NOT LIKE '/%' ORDER BY id DESC LIMIT 6"
        ).fetchall()
    for question, answer in reversed(history):
        messages.extend(
            [
                {"role": "user", "content": question},
                {"role": "assistant", "content": answer[:4000]},
            ]
        )
    messages.append({"role": "user", "content": item.text})
    checkpoint = len(messages)
    answer, trace = run_agent(messages, item.text)
    if len(messages) <= checkpoint:
        raise HTTPException(502, answer + " Check saved items before retrying.")
    workspace.add("turns", item.text, answer, " / ".join(trace))
    return {"trace": trace}


@app.post("/api/feedback/{key}")
def feedback(key: int, item: Entry):
    if not config.API_KEY:
        raise HTTPException(503, "Groq is unavailable.")
    with workspace.database() as db:
        turn = db.execute(
            "SELECT text,detail FROM items WHERE id=? AND kind='turns'", (key,)
        ).fetchone()
    if not turn:
        raise HTTPException(404, "Turn no longer exists.")
    lesson = reflect(*turn, item.text)
    if not lesson:
        raise HTTPException(502, "No valid lesson returned. Try again.")
    return lesson


@app.post("/api/library")
async def upload(request: Request, name: str = Query(min_length=1, max_length=180)):
    raw = bytearray()
    async for chunk in request.stream():
        if len(raw) + len(chunk) > library.MAX_BYTES:
            raise HTTPException(413, "Maximum upload size is 5 MiB.")
        raw.extend(chunk)
    try:
        return {"id": await run_in_threadpool(library.ingest, name, bytes(raw))}
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.delete("/api/library/{key}")
def delete_document(key: int):
    library.remove(key)
    return {"ok": True}


@app.post("/api/search")
def search(item: Entry):
    return library.search(item.text)


WEB = Path(__file__).resolve().parent / "web"
LANDING = WEB.parent / "landing" / "public" / "landing-pages"
SCENE = (
    (LANDING / "kibori.html")
    .read_text(encoding="utf-8")
    .replace(
        "https://unpkg.com/three@0.169.0/build/three.module.min.js",
        "/three.module.min.js",
    )
    # Customize the served launch screen while preserving the ThreeUI export.
    .replace("Kindling", "Loading")
    .replace("Still kindling", "Loading")
    .replace("Loading the workshop", "Loading Fabson")
    .replace("KIBORI — back", "Fabson — back")
    .replace(">KIBORI<i", ">Fabson<i")
    .replace('class="lk-word">KIBORI', 'class="lk-word">FABSON')
    .replace(
        "</head>", "<style>" + (WEB / "launch.css").read_text() + "</style></head>"
    )
    .replace(
        '<div class="kindle-label"',
        '<div class="launch-name">FABSON</div><div class="kindle-label"',
    )
    .replace("${EDGE}", "${EDGE}\n" + (WEB / "launch.glsl").read_text(), 1)
    .replace(
        "if(length(p)/maxR-Tv>0.25){ gl_FragColor=vec4(0.0,0.0,0.0,1.0);",
        "vec3 fire=launchFire(uv,uTime)*(1.-smoothstep(.335,.36,uProg));"
        "if(length(p)/maxR-Tv>0.25){ gl_FragColor=vec4(srgb(aces(fire)),1.0);",
        1,
    )
    .replace("srgb(aces(col))", "srgb(aces(col+fire))", 1)
    .replace("</body>", '<script src="/kibori-form.js"></script></body>')
)


@app.get("/workspace", include_in_schema=False)
def dashboard():
    return FileResponse(WEB / "workspace.html")


@app.get("/landing-pages/kibori.html", include_in_schema=False)
def kibori():
    # Keep the authored inline shaders and blob worker in an opaque origin,
    # including when the document is opened outside the React iframe.
    return HTMLResponse(
        SCENE,
        headers={
            "Content-Security-Policy": (
                "sandbox allow-scripts; default-src 'none'; frame-ancestors 'self'; "
                "script-src 'self' 'unsafe-inline' 'unsafe-eval'; worker-src blob:; "
                "style-src 'unsafe-inline'; img-src 'self' blob: data:; font-src 'self'"
            )
        },
    )


app.mount(
    "/landing-pages/kibori-assets", StaticFiles(directory=LANDING / "kibori-assets")
)
app.mount("/", StaticFiles(directory=WEB, html=True))
