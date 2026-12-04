"""MeloTTS 한국어 모델로 봇 답장을 음성(wav)으로 만듭니다.

설치 (한 번만, Python 3.12 기준):
    # MeloTTS 가 고정한 transformers==4.27.4 는 3.12 에서 Rust 빌드가 필요해 실패하므로,
    # 그 고정만 빼고 의존성을 깔고 → MeloTTS 본체는 --no-deps 로 설치합니다.
    git clone --depth 1 https://github.com/myshell-ai/MeloTTS.git /tmp/MeloTTS
    grep -vE '^(transformers|gradio|tensorboard)' /tmp/MeloTTS/requirements.txt > /tmp/melo_reqs.txt
    pip install -r /tmp/melo_reqs.txt "transformers>=5"
    pip install --no-deps /tmp/MeloTTS
    # 아래 한 줄은 따로 실행: cached_path 는 hub<2 를 원하지만 transformers 5 는 >=2.4 가 필요
    # (pip 경고는 나오지만 동작 확인됨). setuptools<81: librosa 가 pkg_resources 를 씁니다
    pip install "huggingface-hub>=2.4,<3" "setuptools<81"
    python -m unidic download

.env 옵션:
    TTS_ENABLED=1        # 0 이면 음성 기능 끔 (기본 1)
    TTS_DEVICE=auto      # auto / cpu / cuda
    TTS_SPEED=1.0        # 말하기 속도
    TTS_PLAY_LOCAL=0     # 1 이면 봇이 돌아가는 컴퓨터 스피커로도 재생 (aplay/ffplay 필요)

실행해 보기:  python -m app.tts "안녕하세요, 오늘은 맑아요."
"""
import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading

log = logging.getLogger(__name__)

_model = None
_speaker_id = None
_lock = threading.Lock()  # 모델 로딩/합성은 한 번에 하나씩

# 슬랙 서식 → 읽기 좋은 평문
_SLACK_LINK = re.compile(r"<(?:https?://[^|>]+\|)?([^>]+)>")
_EMOJI = re.compile(r":[a-z0-9_+\-]+:")
_MARKUP = re.compile(r"[*_~`>#]")


def is_enabled() -> bool:
    return os.getenv("TTS_ENABLED", "1").strip() not in ("0", "false", "no", "")


def clean_for_speech(text: str) -> str:
    text = _SLACK_LINK.sub(r"\1", text)
    text = _EMOJI.sub("", text)
    text = _MARKUP.sub("", text)
    return re.sub(r"\s+", " ", text).strip()


def _load():
    """처음 부를 때만 모델을 메모리에 올립니다 (수십 초 걸릴 수 있어요)."""
    global _model, _speaker_id
    if _model is None:
        from melo.api import TTS  # 무거운 import 라 여기서 불러옵니다

        _model = TTS(language="KR", device=os.getenv("TTS_DEVICE", "auto"))
        _speaker_id = _model.hps.data.spk2id["KR"]
        log.info("MeloTTS 한국어 모델 로딩 완료")
    return _model, _speaker_id


def synthesize(text: str) -> str | None:
    """text 를 wav 파일로 만들고 경로를 돌려줍니다. 실패하면 None (봇은 글 답장만 합니다)."""
    if not is_enabled():
        return None
    speech = clean_for_speech(text)
    if not speech:
        return None
    try:
        with _lock:
            model, speaker_id = _load()
            fd, path = tempfile.mkstemp(prefix="reply_", suffix=".wav")
            os.close(fd)
            model.tts_to_file(speech, speaker_id, path,
                              speed=float(os.getenv("TTS_SPEED", "1.0")), quiet=True)
        return path
    except ImportError:
        log.warning("MeloTTS 가 설치되지 않아 음성 답장을 건너뜁니다 (app/tts.py 의 설치 방법 참고)")
    except Exception:
        log.exception("음성 합성 실패")
    return None


_play_lock = threading.Lock()  # 답장이 여러 개 와도 소리가 겹치지 않게 차례로 재생


def play_local(path: str) -> None:
    """TTS_PLAY_LOCAL=1 이면 봇 컴퓨터 스피커로 재생 (끝날 때까지 기다림)."""
    if os.getenv("TTS_PLAY_LOCAL", "0").strip() != "1":
        return
    for cmd in (["aplay", "-q", path], ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet", path]):
        if shutil.which(cmd[0]):
            with _play_lock:
                result = subprocess.run(cmd, check=False, capture_output=True, text=True)
            if result.returncode == 0:
                return
            log.warning("%s 재생 실패 (%s): %s", cmd[0], result.returncode, result.stderr.strip())
    log.warning("aplay/ffplay 로 재생하지 못해 로컬 재생을 건너뜁니다")


if __name__ == "__main__":
    out = synthesize(" ".join(sys.argv[1:]) or "안녕하세요, 저는 슬랙 봇이에요.")
    print(out or "음성 생성 실패 (로그를 확인하세요)")
    if out:
        play_local(out)  # TTS_PLAY_LOCAL=1 이면 만들자마자 스피커로 재생
