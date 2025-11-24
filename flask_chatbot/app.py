import os
from flask import Flask, request, render_template, session, jsonify
from openai import AzureOpenAI
from dotenv import load_dotenv

load_dotenv()

# ===== Azure OpenAI 클라이언트 =====
client = AzureOpenAI(
    api_version=os.getenv("AZURE_OAI_API_VERSION"),
    azure_endpoint=os.getenv("AZURE_OAI_ENDPOINT"),
    api_key=os.getenv("AZURE_OAI_KEY"),
)
DEPLOYMENT = os.getenv("AZURE_OAI_DEPLOYMENT")

# ===== Flask 앱 =====
app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "dev-secret")  # 세션 암호화

SYSTEM_PROMPT = "너는 관광 안내자이자 친절한 도우미야. 한국어로 간결하고 명확하게 답해줘."

def get_history():
    """세션에 저장된 대화 기록을 가져옴."""
    if "conversation" not in session:
        session["conversation"] = [{"role": "system", "content": SYSTEM_PROMPT}]
    return session["conversation"]

def trim_history(history, max_turns=10):
    """
    히스토리 길이가 너무 길어지지 않도록 최근 n턴만 유지 (system 포함).
    user/assistant 페어 기준으로 약 max_turns만 유지.
    """
    sys = history[0:1]
    rest = history[1:]
    # 메시지 수가 많아지면 최근만 유지
    if len(rest) > max_turns * 2:
        rest = rest[-max_turns * 2 :]
    return sys + rest

@app.route("/")
def index():
    # 첫 페이지 접속 시 히스토리 초기화(원하면 유지하도록 바꿔도 됩니다)
    get_history()
    return render_template("index.html")

@app.route("/chat", methods=["POST"])
def chat():
    data = request.get_json(force=True)
    user_msg = (data.get("message") or "").strip()
    if not user_msg:
        return jsonify({"ok": False, "error": "빈 메시지입니다."}), 400

    history = get_history()
    history.append({"role": "user", "content": user_msg})
    session["conversation"] = trim_history(history)

    try:
        resp = client.chat.completions.create(
            model=DEPLOYMENT,
            messages=session["conversation"],
            temperature=0.7,
            top_p=1.0,
            max_tokens=800,
        )
        assistant_reply = resp.choices[0].message.content
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500

    # 히스토리에 어시스턴트 답변 추가
    session["conversation"].append({"role": "assistant", "content": assistant_reply})
    session.modified = True

    return jsonify({"ok": True, "reply": assistant_reply})

@app.route("/reset", methods=["POST"])
def reset():
    session.pop("conversation", None)
    get_history()  # 시스템 프롬프트로 재초기화
    return jsonify({"ok": True})

if __name__ == "__main__":
    # 개발용 서버 실행
    app.run(host="0.0.0.0", port=5000, debug=True)

