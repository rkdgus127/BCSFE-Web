# BCSFE Web Console

[![Python](https://img.shields.io/badge/Python-Powered-blue?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-Web%20API-009688?style=flat-square&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![License](https://img.shields.io/badge/License-GPL--3.0-green?style=flat-square&logo=gnu&logoColor=white)](https://www.gnu.org/licenses/gpl-3.0.html)
[![BCSFE](https://img.shields.io/badge/BCSFE-Python%20Package-white?style=flat-square&logo=python&logoColor=3776AB)](https://pypi.org/project/bcsfe/)

BCSFE의 콘솔을 브라우저에서 사용할 수 있도록 연결한 비공식 웹 인터페이스입니다. 별도의 PC 프로그램을 설치하지 않고 웹사이트에서 BCSFE를 실행할 수 있습니다.

## 온라인에서 실행

GitHub와 Render를 사용해 무료 웹 서비스를 배포합니다.

1. 이 저장소를 GitHub에 올립니다.
2. [Render](https://render.com/)에 가입하고 GitHub 계정을 연결합니다.
3. Render 대시보드에서 **New → Blueprint**를 선택합니다.
4. `BCSFE Web Console` 저장소를 선택하고 Blueprint를 생성합니다.
5. Render가 `render.yaml`을 읽어 무료 웹 서비스를 구성합니다. 설정을 확인하고 배포합니다.
6. 배포가 끝나면 Render 서비스의 **Environment**에서 `BCSFE_WEB_KEY` 값을 확인합니다.
7. Render가 제공한 웹사이트 주소에 접속하고 접속 코드를 입력합니다.

`render.yaml`은 무료 플랜을 사용하며 유료 영구 저장 디스크를 만들지 않습니다. 별도의 결제 수단 없이 무료 서비스로 시작할 수 있습니다.

## 무료 플랜 안내

- 15분 동안 요청이나 WebSocket 메시지가 없으면 서버가 자동으로 절전 상태에 들어갑니다.
- 절전 상태에서 다시 접속하면 서버가 깨어나는 데 약 1분 정도 걸릴 수 있습니다.
- 무료 서비스의 파일 시스템은 임시 저장 공간입니다. 재시작, 재배포 또는 절전 전환 시 BCSFE 작업 파일과 설정이 삭제될 수 있습니다.
- 무료 인스턴스는 CPU와 메모리 자원이 제한되어 있어 작업에 따라 느려지거나 실행이 중단될 수 있습니다.
- 한 번에 하나의 BCSFE 세션만 실행할 수 있습니다.

## 개발 환경에서 실행

Python 환경에서 직접 실행할 때는 다음 명령을 사용합니다.

```bash
python -m pip install -r requirements.txt
```

Windows PowerShell:

```powershell
$env:BCSFE_WEB_KEY = "원하는 접속 코드"
python app.py
```

Linux / macOS:

```bash
export BCSFE_WEB_KEY="원하는 접속 코드"
python app.py
```

브라우저에서 `http://127.0.0.1:10000`으로 접속합니다.

## 프로젝트 구조

```text
BCSFE-Web-Console
├── app.py
├── terminal.py
├── requirements.txt
├── Dockerfile
├── render.yaml
└── frontend
    ├── index.html
    └── assets
        ├── app.js
        └── style.css
```

- `app.py`: FastAPI 라우트, 접속 인증, 세션 관리
- `terminal.py`: BCSFE 프로세스 실행과 콘솔 입출력
- `frontend/`: 브라우저 화면과 WebSocket 클라이언트
- `render.yaml`: Render 무료 배포 설정
- `Dockerfile`: 배포용 Python 실행 환경

## 보안 및 제한 사항

접속 코드를 공개 저장소에 올리거나 다른 사람에게 공유하지 마세요. 이 서비스는 개인 사용과 테스트를 위한 구성입니다. 여러 사용자를 대상으로 공개 운영하려면 사용자별 인증과 실행 격리가 추가로 필요합니다.

파일 업로드 기능은 포함되어 있지 않습니다. BCSFE가 서버에서 실행되므로 사용자의 PC에 있는 파일을 서버가 직접 읽을 수는 없습니다.

## 라이선스 및 원본 프로젝트

BCSFE Web Console은 BCSFE를 사용하는 비공식 인터페이스입니다. 원본 프로젝트와 제휴하거나 공식 승인을 받은 프로젝트가 아닙니다.

- BCSFE GitHub: https://github.com/fieryhenry/BCSFE-Python
- BCSFE Codeberg: https://codeberg.org/fieryhenry/BCSFE-Python
- PyPI: https://pypi.org/project/bcsfe/
- BCSFE 라이선스: GPL-3.0-or-later
- BCSFE Web Console 라이선스: GPL-3.0-or-later
