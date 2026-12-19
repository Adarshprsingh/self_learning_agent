"""Local document ingestion and reciprocal rank fusion."""

import hashlib
import re
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from .workspace import database

MAX_BYTES = 5 * 1024 * 1024


def extract(name, raw):
    if len(raw) > MAX_BYTES:
        raise ValueError("Maximum upload size is 5 MiB.")
    suffix = Path(name).suffix.lower()
    if suffix not in {".txt", ".md", ".pdf", ".docx", ".html", ".htm"}:
        raise ValueError("Choose TXT, Markdown, PDF, DOCX or saved HTML.")
    try:
        if suffix == ".pdf":
            from pypdf import PdfReader

            reader = PdfReader(BytesIO(raw))
            if reader.is_encrypted or len(reader.pages) > 150:
                raise ValueError
            pages = [page.extract_text() or "" for page in reader.pages]
        elif suffix == ".docx":
            from docx import Document

            with ZipFile(BytesIO(raw)) as archive:
                if sum(f.file_size for f in archive.infolist()) > 20 * 1024 * 1024:
                    raise ValueError
            doc = Document(BytesIO(raw))
            parts = [p.text for p in doc.paragraphs]
            parts.extend(
                c.text for t in doc.tables for row in t.rows for c in row.cells
            )
            pages = ["\n".join(parts)]
        elif suffix in {".htm", ".html"}:
            from bs4 import BeautifulSoup

            soup = BeautifulSoup(raw, "html.parser")
            for node in soup(["script", "style", "noscript", "nav"]):
                node.decompose()
            pages = [soup.get_text(" ", strip=True)]
        else:
            pages = [raw.decode("utf-8-sig")]
    except Exception as exc:
        raise ValueError(
            "Cannot read file. Use valid UTF-8 text, DOCX, HTML or an unlocked PDF up to 150 pages."
        ) from exc
    if sum(map(len, pages)) > 500_000:
        raise ValueError("Split this document into files under 500,000 characters.")
    chunks = []
    for page, text in enumerate(pages, 1):
        words = text.replace("\x00", " ").split()
        for i in range(0, len(words), 140):
            passage = " ".join(words[i : i + 165])
            if re.search(r"\w", passage):
                chunks.append((page if suffix == ".pdf" else 0, passage))
            if i + 165 >= len(words):
                break
    if not chunks:
        raise ValueError("No searchable text found. Scanned PDFs need OCR first.")
    return chunks


def init(db):
    db.execute(
        "CREATE TABLE IF NOT EXISTS documents(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, digest TEXT UNIQUE, parts INTEGER)"
    )
    db.execute(
        "CREATE VIRTUAL TABLE IF NOT EXISTS passages USING fts5(doc UNINDEXED, page UNINDEXED, part UNINDEXED, body)"
    )


def catalog():
    with database() as db:
        init(db)
        return [
            dict(r)
            for r in db.execute("SELECT id,name,parts FROM documents ORDER BY id DESC")
        ]


def ingest(name, raw):
    chunks = extract(name, raw)
    digest = hashlib.sha256(raw).hexdigest()
    with database() as db:
        init(db)
        cur = db.execute(
            "INSERT OR IGNORE INTO documents(name,digest,parts) VALUES(?,?,?)",
            (name, digest, len(chunks)),
        )
        if not cur.rowcount:
            raise ValueError("This file is already in the library.")
        key = cur.lastrowid
        db.executemany(
            "INSERT INTO passages(doc,page,part,body) VALUES(?,?,?,?)",
            [(key, page, i, body) for i, (page, body) in enumerate(chunks, 1)],
        )
    vectors.cache_clear()
    return key


def remove(key):
    with database() as db:
        init(db)
        db.execute("DELETE FROM passages WHERE doc=?", (key,))
        db.execute("DELETE FROM documents WHERE id=?", (key,))
    vectors.cache_clear()


@lru_cache(maxsize=1)
def vectors(passages):
    from sklearn.decomposition import TruncatedSVD
    from sklearn.feature_extraction.text import TfidfVectorizer

    vectorizer = TfidfVectorizer(
        analyzer="char_wb", ngram_range=(3, 5), max_features=24000, sublinear_tf=True
    )
    matrix = vectorizer.fit_transform(passages)
    projection = None
    if min(matrix.shape) >= 12:
        projection = TruncatedSVD(
            n_components=min(64, min(matrix.shape) // 2), random_state=42
        )
        matrix = projection.fit_transform(matrix)
    return vectorizer, projection, matrix


def search(query, limit=5):
    from sklearn.metrics.pairwise import cosine_similarity

    terms = list(dict.fromkeys(re.findall(r"\w+", query.lower())))[:24]
    if not terms:
        return []
    match = " OR ".join(f'"{term}"' for term in terms)
    with database() as db:
        init(db)
        db.execute("BEGIN")
        rows = db.execute("""SELECT p.rowid AS key,d.name,p.page,p.part,p.body FROM passages p
                          JOIN documents d ON d.id=p.doc ORDER BY p.rowid""").fetchall()
        if not rows:
            return []
        lexical = [
            r[0]
            for r in db.execute(
                "SELECT rowid FROM passages WHERE passages MATCH ? ORDER BY rank LIMIT 30",
                (match,),
            )
        ]
    vectorizer, projection, matrix = vectors(tuple(r["body"] for r in rows))
    q = vectorizer.transform([query[:500]])
    scores = cosine_similarity(projection.transform(q) if projection else q, matrix)[0]
    dense = [rows[i]["key"] for i in scores.argsort()[::-1][:30] if scores[i] >= 0.15]
    fused = {}
    for ranking in (lexical, dense):
        for rank, key in enumerate(ranking, 1):
            fused[key] = fused.get(key, 0) + 1 / (60 + rank)
    by_key = {row["key"]: row for row in rows}
    return [dict(by_key[k]) for k in sorted(fused, key=fused.get, reverse=True)[:limit]]


def search_documents(query: str) -> str:
    """Return cited excerpts from the user's uploaded documents."""
    excerpts = []
    for hit in search(query, 3):
        page = f", p. {hit['page']}" if hit["page"] else ""
        excerpts.append(f"[{hit['name']}{page}, §{hit['part']}] {hit['body'][:1100]}")
    return "\n\n".join(excerpts) or "No matching passages."
