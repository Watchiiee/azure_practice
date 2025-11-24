# app.py
import os
import logging
import uuid
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import List
from werkzeug.utils import secure_filename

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


def generate_pdf_summary(docs, chat_model):
    """PDF 문서들을 요약하여 정리된 정보를 생성합니다."""
    if not docs:
        return "요약할 문서가 없습니다."
    
    # 문서 내용을 하나로 합치기
    combined_content = "\n\n".join([doc.page_content for doc in docs[:10]])  # 처음 10개 청크만 사용
    
    summary_prompt = f"""
다음 PDF 문서들을 분석하여 한국어로 요약해주세요:

{combined_content}

다음 형식으로 정리해주세요:
1. 문서 개요
2. 주요 내용
3. 핵심 키워드
4. 중요 포인트

요약은 간결하고 명확하게 작성해주세요.
"""
    
    try:
        response = chat_model([
            SystemMessage(content="당신은 문서 요약 전문가입니다. 주어진 문서를 정확하고 간결하게 요약해주세요."),
            HumanMessage(content=summary_prompt),
        ])
        return response.content
    except Exception as e:
        logger.error(f"요약 생성 중 오류: {e}")
        return "요약 생성 중 오류가 발생했습니다."


def generate_email_html(query, answer, sources, pdf_summary=None):
    """이메일용 HTML 템플릿을 생성합니다."""
    sources_html = ""
    if sources:
        sources_list = "".join([f"<li style='margin:8px 0;font-size:14px;color:#666;'>{source}</li>" for source in sources])
        sources_html = f"""
        <div style="background:#f8f9fa;padding:15px;border-radius:8px;margin:20px 0;">
            <h3 style="margin:0 0 10px 0;font-size:16px;color:#333;">📚 참고 자료</h3>
            <ul style="margin:0;padding-left:20px;">{sources_list}</ul>
        </div>
        """
    
    summary_html = ""
    if pdf_summary:
        summary_html = f"""
        <div style="background:#e8f4fd;padding:20px;border-radius:8px;margin:20px 0;border-left:4px solid #20b2aa;">
            <h3 style="margin:0 0 15px 0;font-size:18px;color:#20b2aa;">📋 PDF 문서 요약</h3>
            <div style="font-size:14px;line-height:1.6;color:#333;white-space:pre-line;">{pdf_summary}</div>
        </div>
        """
    
    html = f"""
    <div style="font-family:Arial,sans-serif;color:#333;padding:20px;max-width:600px;margin:auto;background:#ffffff;">
        <div style="text-align:center;margin-bottom:30px;padding:20px;background:linear-gradient(135deg, #20b2aa, #17a2b8);border-radius:12px;">
            <h1 style="margin:0;font-size:28px;color:#ffffff;font-weight:bold;">PDF 분석 AI 시스템</h1>
            <p style="margin:8px 0 0 0;font-size:16px;color:rgba(255,255,255,0.9);">Azure AI 기반 지능형 문서 분석</p>
        </div>
        
        <div style="background:#f8f9fa;padding:20px;border-radius:8px;margin:20px 0;">
            <h2 style="margin:0 0 15px 0;font-size:18px;color:#333;">❓ 질문</h2>
            <p style="margin:0;font-size:16px;color:#333;font-weight:500;">{query}</p>
        </div>
        
        <div style="background:#ffffff;padding:20px;border-radius:8px;margin:20px 0;border:1px solid #e0e0e0;">
            <h2 style="margin:0 0 15px 0;font-size:18px;color:#333;">🤖 AI 답변</h2>
            <div style="font-size:15px;line-height:1.6;color:#333;white-space:pre-line;">{answer}</div>
        </div>
        
        {sources_html}
        {summary_html}
        
        <div style="background:#fff3cd;padding:15px;border-radius:8px;margin:20px 0;border-left:4px solid #ffc107;">
            <p style="margin:0;font-size:14px;color:#856404;">
                💡 <strong>팁:</strong> 추가 질문이 있으시면 언제든지 웹사이트에서 문의해주세요.
            </p>
        </div>
        
        <hr style="border:none;border-top:1px solid #eee;margin:30px 0;"/>
        
        <div style="text-align:center;font-size:12px;color:#aaa;">
            <p style="margin:0;">PDF 분석 AI 시스템 | Azure AI 기반</p>
            <p style="margin:5px 0 0 0;">이 이메일은 자동으로 생성되었습니다.</p>
        </div>
    </div>
    """
    return html

