# app.py
import os
from pathlib import Path
from dotenv import load_dotenv

from flask import Flask, request, jsonify, session, render_template
from azure.identity import DefaultAzureCredential
from azure.ai.agents import AgentsClient
from azure.ai.agents.models import FunctionTool, ToolSet, ListSortOrder, MessageRole

from user_functions import user_functions

load_dotenv()
PROJECT_ENDPOINT = os.getenv("PROJECT_ENDPOINT")
MODEL_DEPLOYMENT_NAME = os.getenv("MODEL_DEPLOYMENT_NAME")
SECRET_KEY = os.getenv("FLASK_SECRET_KEY", "change-me")

app = Flask(__name__)
app.secret_key = SECRET_KEY

agent_client = AgentsClient(
    endpoint=PROJECT_ENDPOINT,
    credential=DefaultAzureCredential(
        exclude_environment_credential=True,
        exclude_managed_identity_credential=True
    )
)

functions = FunctionTool(user_functions)
toolset = ToolSet()
toolset.add(functions)
agent_client.enable_auto_function_calls(toolset)

agent = agent_client.create_agent(
    model=MODEL_DEPLOYMENT_NAME,
    name="support-agent",
    instructions=(
        "기술 장애 접수 담당자입니다.\n"
        "사용자에게 기술적인 문제가 발생하면 사용자의 이메일 주소와 문제에 대한 설명을 받게 됩니다.\n"
        "그런 다음, 제공된 기능을 사용하여 해당 값을 사용하여 접수증을 제출합니다.\n"
        "파일이 저장된 경우 사용자에게 파일 이름을 알려줍니다."
    ),
    toolset=toolset
)


def get_or_create_thread_id():
    tid = session.get("thread_id")
    if not tid:
        thread = agent_client.threads.create()
        tid = thread.id
        session["thread_id"] = tid
    return tid


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/chat", methods=["POST"])
def api_chat():
    data = request.get_json(silent=True) or {}
    content = (data.get("content") or "").strip()
    if not content:
        return jsonify({"error": "content is required"}), 400

    thread_id = get_or_create_thread_id()
    agent_client.messages.create(thread_id=thread_id, role="user", content=content)
    run = agent_client.runs.create_and_process(thread_id=thread_id, agent_id=agent.id)

    if run.status == "failed":
        return jsonify({"error": f"실행 실패: {run.last_error}"}), 500

    last_msg = agent_client.messages.get_last_message_text_by_role(
        thread_id=thread_id, role=MessageRole.AGENT
    )
    reply = last_msg.text.value if last_msg else ""
    return jsonify({"reply": reply})


@app.route("/api/history")
def api_history():
    thread_id = get_or_create_thread_id()
    items = []
    messages = agent_client.messages.list(thread_id=thread_id, order=ListSortOrder.ASCENDING)
    for m in messages:
        if m.text_messages:
            items.append({"role": m.role, "text": m.text_messages[-1].text.value})
    return jsonify({"messages": items})


if __name__ == "__main__":
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", 5000)), debug=True)
