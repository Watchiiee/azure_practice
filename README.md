# Azure Practice Projects

이 레포지토리는 Azure, OpenAI, LangChain, Flask 등을 활용한 여러 실습 프로젝트를 모아둔 저장소입니다.
각 폴더는 독립된 프로젝트로 구성되어 있으며, 목적 및 사용 기술이 서로 다릅니다.

---

## 📁 프로젝트 구조

agent_client_api/
agent_custom_function_tool/
Azure_Rag/
flask_chatbot/
flask_web_chatbot/
LangChain/
openai/
project/
travel_agent/

---

## 📦 각 프로젝트 설명

### agent_client_api/
Azure 또는 OpenAI 기반 에이전트 클라이언트를 구축한 연습 프로젝트.

---

### agent_custom_function_tool/
커스텀 함수(Function Calling) 연동 실습.
OpenAI 또는 Azure OpenAI 모델을 이용해 함수를 호출하도록 설계.

---

### Azure_Rag/
Azure Cognitive Search + Azure OpenAI 조합으로  
RAG(Retrieval-Augmented Generation) 시스템 구현.

---

### flask_chatbot/
Flask 기반의 간단한 웹 챗봇.

---

### flask_web_chatbot/
웹 UI가 포함된 Flask 기반 챗봇 앱.

---

### LangChain/
LangChain 프레임워크 기반의 실험 코드 모음.

---

### openai/
OpenAI API 테스트 코드.
Embedding, ChatCompletion, Function Calling 포함.

---

### project/
각종 템플릿, 실습 가이드, 테스트 코드 포함.

---

### travel_agent/
여행 계획 추천 에이전트 프로젝트.

---

## ⚙️ 환경 변수 설정 (.env)

```
OPENAI_API_KEY=your_key
AZURE_OPENAI_API_KEY=your_key
AZURE_OPENAI_ENDPOINT=your_endpoint
AZURE_SEARCH_KEY=your_search_key
AZURE_SEARCH_ENDPOINT=your_search_endpoint
```

⚠️ `.env` 파일은 절대 GitHub에 올리지 마세요.

---

## 🚫 제외된 파일들

- `.env`
- `my-env/`
- `__pycache__/`
- `.DS_Store`

---

## ▶️ 실행 방법

```
pip install -r requirements.txt
python app.py
```

프로젝트에 따라 명령어는 다를 수 있습니다.