def send_email(to_email, subject, query, answer, sources=None, pdf_summary=None):
    """이메일을 전송합니다."""
    try:
        # 환경 변수에서 이메일 설정 가져오기
        smtp_server = os.getenv("SMTP_SERVER", "smtp.gmail.com")
        smtp_port = int(os.getenv("SMTP_PORT", "587"))
        smtp_username = os.getenv("SMTP_USERNAME")
        smtp_password = os.getenv("SMTP_PASSWORD")
        
        if not smtp_username or not smtp_password:
            logger.error("이메일 설정이 없습니다. SMTP_USERNAME과 SMTP_PASSWORD를 설정해주세요.")
            return False
        
        # 이메일 메시지 생성
        msg = MIMEMultipart('alternative')
        msg['From'] = smtp_username
        msg['To'] = to_email
        msg['Subject'] = subject
        
        # HTML 본문 생성
        html_content = generate_email_html(query, answer, sources or [], pdf_summary)
        
        # HTML과 텍스트 버전 모두 첨부
        text_content = f"""
PDF 분석 AI 시스템

질문: {query}

답변: {answer}

참고 자료:
{chr(10).join(sources) if sources else "참고 자료 없음"}

PDF 문서 요약:
{pdf_summary if pdf_summary else "요약 없음"}

추가 질문이 있으시면 언제든지 문의해주세요.

감사합니다.
PDF 분석 AI 시스템
"""
        
        part1 = MIMEText(text_content, 'plain', 'utf-8')
        part2 = MIMEText(html_content, 'html', 'utf-8')
        
        msg.attach(part1)
        msg.attach(part2)
        
        # SMTP 서버 연결 및 이메일 전송
        server = smtplib.SMTP(smtp_server, smtp_port)
        server.starttls()
        server.login(smtp_username, smtp_password)
        text = msg.as_string()
        server.sendmail(smtp_username, to_email, text)
        server.quit()
        
        logger.info(f"이메일 전송 완료: {to_email}")
        return True
        
    except Exception as e:
        logger.error(f"이메일 전송 실패: {e}")
        return False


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
# 초기에는 PDF가 없으므로 RAG 컴포넌트를 None으로 초기화
# PDF 업로드 시 동적으로 생성됨
docs = []
vs = None
qa_chain = None
logger.info("RAG components initialized as None - will be created when PDFs are uploaded")


# ─────────────────────────────────────────────────────────────────────────────
# Flask App
# ─────────────────────────────────────────────────────────────────────────────
app = Flask(__name__, static_folder="static", template_folder="templates")

# 파일 업로드 설정
UPLOAD_FOLDER = 'uploads'
ALLOWED_EXTENSIONS = {'pdf'}
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 50 * 1024 * 1024  # 50MB 제한

# 업로드 폴더 생성
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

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

