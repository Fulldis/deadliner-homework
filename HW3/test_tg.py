import os
from collections import defaultdict

from telegram import Chat, Update
from telegram.ext import (Application, CommandHandler, ContextTypes,
                          MessageHandler, filters)

storage = defaultdict(list)


async def store_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Store messages from group chats"""
    if not update.message or not update.message.text:
        return

    chat_type = update.message.chat.type
    if chat_type in ["group", "supergroup"]:
        chat_id = update.effective_chat.id
        msg = {
            "from": update.effective_user.first_name or "Unknown",
            "text": update.message.text,
            "time": update.message.date.strftime("%H:%M"),
        }

        storage[chat_id].append(msg)
        print(f"Stored message in chat {chat_id}. Total: {len(storage[chat_id])}")


async def get_messages(update: Update, context: ContextTypes.DEFAULT_TYPE):
    print("getting messages")
    if not update.message or update.message.chat.type != "private":
        return

    print("collecting members")
    chats = []
    user_id = update.effective_user.id

    for chat_id, messages in storage.items():
        try:
            member = await context.bot.get_chat_member(chat_id, user_id)
            if member.status in ["member", "administrator", "creator"]:
                chats.append(chat_id)
                print(f"User is {member.status} in chat {chat_id}")
        except Exception as e:
            print(f"Error checking membership in chat {chat_id}: {e}")
            continue
    print(f"member in: {chats}")

    if not chats:
        await update.message.reply_text("Нет доступных чатов или сообщений.")
        return

    response = "Последние сообщения из чатов:\n\n"
    for chat_id in chats:
        messages = storage[chat_id]
        response += f"Чат ID: {chat_id}\n"
        for msg in messages[-10:]:
            response += f"[{msg['time']}] {msg['from']}: {msg['text']}\n"
        response += "\n"

    await update.message.reply_text(response)


def main():
    TOKEN = os.environ["BOT_TOKEN"]

    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("get_messages", get_messages))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, store_message))

    print("Bot started")
    app.run_polling()


if __name__ == "__main__":
    main()
