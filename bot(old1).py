"""[2회차] 슬랙에서 1회차 주가를 보여 줍니다.

  python bot.py                 소켓 모드로 /stock 명령을 기다립니다
  python bot.py --push          웹훅으로 TSLA 주가를 보내고 끝냅니다
  python bot.py --push AAPL NVDA

슬랙 앱에는 Socket Mode, 슬래시 명령 /stock, 봇 토큰·앱 토큰이 필요합니다.
/stock 은 먼저 ack 하고, 시세는 그 다음에 보냅니다 (슬랙 3초 제한).
"""

import argparse
import logging

import requests
from slack_bolt import App
from slack_bolt.adapter.socket_mode import SocketModeHandler

from app.config import get_env
from app.stock import format_quote, get_quote

log = logging.getLogger(__name__)


def symbols_from(text: str) -> list[str]:
    """명령 글에서 종목 코드를 뽑습니다. 비어 있으면 TSLA."""
    parts = (text or "").split()
    return [part.upper() for part in parts] or ["TSLA"]


def quote_message(text: str) -> str:
    """한 종목이든 여러 종목이든 사람이 읽는 문장으로 만듭니다."""
    return "\n".join(format_quote(get_quote(symbol)) for symbol in symbols_from(text))


def post_webhook(message: str) -> None:
    """Incoming Webhook 으로 채널에 한 번 올립니다."""
    res = requests.post(
        get_env("SLACK_WEBHOOK_URL"),
        json={"text": message},
        timeout=5,
    )
    res.raise_for_status()


def handle_stock(ack, command, respond):
    """슬래시 명령 /stock. ack 를 먼저 보내고 시세는 그 다음에 답합니다."""
    ack()
    message = quote_message(command.get("text", ""))
    log.info("/stock %s", command.get("text", ""))
    respond(message)


def build_app() -> App:
    app = App(token=get_env("SLACK_BOT_TOKEN"))
    app.command("/stock")(handle_stock)
    return app


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="출근길 주가 슬랙 봇")
    parser.add_argument(
        "--push",
        nargs="*",
        metavar="SYMBOL",
        help="웹훅으로 주가를 보내고 종료합니다. 종목을 생략하면 TSLA",
    )
    args = parser.parse_args(argv)
    try:
        if args.push is not None:
            message = quote_message(" ".join(args.push))
            post_webhook(message)
            print(message)
            return
        SocketModeHandler(build_app(), get_env("SLACK_APP_TOKEN")).start()
    except RuntimeError as e:
        raise SystemExit(str(e)) from e
    except requests.exceptions.RequestException as e:
        raise SystemExit(f"웹훅 전송 실패: {e}") from e


if __name__ == "__main__":
    main()

