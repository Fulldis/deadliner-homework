import logging

from lib import DeadlineBot, LLMClient, Storage, parse_args

logger = logging.getLogger(__name__)


def main():
    args = parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )

    logger.info("Starting Deadline Analyzer Bot (Production)")
    logger.info(f"Database: {args.db_path}")
    logger.info(f"Update interval: {args.update_interval_minutes} minutes")
    logger.info(f"LLM: {args.llm_base_url} / {args.llm_model}")

    try:
        storage = Storage(args.db_path)
        logger.info("Storage initialized")

        llm = LLMClient(args.llm_token, args.llm_base_url, args.llm_model)
        logger.info("LLM client initialized")

        bot = DeadlineBot(
            token=args.bot_token,
            storage=storage,
            llm=llm,
            update_interval_minutes=args.update_interval_minutes,
        )
        logger.info("Bot initialized")

        bot.start()

    except KeyboardInterrupt:
        logger.info("Received shutdown signal")
    except Exception as e:
        logger.error(f"Fatal error: {e}", exc_info=True)
    finally:
        if "storage" in locals():
            storage.close()
            logger.info("Storage closed")
        logger.info("Bot stopped")


if __name__ == "__main__":
    main()
