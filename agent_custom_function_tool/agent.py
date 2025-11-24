import os
from dotenv import load_dotenv
from typing import Any
from pathlib import Path

# 참조 추가
from azure.identity import DefaultAzureCredential
from azure.ai.agents import AgentsClient
from azure.ai.agents.models import FunctionTool, ToolSet, ListSortOrder, MessageRole
from user_functions import user_functions

def main(): 
    # 콘솔 클리어
    os.system('cls' if os.name=='nt' else 'clear')

    # .env 파일에서 환경 변수 로드
    load_dotenv()
    project_endpoint= os.getenv("PROJECT_ENDPOINT")
    model_deployment = os.getenv("MODEL_DEPLOYMENT_NAME")

    # 에이전트 클라이언트에 연결
    agent_client = AgentsClient(
        endpoint=project_endpoint,
        credential=DefaultAzureCredential
            (exclude_environment_credential=True,
            exclude_managed_identity_credential=True)
    )

    # 사용자 정의 기능을 사용할 수 있는 에이전트를 정의합니다.
    with agent_client:
        functions = FunctionTool(user_functions)
        toolset = ToolSet()
        toolset.add(functions)
        agent_client.enable_auto_function_calls(toolset)
                
        agent = agent_client.create_agent(
            model=model_deployment,
            name="support-agent",
            instructions="""기술 장애 접수 담당자입니다.
                            사용자에게 기술적인 문제가 발생하면 사용자의 이메일 주소와 문제에 대한 설명을 받게 됩니다.
                            그런 다음, 제공된 기능을 사용하여 해당 값을 사용하여 접수증을 제출합니다.
                            파일이 저장된 경우 사용자에게 파일 이름을 알려줍니다.
                        """,
            toolset=toolset
        )

        thread = agent_client.threads.create()
        print(f"당신은 채팅 중입니다: {agent.name} ({agent.id})")
    
        # 대화 루프
        while True:
            # Get input text
            user_prompt = input("프롬프트를 입력하세요 (종료하려면 'quit' 입력): ")
            if user_prompt.lower() == "quit":
                break
            if len(user_prompt) == 0:
                print("프롬프트를 입력하세요.")
                continue

            # 에이전트에게 메시지를 전송
            message = agent_client.messages.create(
                thread_id=thread.id,
                role="user",
                content=user_prompt
            )
            run = agent_client.runs.create_and_process(thread_id=thread.id, agent_id=agent.id)

            # 실패에 대한 실행 상태를 확인하세요
            if run.status == "failed":
                print(f"실행 실패: {run.last_error}")

            # 에이전트의 마지막 메시지를 가져옵니다
            last_msg = agent_client.messages.get_last_message_text_by_role(
                thread_id=thread.id,
                role=MessageRole.AGENT,
            )
            if last_msg:
                print(f"상담원: {last_msg.text.value}")

        # 대화 기록 가져오기
        print("\n대화 기록:\n")
        messages = agent_client.messages.list(thread_id=thread.id, order=ListSortOrder.ASCENDING)
        for message in messages:
            if message.text_messages:
                last_msg = message.text_messages[-1]
                print(f"{message.role}: {last_msg.text.value}\n")

        # 에이전트 삭제
        agent_client.delete_agent(agent.id)
        print("에이전트 삭제됨")

if __name__ == '__main__': 
    main()
