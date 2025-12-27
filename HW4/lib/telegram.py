import logging
import re
from datetime import datetime

from telegram import Update
from telegram.ext import (Application, CommandHandler, ContextTypes,
                          MessageHandler, filters)

from .llm_api import LLMClient
from .storage import Storage

logger = logging.getLogger(__name__)


class DeadlineBot:
    """Telegram bot for deadline tracking"""

    def __init__(
        self,
        token: str,
        storage: Storage,
        llm: LLMClient,
        update_interval_minutes: int = 30,
    ):
        self.token = token
        self.storage = storage
        self.llm = llm
        self.update_interval_minutes = update_interval_minutes
        self.app = None

    async def handle_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Store messages from group chats"""
        if not update.message or not update.message.text:
            return

        chat_type = update.message.chat.type
        if chat_type not in ["group", "supergroup"]:
            return

        chat_id = update.effective_chat.id
        message_id = update.message.message_id
        user_name = update.effective_user.first_name or "Unknown"
        text = update.message.text
        timestamp = update.message.date.strftime("%Y-%m-%d %H:%M")

        self.storage.add_message(chat_id, message_id, user_name, text, timestamp)
        logger.debug(f"Stored message {message_id} from chat {chat_id}")

    def should_process_chat(self, chat_id: int) -> bool:
        """Check if chat needs processing based on timeout"""
        last_processed = self.storage.get_last_processed(chat_id)
        if not last_processed:
            return True

        last_time = datetime.fromisoformat(last_processed)
        now = datetime.now()
        elapsed = (now - last_time).total_seconds() / 60
        return elapsed >= self.update_interval_minutes

    async def process_chat_messages(
        self, chat_id: int, context: ContextTypes.DEFAULT_TYPE
    ):
        """Process messages for a specific chat and extract deadlines"""
        messages = self.storage.get_messages_for_chat(chat_id)
        if not messages:
            logger.debug(f"No messages to process for chat {chat_id}")
            return

        try:
            chat = await context.bot.get_chat(chat_id)
            chat_name = chat.title or f"Chat {chat_id}"
        except Exception as e:
            logger.warning(f"Could not get chat name for {chat_id}: {e}")
            chat_name = f"Chat {chat_id}"

        logger.info(f"Processing {len(messages)} messages from {chat_name}")
        existing_deadlines = self.storage.get_deadlines_for_chat(chat_id)
        deadlines = self.llm.extract_deadlines(messages, existing_deadlines)

        self.storage.replace_deadlines(chat_id, chat_name, deadlines)
        self.storage.delete_messages(chat_id)
        self.storage.update_last_processed(chat_id)

    async def handle_get_deadlines(
        self, update: Update, context: ContextTypes.DEFAULT_TYPE
    ):
        """Send deadlines to user (with lazy processing)"""
        if not update.message or update.message.chat.type != "private":
            return

        user_id = update.effective_user.id
        chats_with_messages = self.storage.get_chats_with_messages()
        all_deadline_chats = self._get_all_deadline_chat_ids()
        all_chats = list(set(chats_with_messages + all_deadline_chats))

        if not all_chats:
            await update.message.reply_text(
                "No messages or deadlines stored yet. Add bot to group chats."
            )
            return

        accessible_chats = []
        chats_to_process = []
        for chat_id in all_chats:
            try:
                member = await context.bot.get_chat_member(chat_id, user_id)
                if member.status in ["member", "administrator", "creator"]:
                    accessible_chats.append(chat_id)
                    if chat_id in chats_with_messages and self.should_process_chat(
                        chat_id
                    ):
                        chats_to_process.append(chat_id)
            except Exception as e:
                logger.debug(f"User not in chat {chat_id}: {e}")
                continue

        if not accessible_chats:
            await update.message.reply_text(
                "You are not a member of any chats with stored data."
            )
            return

        if chats_to_process:
            logger.info(f"Processing {len(chats_to_process)} chats (timeout reached)")
            for chat_id in chats_to_process:
                await self.process_chat_messages(chat_id, context)
        else:
            logger.debug(
                "No chats need processing (no new messages or timeout not reached)"
            )

        deadlines = self.storage.get_deadlines_for_chats(accessible_chats)
        self.storage.cleanup_old_deadlines()

        if not deadlines:
            await update.message.reply_text("📅 No deadlines found in your chats.")
            return

        response = "📅 *Your Deadlines:*\n\n"
        for idx, (chat_id, chat_name, dl) in enumerate(deadlines, 1):
            chat_name_escaped = re.sub(r"([_*\[\]`])", r"\\\1", chat_name)

            response += f"{idx}. *{dl['task']}*\n"
            response += f"   📆 Deadline: {dl['deadline']}"
            if dl.get("time"):
                response += f" at {dl['time']}"
            response += "\n"
            response += f"   👤 Source: {dl['source']}\n"
            response += f"   💬 Chat: {chat_name_escaped}\n\n"

        await update.message.reply_text(response, parse_mode="Markdown")

    def _get_all_deadline_chat_ids(self) -> list:
        """Get all chat IDs that have deadlines stored"""
        rows = self.storage.conn.execute(
            "SELECT DISTINCT chat_id FROM deadlines"
        ).fetchall()
        return [row["chat_id"] for row in rows]

    def start(self):
        self.app = Application.builder().token(self.token).build()
        self.app.add_handler(CommandHandler("get_deadlines", self.handle_get_deadlines))
        self.app.add_handler(
            MessageHandler(filters.TEXT & ~filters.COMMAND, self.handle_message)
        )

        logger.info(
            f"Bot started. Lazy processing with {self.update_interval_minutes} min timeout."
        )
        self.app.run_polling()
