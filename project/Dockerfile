# 베이스 이미지를 설정합니다.
FROM python:3.10-slim

# bash alias를 설정합니다.
RUN echo "alias ll='ls -l'" >> ~/.bashrc

# 시스템 패키지 업데이트 및 필요한 패키지 설치
RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    libffi-dev \
    libssl-dev \
    && rm -rf /var/lib/apt/lists/*

# 작업 디렉토리를 설정합니다.
WORKDIR /app

# Python 의존성 파일을 먼저 복사하여 캐시 최적화
COPY requirements.txt .

# 필요한 Python 패키지를 설치합니다.
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# 애플리케이션 파일을 복사합니다.
COPY . /app

# 업로드 폴더 생성
RUN mkdir -p /app/uploads

# 환경 변수를 설정합니다.
ENV FLASK_APP=app
ENV FLASK_ENV=production
ENV PYTHONPATH=/app
ENV PYTHONUNBUFFERED=1

# 포트를 노출합니다.
EXPOSE 5001

# 헬스체크를 추가합니다.
HEALTHCHECK --interval=30s --timeout=30s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:5001/api/health || exit 1

# Flask 애플리케이션을 실행합니다.
CMD ["python", "app.py"]
