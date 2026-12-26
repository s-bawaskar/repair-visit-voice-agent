from functools import lru_cache

from langchain_google_genai import GoogleGenerativeAIEmbeddings

from src import db, llm
from src.config import DATA, EMBED_DIM, env


@lru_cache
def _embedder():
    return GoogleGenerativeAIEmbeddings(model=env("EMBED_MODEL", "gemini-embedding-001"), google_api_key=env("GOOGLE_API_KEY"), output_dimensionality=EMBED_DIM)


def index():
    facts = [f.strip() for f in (DATA / "faq.md").read_text("utf-8").split("\n\n")]
    for fact, vector in zip(facts, _embedder().embed_documents(facts), strict=True):
        db.query("INSERT INTO faq VALUES (%s, %s::vector) ON CONFLICT (content) DO UPDATE SET embedding = EXCLUDED.embedding", (fact, str(vector)))


def search(question, k=3):
    vector = str(_embedder().embed_query(question))
    return [r["content"] for r in db.query("SELECT content FROM faq ORDER BY embedding <=> %s::vector LIMIT %s", (vector, k))]


def answer(question, lang):
    return llm.answer(question, "\n".join(search(question)), lang)
