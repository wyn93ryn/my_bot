# [ROKEY 12기] Project 1: 출근길 브리핑 봇

> 요구사항(한 문장): 슬랙에서 주가·날씨·운세 브리핑을 받고, 봇을 @멘션해 자유롭게 물으면 AI 가 글과 음성으로 답해 준다.

## 주요 기능

| 기능 | 사용법 | 설명 |
|---|---|---|
| 주가 조회 | `/stock TSLA AAPL` | Finnhub API 로 현재가와 전일 대비 등락 (최대 3종목, 비우면 TSLA) |
| 출근길 브리핑 | `/briefing [종목...]` | 주가 + 기상청 날씨 + 오늘의 운세를 한 메시지로 |
| 아침 자동 발송 | GitHub Actions | 평일 아침 슬랙 웹훅으로 브리핑 자동 전송 |
| AI 자유 질문 | `@봇 오늘 우산 필요해?` | LLM(Gemini) 이 날씨·주가·운세 함수를 직접 골라 불러서 스레드에 답장 |
| 음성 답장 (선택) | 위와 같음 | MeloTTS 한국어 음성(wav)을 스레드에 첨부하고 봇 컴퓨터 스피커로 재생 |

## 폴더 구조

```
bot.py              슬랙 봇 (Socket Mode): /stock, /briefing, @멘션
send_briefing.py    브리핑을 웹훅으로 한 번 전송 (GitHub Actions 가 실행)
stock_report.py     관심 종목 여러 개를 터미널에 출력
app/
  config.py         .env 읽기 + 로그 설정
  stock.py          Finnhub 주가
  weather.py        기상청 단기예보 요약
  fortune.py        생일 → 별자리 → 오늘의 운세
  briefing.py       세 기능을 브리핑 한 통으로 합치기
  agent.py          LLM + Function call 에이전트
  tts.py            MeloTTS 음성 합성 · 로컬 재생 (선택)
samples/            API 응답 예시 JSON
.github/workflows/  아침 브리핑 예약 작업
```

## 실행 방법

### 1. 설치 (Python 3.12)

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. `.env` 만들기

프로젝트 폴더에 `.env` 파일을 만들고 아래 값을 채웁니다. **`.env` 는 Git 에 올라가지 않습니다.**