@app.route("/api/upload", methods=["POST"])
def upload_pdf():
    """PDF 파일들을 업로드하고 처리합니다."""
    try:
        logger.info("PDF upload request received")
        logger.info(f"Request files: {list(request.files.keys())}")
        
        if 'files' not in request.files:
            logger.warning("No 'files' key in request.files")
            return jsonify(error="파일이 선택되지 않았습니다."), 400
        
        files = request.files.getlist('files')
        logger.info(f"Number of files received: {len(files)}")
        
        if not files or all(file.filename == '' for file in files):
            logger.warning("No files or all files have empty filenames")
            return jsonify(error="파일이 선택되지 않았습니다."), 400
        
        uploaded_files = []
        all_docs = []
        
        for i, file in enumerate(files):
            logger.info(f"Processing file {i+1}: {file.filename}, type: {file.content_type}")
            
            if file and allowed_file(file.filename):
                logger.info(f"File {file.filename} is allowed")
                # 고유한 파일명 생성
                filename = secure_filename(file.filename)
                unique_filename = f"{uuid.uuid4()}_{filename}"
                file_path = os.path.join(app.config['UPLOAD_FOLDER'], unique_filename)
                logger.info(f"Saving file to: {file_path}")
                file.save(file_path)
                uploaded_files.append(file_path)
                
                # PDF 로드 및 분할
                try:
                    logger.info(f"Loading and splitting PDF: {file_path}")
                    docs = load_and_split_pdf(file_path)
                    all_docs.extend(docs)
                    logger.info(f"PDF 처리 완료: {filename} ({len(docs)} 청크)")
                except Exception as e:
                    logger.error(f"PDF 처리 실패 {filename}: {e}")
                    continue
            else:
                logger.warning(f"File {file.filename} is not allowed or empty")
        
        if not all_docs:
            return jsonify(error="처리 가능한 PDF 파일이 없습니다."), 400
        
        # FAISS 인덱스 재구성
        global vs, qa_chain
        try:
            vs = build_faiss_index(all_docs, embeddings)
            qa_chain = create_qa_chain(vs, chat_model)
            
            # PDF 요약 생성
            summary = generate_pdf_summary(all_docs, chat_model)
            
            return jsonify({
                "message": f"{len(uploaded_files)}개 파일이 성공적으로 업로드되었습니다.",
                "summary": summary,
                "files_processed": len(uploaded_files),
                "chunks_created": len(all_docs)
            })
            
        except Exception as e:
            logger.error(f"인덱스 생성 실패: {e}")
            return jsonify(error="PDF 처리 중 오류가 발생했습니다."), 500
            
    except Exception as e:
        logger.exception("PDF 업로드 중 오류")
        return jsonify(error="파일 업로드 중 오류가 발생했습니다."), 500


@app.route("/api/send-email", methods=["POST"])
def send_email_api():
    """이메일을 전송합니다."""
    try:
        data = request.get_json(force=True) or {}
        email = data.get("email", "").strip()
        query = data.get("query", "").strip()
        
        if not email:
            return jsonify(error="이메일 주소를 입력해주세요."), 400
        
        if not query:
            return jsonify(error="질문을 입력해주세요."), 400
        
        # 질문에 대한 답변 생성
        if qa_chain is None:
            resp = chat_model([
                SystemMessage(content="You are a helpful assistant that replies in Korean."),
                HumanMessage(content=query),
            ])
            answer = resp.content
            sources = []
            pdf_summary = None
        else:
            rag = qa_chain({"query": query})
            answer = rag["result"]
            hits = rag.get("source_documents") or []
            
            sources = []
            for d in hits:
                page = d.metadata.get("page", "?")
                snippet = (d.page_content or "")[:160].replace("\n", " ")
                sources.append(f"page {page}: {snippet}…")
            
            # PDF 요약 생성 (기존 문서가 있는 경우)
            try:
                # 현재 로드된 문서들로 요약 생성
                if hasattr(qa_chain, 'retriever') and hasattr(qa_chain.retriever, 'vectorstore'):
                    docs = qa_chain.retriever.vectorstore.similarity_search("", k=10)
                    pdf_summary = generate_pdf_summary(docs, chat_model)
                else:
                    pdf_summary = None
            except Exception as e:
                logger.error(f"PDF 요약 생성 실패: {e}")
                pdf_summary = None
        
        # 이메일 전송
        subject = f"📄 PDF 분석 결과 - {query[:50]}..."
        
        success = send_email(email, subject, query, answer, sources, pdf_summary)
        
        if success:
            return jsonify({"message": "이메일이 성공적으로 전송되었습니다."})
        else:
            return jsonify(error="이메일 전송에 실패했습니다."), 500
            
    except Exception as e:
        logger.exception("이메일 전송 중 오류")
        return jsonify(error="이메일 전송 중 오류가 발생했습니다."), 500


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
    app.run(host="0.0.0.0", port=5001, debug=True)
