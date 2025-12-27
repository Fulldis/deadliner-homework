import json
import os
from collections import defaultdict

from openai import OpenAI
from telegram import Update
from telegram.ext import (Application, CommandHandler, ContextTypes,
                          MessageHandler, filters)

storage = defaultdict(list)

client = OpenAI(
    base_url="https://api.eliza.yandex.net/raw/openai/v1",
    api_key=os.getenv("SOY_TOKEN"),
)


async def store_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Store all messages from group chats"""
    if not update.message or not update.message.text:
        return

    chat_type = update.message.chat.type
    if chat_type in ["group", "supergroup"]:
        chat_id = update.effective_chat.id
        msg = {
            "from": update.effective_user.first_name or "Unknown",
            "text": update.message.text,
            "time": update.message.date.strftime("%Y-%m-%d %H:%M"),
        }

        storage[chat_id].append(msg)
        print(f"Stored message in chat {chat_id}. Total: {len(storage[chat_id])}")


async def get_deadlines(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Extract deadlines from stored messages and send to user"""
    print("Getting deadlines")
    if not update.message or update.message.chat.type != "private":
        print(
            f"Rejected: message={update.message}, chat_type={update.message.chat.type if update.message else 'None'}"
        )
        return

    if not storage:
        await update.message.reply_text(
            "No messages stored. Add bot to group chats first."
        )
        return

    print("Checking user membership in chats")
    user_id = update.effective_user.id
    accessible_chats = []

    for chat_id in storage.keys():
        try:
            member = await context.bot.get_chat_member(chat_id, user_id)
            if member.status in ["member", "administrator", "creator"]:
                accessible_chats.append(chat_id)
                print(f"User is {member.status} in chat {chat_id}")
        except Exception as e:
            print(f"Error checking membership in chat {chat_id}: {e}")
            continue

    if not accessible_chats:
        await update.message.reply_text(
            "No accessible chats found. Make sure you are a member of the groups."
        )
        return

    print(f"User has access to {len(accessible_chats)} chats")

    all_messages = []
    for chat_id in accessible_chats:
        messages = storage[chat_id]
        for msg in messages:
            all_messages.append(f"[{msg['time']}] {msg['from']}: {msg['text']}")

    messages_text = "\n".join(all_messages)

    prompt = f"""
        Extract all deadlines from these chat messages. Return ONLY a JSON array of deadlines.
        Each deadline should have: "task", "deadline", "source".

        Messages:
        {messages_text}

        Return format:
        [
        {{"task": "Submit homework", "deadline": "2024-12-31", "source": "John"}},
        ...
        ]

        If no deadlines found, return empty array: []
    """

    try:
        completion = client.chat.completions.create(
            model="gpt-5",
            messages=[
                {
                    "role": "system",
                    "content": "You are a deadline extraction assistant. Return only valid JSON.",
                },
                {"role": "user", "content": prompt},
            ],
        )

        response_text = completion.choices[0].message.content
        deadlines = json.loads(response_text)

        if not deadlines:
            await update.message.reply_text("No deadlines found in messages.")
        else:
            response = "Found deadlines:\n\n"
            for idx, dl in enumerate(deadlines, 1):
                response += f"{idx}. {dl['task']}\n"
                response += f"Deadline: {dl['deadline']}\n"
                response += f"Source: {dl['source']}\n\n"

            await update.message.reply_text(response)
    except Exception as e:
        print(f"Error parsing deadlines: {e}")
        await update.message.reply_text(f"internal error")


def main():
    BOT_TOKEN = os.environ["BOT_TOKEN"]
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("get_deadlines", get_deadlines))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, store_message))

    print("Deadline Analyzer Bot started")
    app.run_polling()


if __name__ == "__main__":
    main()
