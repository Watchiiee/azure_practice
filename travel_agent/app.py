# app.py
import os
import logging
from typing import List

from flask import Flask, request, jsonify, render_template
from dotenv import load_dotenv

# LangChain / VectorStore
from langchain_community.document_loaders import PyPDFLoader
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_community.vectorstores import FAISS
from langchain.chains import RetrievalQA
from langchain.schema import SystemMessage, HumanMessage

# Providers
from azure.core.credentials import AzureKeyCredential
from langchain_azure_ai.embeddings import AzureAIEmbeddingsModel
from langchain_azure_ai.chat_models import AzureAIChatCompletionsModel
from langchain_openai import AzureOpenAIEmbeddings, AzureChatOpenAI


# ─────────────────────────────────────────────────────────────────────────────
# Env & Logging
# ─────────────────────────────────────────────────────────────────────────────
load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)
logger = logging.getLogger("rag_app")


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────
def load_and_split_pdf(pdf_path: str, chunk_size: int = 1000, chunk_overlap: int = 200):
    """Load a PDF and split it into chunks."""
    if not os.path.exists(pdf_path):
        raise FileNotFoundError(f"PDF not found: {pdf_path}")
    logger.info(f"Loading PDF: {pdf_path}")
    loader = PyPDFLoader(pdf_path)
    pages = loader.load()
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size, chunk_overlap=chunk_overlap
    )
    docs = splitter.split_documents(pages)
    logger.info(f"Split into {len(docs)} chunks")
    return docs


def build_faiss_index(docs, embed_model, index_path: str = "faiss_index"):
    """Build a FAISS index using the provided embedding model."""
    if os.path.isdir(index_path):
        import shutil
        shutil.rmtree(index_path)
        logger.info("Removed existing FAISS index")
    vs = FAISS.from_documents(docs, embed_model)
    vs.save_local(index_path)
    logger.info("FAISS index built and saved")
    return vs


def create_qa_chain(vs, chat_model, k: int = 2):
    """Create a RetrievalQA chain."""
    retriever = vs.as_retriever(search_kwargs={"k": k})
    chain = RetrievalQA.from_chain_type(
        llm=chat_model,
        chain_type="stuff",
        retriever=retriever,
        return_source_documents=True,
    )
    return chain


# ─────────────────────────────────────────────────────────────────────────────
# Provider split (Azure AI Inference vs Azure OpenAI)
# ─────────────────────────────────────────────────────────────────────────────
PROVIDER = (os.getenv("PROVIDER") or "inference").strip().lower()
TEMPERATURE = float(os.getenv("CHAT_TEMPERATURE", 0.3))

def _assert_inference_domain(endpoint: str):
    if "inference.azure.com" not in (endpoint or ""):
        raise RuntimeError(
            f"[Config Error] Inference endpoint must contain 'inference.azure.com'. Got: {endpoint}"
        )

if PROVIDER == "inference":
    # Azure AI Inference (프로젝트/허브 인퍼런스 엔드포인트)
    INFER_ENDPOINT = os.getenv("AZURE_INFERENCE_ENDPOINT")
    INFER_KEY = os.getenv("AZURE_INFERENCE_KEY")
    _assert_inference_domain(INFER_ENDPOINT)  # inference 모드에서만 검사

    if not INFER_ENDPOINT or not INFER_KEY:
        raise RuntimeError("AZURE_INFERENCE_ENDPOINT / AZURE_INFERENCE_KEY must be set")

    cred = AzureKeyCredential(INFER_KEY)

    embeddings_model_name = os.getenv("AZURE_EMBED_MODEL", "text-embedding-3-small")
    chat_model_name = os.getenv("AZURE_CHAT_MODEL", "gpt-4o")

    embeddings = AzureAIEmbeddingsModel(
        endpoint=INFER_ENDPOINT,
        credential=cred,
        model=embeddings_model_name,
    )
    chat_model = AzureAIChatCompletionsModel(
        endpoint=INFER_ENDPOINT,
        credential=cred,
        model=chat_model_name,
        temperature=TEMPERATURE,
    )

