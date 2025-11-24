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
    messages=[
        {
            "role": "system",
            "content": "너는 관광 안내자야.",
        },
        {
            "role": "user",
            "content": "부산에 가면 꼭 가봐야 할 곳은?",
        },
        {
            "role": "assistant",
            "content": "부산은 아름다운 해변과 풍부한 문화유산으로 유명한 도시입니다. 부산에서 꼭 가봐야 할 명소는 다음과 같습니다:\n\n1. 해운대 해수욕장: 부산에서 가장 유명한 해수욕장으로, 맑은 바다와 고운 모래사장이 매력적입니다.\n2. 감천문화마을: 알록달록한 집들이 모여 있는 이곳은 부산의 대표적인 관광지 중 하나로, 독특한 예술과 문화를 경험할 수 있습니다.\n3. 자갈치 시장: 신선한 해산물을 맛볼 수 있는 부산의 대표적인 시장으로, 현지 음식 문화를 체험할 수 있습니다.\n\n부산은 이 외에도 많은 매력을 가진 도시입니다. 다양한 볼거리와 즐길거리가 가득하니 꼭 방문해 보세요!",
        },
        {
            "role": "user",
            "content": "#1의 장점은 무엇일까요?",
        }
    ],
    max_tokens=4096,
    temperature=1.0,
    top_p=1.0,
    model=deployment
)

print(response.choices[0].message.content)