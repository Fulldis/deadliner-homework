import argparse
import os


def parse_args():
    parser = argparse.ArgumentParser(description="Deadline parser bot")

    parser.add_argument(
        "--bot-token",
        type=str,
        default=os.getenv("BOT_TOKEN"),
        help="Telegram bot token (default: BOT_TOKEN env var)",
    )

    parser.add_argument(
        "--llm-token",
        type=str,
        default=os.getenv("SOY_TOKEN"),
        help="LLM API token (default: SOY_TOKEN env var)",
    )

    parser.add_argument(
        "--llm-base-url",
        type=str,
        default="https://api.eliza.yandex.net/raw/openai/v1",
        help="LLM API base URL (default: Yandex API)",
    )

    parser.add_argument(
        "--llm-model", type=str, default="gpt-5", help="LLM model name (default: gpt-5)"
    )

    parser.add_argument(
        "--db-path",
        type=str,
        default="deadlines.db",
        help="Path to SQLite database file (default: deadlines.db)",
    )

    parser.add_argument(
        "--update-interval-minutes",
        type=int,
        default=30,
        help="Minutes between deadline updates (default: 30)",
    )

    args = parser.parse_args()

    if not args.bot_token:
        parser.error("--bot-token is required (or set BOT_TOKEN env var)")

    if not args.llm_token:
        parser.error("--llm-token is required (or set SOY_TOKEN env var)")

    return args
