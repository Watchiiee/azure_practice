#!/bin/bash

# PDF 분석 AI 시스템 배포 스크립트

echo "🚀 PDF 분석 AI 시스템 배포를 시작합니다..."

# Docker 이미지 빌드
echo "📦 Docker 이미지를 빌드합니다..."
docker build -t pdf-ai-system .

if [ $? -ne 0 ]; then
    echo "❌ Docker 이미지 빌드에 실패했습니다."
    exit 1
fi

# Docker Hub에 푸시
read -p "Docker Hub에 이미지를 푸시하시겠습니까? (y/n): " push_to_hub
if [ "$push_to_hub" = "y" ]; then
    read -p "Docker Hub 사용자명을 입력하세요: " docker_username
    read -p "이미지 태그를 입력하세요 (예: pdf-ai-system:latest): " image_tag
    
    echo "🐳 Docker Hub에 이미지를 푸시합니다..."
    docker tag pdf-ai-system $docker_username/$image_tag
    docker push $docker_username/$image_tag
    
    if [ $? -eq 0 ]; then
        echo "✅ Docker Hub 푸시가 완료되었습니다."
        echo "Azure VM에서 다음 명령어로 실행하세요:"
        echo "docker pull $docker_username/$image_tag"
        echo "docker run -d -p 5001:5001 --env-file .env $docker_username/$image_tag"
    else
        echo "❌ Docker Hub 푸시에 실패했습니다."
    fi
fi

# 로컬에서 실행
read -p "로컬에서 컨테이너를 실행하시겠습니까? (y/n): " run_local
if [ "$run_local" = "y" ]; then
    echo "🏃 로컬에서 컨테이너를 실행합니다..."
    docker-compose up -d
    
    if [ $? -eq 0 ]; then
        echo "✅ 컨테이너가 성공적으로 실행되었습니다."
        echo "🌐 http://localhost:5001 에서 애플리케이션에 접속할 수 있습니다."
    else
        echo "❌ 컨테이너 실행에 실패했습니다."
    fi
fi

echo "🎉 배포 스크립트가 완료되었습니다!"
