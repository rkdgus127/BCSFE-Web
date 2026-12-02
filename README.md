# BCSFE Web Console

[![Gradle](https://img.shields.io/badge/Gradle-9.8-blue?style=flat-square&logo=gradle&logoColor=blue)](https://gradle.org)
[![Java](https://img.shields.io/badge/Java-27-ED8B00.svg?logo=openjdk&logoColor=orange)](https://www.azul.com/)
[![License](https://img.shields.io/badge/License-GPL--3.0-green?logo=gnu&logoColor=green)](https://www.gnu.org/licenses/gpl-3.0.html)


## 구성

- `app.py`: FastAPI 서버, BCSFE 프로세스 실행, WebSocket 통신, 파일 업로드
- `frontend/`: 서버와 함께 제공되는 웹 화면
- `docs/`: GitHub Pages에 올릴 정적 프론트엔드
- `workspace/`: BCSFE 실행 작업 디렉터리
- `uploads/`: 브라우저에서 업로드한 파일 임시 저장 위치

## Windows에서 실행

1. Python 3.9 이상을 설치합니다.
2. 압축을 푼 폴더에서 `start.bat`을 실행합니다.
3. 첫 실행에서는 필요한 Python 패키지가 설치됩니다.
4. 서버 창에 표시되는 접속 주소와 접속 코드를 확인합니다.
5. PC에서는 `http://127.0.0.1:8765`, 휴대폰에서는 같은 Wi-Fi에 연결한 뒤 `http://PC의_IP:8765`로 접속합니다.
6. 접속 코드를 입력하고 `연결하기`를 누릅니다.

Windows 방화벽에서 Python의 로컬 네트워크 통신을 허용해야 할 수 있습니다. 휴대폰과 PC가 서로 다른 게스트 Wi-Fi에 연결되어 있으면 접속되지 않을 수 있습니다.

## Linux / macOS

```bash
chmod +x start.sh
./start.sh
```

## 라이선스 및 원본 프로젝트

BCSFE Web Console은 BCSFE를 사용하는 비공식 인터페이스입니다. 원본 BCSFE의 저작권과 라이선스는 원저작자에게 있습니다.

- BCSFE: https://codeberg.org/fieryhenry/BCSFE-Python
- PyPI: https://pypi.org/project/bcsfe/
- BCSFE 라이선스: GPL-3.0-or-later