| 이름 | 필수 | 설명 |
|---|---|---|
| `SLACK_BOT_TOKEN` | 봇 | `xoxb-` 로 시작하는 Bot User OAuth Token |
| `SLACK_APP_TOKEN` | 봇 | `xapp-` 로 시작하는 App-Level Token (`connections:write`) |
| `SLACK_WEBHOOK_URL` | 브리핑 | 아침 브리핑을 보낼 Incoming Webhook 주소 |
| `FINNHUB_API_KEY` | ✅ | [Finnhub](https://finnhub.io) API 키 |
| `KMA_SERVICE_KEY` | ✅ | 공공데이터포털 기상청 단기예보 서비스 키 |
| `GEMINI_API_KEY` | AI | Gemini API 키 |
| `NX`, `NY` | | 기상청 격자 좌표 (기본 60, 127 = 서울) |
| `MY_BIRTHDAY` | | 운세용 생일 `MM-DD` |
| `MY_SYMBOLS` | | 브리핑 기본 종목 (예: `TSLA AAPL`) |
| `LLM_BASE_URL`, `LLM_MODEL` | | OpenAI 호환 LLM 주소·모델 (기본 Gemini) |
| `SLACK_STOCK_COMMAND`, `SLACK_BRIEFING_COMMAND` | | 슬래시 명령 이름 (기본 `/stock`, `/briefing`) |
| `TTS_ENABLED` | | `0` 이면 음성 답장 끔 (기본 `1`) |
| `TTS_DEVICE` | | `auto` / `cpu` / `cuda` (기본 `auto`) |
| `TTS_SPEED` | | 말하기 속도 (기본 `1.0`) |
| `TTS_PLAY_LOCAL` | | `1` 이면 봇 컴퓨터 스피커로도 재생 (기본 `0`, `aplay` 또는 `ffplay` 필요) |

### 3. 슬랙 앱 설정 (api.slack.com/apps)

- **Socket Mode** 켜기 → App-Level Token 발급 (`connections:write`)
- **Slash Commands**: `/stock`, `/briefing` 추가
- **Event Subscriptions → Bot events**: `app_mention`
- **OAuth & Permissions → Bot Token Scopes**: `chat:write`, `commands`, `app_mentions:read`, `files:write` (음성 첨부용)
- 권한을 바꾼 뒤에는 **Reinstall to Workspace** 하고, 봇을 채널에 초대 (`/invite @봇이름`)

### 4. 실행

```bash
python bot.py                      # 슬랙 봇 시작 (Ctrl+C 로 종료)
python send_briefing.py --dry-run  # 브리핑 미리보기 (전송 안 함)
python send_briefing.py            # 브리핑을 웹훅으로 전송
python stock_report.py             # 관심 종목 터미널 출력
python -m app.agent "오늘 우산 필요해?"   # AI 에이전트만 따로 시험
```

## 음성 답장 (선택: MeloTTS)

설치하지 않아도 봇은 정상 동작하고 음성 답장만 건너뜁니다.
MeloTTS 가 고정한 `transformers==4.27.4` 는 Python 3.12 에서 Rust 빌드가 필요해 실패하므로, 아래 순서로 설치합니다.
(PyTorch 를 포함해 용량이 큽니다.)

```bash
git clone --depth 1 https://github.com/myshell-ai/MeloTTS.git /tmp/MeloTTS
grep -vE '^(transformers|gradio|tensorboard)' /tmp/MeloTTS/requirements.txt > /tmp/melo_reqs.txt
pip install -r /tmp/melo_reqs.txt "transformers>=5"
pip install --no-deps /tmp/MeloTTS
pip install "huggingface-hub>=2.4,<3" "setuptools<81"   # pip 경고가 나와도 동작합니다
python -m unidic download

python -m app.tts "안녕하세요, 오늘은 맑아요."   # wav 생성 (+ TTS_PLAY_LOCAL=1 이면 재생)
```

- 첫 실행 때 모델을 내려받고 메모리에 올리느라 1분 이상 걸립니다. 이후에는 봇이 켜져 있는 동안 모델을 재사용합니다.
- GPU 가 없으면 CPU 로 합성하므로 답장 하나에 수십 초 걸릴 수 있습니다. 글 답장은 먼저 보내고 음성은 뒤이어 첨부됩니다.
- 슬랙에 `missing_scope (files:write)` 오류가 나면 아래 **files:write 권한 추가** 를 따라 하세요.

### files:write 권한 추가 후 다시 시작하기

글 답장은 오는데 음성 파일이 스레드에 안 붙고, 로그에 아래 오류가 보이면 봇 토큰에 파일 업로드 권한이 없는 것입니다.
(이때도 `TTS_PLAY_LOCAL=1` 이면 봇 컴퓨터 스피커 재생은 됩니다.)

```
음성 답장 업로드 실패 ... 'error': 'missing_scope', 'needed': 'files:write'
```

1. [api.slack.com/apps](https://api.slack.com/apps) → 내 봇 앱 선택
2. 왼쪽 메뉴 **OAuth & Permissions** → **Scopes → Bot Token Scopes** → **Add an OAuth Scope** → `files:write` 추가
3. 페이지 위쪽 노란 배너의 **reinstall your app** (또는 **Reinstall to Workspace**) → **허용**
4. 같은 페이지의 **Bot User OAuth Token** (`xoxb-...`) 을 복사해 `.env` 의 `SLACK_BOT_TOKEN` 과 비교하고, 바뀌었으면 새 값으로 교체
5. 봇을 다시 시작 (실행 중인 봇은 예전 토큰을 들고 있으므로 꼭 재시작)
   ```bash
   # 실행 중인 터미널에서 Ctrl+C 로 끈 뒤
   source .venv/bin/activate
   python bot.py
   ```
6. 확인: 봇이 있는 채널에서 `@봇이름 오늘 우산 필요해?` → 글 답장 후 약 1분 안에 `🔊 음성 답장` wav 가 같은 스레드에 붙으면 성공

| 증상 | 원인 · 해결 |
|---|---|
| 여전히 `missing_scope` | 재설치를 안 했거나 봇을 재시작하지 않음 → 3~5단계 다시 |
| `not_in_channel` | 봇이 채널에 없음 → 채널에서 `/invite @봇이름` |
| `invalid_auth` | `.env` 의 토큰이 틀림 → 4단계의 토큰을 다시 복사 |
| @멘션해도 아무 반응 없음 | 멘션을 자동완성 목록에서 고르지 않았거나, Event Subscriptions 에 `app_mention` 이 없음 |

## 아침 자동 브리핑 (GitHub Actions)

[.github/workflows/briefing.yml](.github/workflows/briefing.yml) 이 평일 아침(한국 시간)에 `send_briefing.py` 를 실행합니다.
저장소 **Settings → Secrets and variables → Actions** 에 등록하세요.

- **Secrets**: `FINNHUB_API_KEY`, `KMA_SERVICE_KEY`, `SLACK_WEBHOOK_URL`
- **Variables** (선택): `NX`, `NY`, `MY_BIRTHDAY`, `MY_SYMBOLS`

Actions 탭의 **Run workflow** 버튼으로 바로 실행해 볼 수 있습니다.
