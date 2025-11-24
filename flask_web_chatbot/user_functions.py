import json
from pathlib import Path
import uuid
from typing import Any, Callable, Set

# 접수증을 제출하는 기능을 만듭니다.
def submit_support_ticket(email_address: str, description: str) -> str:
     script_dir = Path(__file__).parent  # 스크립트 디렉토리를 가져옵니다
     ticket_number = str(uuid.uuid4()).replace('-', '')[:6]
     file_name = f"ticket-{ticket_number}.txt"
     file_path = script_dir / file_name
     text = f"접수 번호 : {ticket_number}\n이메일 : {email_address}\n내용 :\n{description}"
     file_path.write_text(text, encoding='utf-8')

     message_json = json.dumps({"message": f"접수증 {ticket_number}이 제출되었습니다. 접수증 파일은 {file_name}으로 저장되었습니다."})
     return message_json

# 호출 가능한 함수 집합을 정의합니다.
user_functions: Set[Callable[..., Any]] = {
     submit_support_ticket
}

