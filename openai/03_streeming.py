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

client = AzureOpenAI(
    api_version=api_version,
    azure_endpoint=endpoint,
    api_key=subscription_key,
)

response = client.chat.completions.create(
    stream=True,
    messages=[
        {
            "role": "system",
            "content": "너는 관광 안내자야.",
        },
        {
            "role": "user",
            "content": "부산에 가면 꼭 가봐야 할 곳은?",
        }
    ],
    max_tokens=4096,
    temperature=1.0,
    top_p=1.0,
    model=deployment,
)

for update in response:
    if update.choices:
        print(update.choices[0].delta.content or "", end="")

client.close()