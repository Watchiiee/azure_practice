import os
from openai import AzureOpenAI
from dotenv import load_dotenv

# .env 불러오기
load_dotenv()

# 환경 변수 가져오기
endpoint = os.getenv("AZURE_OAI_ENDPOINT")
subscription_key = os.getenv("AZURE_OAI_KEY")
deployment = os.getenv("AZURE_OAI_DEPLOYMENT")
api_version = os.getenv("AZURE_OAI_API_VERSION")


# endpoint = "https://20213-mfuhqja4-northcentralus.cognitiveservices.azure.com/"
# model_name = "gpt-4o"
# deployment = "gpt-4o"

# subscription_key = "<your-api-key>"
# api_version = "2024-12-01-preview"

client = AzureOpenAI(
    api_version=api_version,
    azure_endpoint=endpoint,
    api_key=subscription_key,
)

response = client.chat.completions.create(
    messages=[
        {
            "role": "system",
            "content": "너는 관광 안내자야. 사용자가 여행지에 대해 물어보면 관광지를 추천해줘. 답변은 질문에 맞는 답변 짧게 하고 부연 설명은 하지마.",
        },
        {
            "role": "user",
            "content": "부산에 가면 꼭 먹어봐야  하는 음식이 뭐야?",
        }
    ],
    max_tokens=4096,
    temperature=1.0,
    top_p=1.0,
    model=deployment
)

print(response.choices[0].message.content)