elif PROVIDER == "aoai":
    # Azure OpenAI (리소스 배포 이름 사용)
    AOAI_ENDPOINT = os.getenv("AZURE_OPENAI_ENDPOINT")
    AOAI_KEY = os.getenv("AZURE_OPENAI_KEY")
    AOAI_API_VER = os.getenv("AZURE_OPENAI_API_VERSION", "2024-08-01-preview")

    if "openai.azure.com" not in (AOAI_ENDPOINT or ""):
        raise RuntimeError(
            f"[Config Error] AOAI endpoint must contain 'openai.azure.com'. Got: {AOAI_ENDPOINT}"
        )
    if not AOAI_ENDPOINT or not AOAI_KEY:
        raise RuntimeError("AZURE_OPENAI_ENDPOINT / AZURE_OPENAI_KEY must be set")

    CHAT_DEPLOY = os.getenv("AZURE_CHAT_DEPLOYMENT")
    EMBED_DEPLOY = os.getenv("AZURE_EMBED_DEPLOYMENT")
    if not CHAT_DEPLOY or not EMBED_DEPLOY:
        raise RuntimeError(
            "AZURE_CHAT_DEPLOYMENT / AZURE_EMBED_DEPLOYMENT must be set to your DEPLOYMENT NAMES."
        )

    embeddings = AzureOpenAIEmbeddings(
        azure_endpoint=AOAI_ENDPOINT,
        api_key=AOAI_KEY,
        api_version=AOAI_API_VER,
        azure_deployment=EMBED_DEPLOY,  # 배포 이름
    )
    chat_model = AzureChatOpenAI(
        azure_endpoint=AOAI_ENDPOINT,
        api_key=AOAI_KEY,
        api_version=AOAI_API_VER,
        azure_deployment=CHAT_DEPLOY,  # 배포 이름
        temperature=TEMPERATURE,
    )

else:
    raise RuntimeError("PROVIDER must be 'inference' or 'aoai'")


# ─────────────────────────────────────────────────────────────────────────────
# Build RAG artifacts (PDF → chunks → FAISS → RetrievalQA)
# ─────────────────────────────────────────────────────────────────────────────
PDF_PATH = os.getenv("PDF_FILE_PATH", "Build.pdf")
try:
    docs = load_and_split_pdf(PDF_PATH)
    vs = build_faiss_index(docs, embeddings)
    qa_chain = create_qa_chain(vs, chat_model)
except Exception:
    logger.exception("Failed to initialize RAG components")
    # 초기화 실패 시에도 서버는 구동되도록 하고 /api/chat에서 폴백
    docs = []
    vs = None
    qa_chain = None


# ─────────────────────────────────────────────────────────────────────────────
# Flask App
# ─────────────────────────────────────────────────────────────────────────────
app = Flask(__name__, static_folder="static", template_folder="templates")

# 정적 파일 캐시 무효화용 버전 파라미터 (선택)
@app.context_processor
def inject_static_version():
    return {"STATIC_VERSION": os.getenv("STATIC_VERSION", "1")}

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/api/health")
def health():
    ok = qa_chain is not None
    return jsonify(status="ok" if ok else "degraded", provider=PROVIDER)

@app.route("/api/reset", methods=["POST"])
def reset():
    """대화 초기화 버튼용(서버 상태를 따로 들고 있지 않으므로 OK만 반환)."""
    return jsonify(ok=True)

@app.route("/api/chat", methods=["POST"])
def chat():
    try:
        data = request.get_json(force=True) or {}
        query = (data.get("query") or "").strip()

        if not query:
            # 빈 질의는 짧게 LLM만 사용
            resp = chat_model([
                SystemMessage(content="You are a helpful assistant that replies briefly in Korean."),
                HumanMessage(content="인사해줘."),
            ])
            return jsonify(answer=resp.content, sources=[])

        # RAG 초기화 실패 시 LLM 직접 호출로 폴백
        if qa_chain is None:
            resp = chat_model([
                SystemMessage(content="You are a helpful assistant that replies in Korean."),
                HumanMessage(content=query),
            ])
            return jsonify(answer=resp.content, sources=[])

        # 정상 RAG 경로
        rag = qa_chain({"query": query})
        answer: str = rag["result"]
        hits: List = rag.get("source_documents") or []

        sources = []
        for d in hits:
            page = d.metadata.get("page", "?")
            snippet = (d.page_content or "")[:160].replace("\n", " ")
            sources.append(f"page {page}: {snippet}…")

        return jsonify(answer=answer, sources=sources)

    except Exception:
        logger.exception("Error in /api/chat")
        return jsonify(error="Internal server error"), 500


if __name__ == "__main__":
    logger.info("Starting Flask on http://0.0.0.0:5000  (provider=%s)", PROVIDER)
    app.run(host="0.0.0.0", port=5000, debug=True)
