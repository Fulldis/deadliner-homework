import json
import logging
from datetime import datetime
from typing import Dict, List

from openai import OpenAI

from .prompts import (EXTRACTION_PROMPT_TEMPLATE, SYSTEM_PROMPT,
                      format_existing_deadlines)

logger = logging.getLogger(__name__)


class LLMClient:
    def __init__(
        self,
        api_key: str,
        base_url: str = "https://api.eliza.yandex.net/raw/openai/v1",
        model: str = "gpt-5",
    ):
        self.client = OpenAI(base_url=base_url, api_key=api_key)
        self.model = model

    def extract_deadlines(
        self,
        messages: List[Dict],
        existing_deadlines: List[Dict] = None,
    ) -> List[Dict]:
        """
        Extract and aggregate deadlines from messages

        Args:
            messages: List of message dicts with 'user_name', 'text', 'timestamp'
            existing_deadlines: Current deadlines for this chat (for aggregation)
            current_date: Current date in YYYY-MM-DD format

        Returns:
            List of deadlines: [{'task': ..., 'deadline': ..., 'time': ..., 'source': ...}]
        """
        if not messages:
            return []

        current_date = datetime.now().strftime("%Y-%m-%d")
        messages_text = "\n".join(
            [
                f"[{msg['timestamp']}] {msg['user_name']}: {msg['text']}"
                for msg in messages
            ]
        )

        prompt = EXTRACTION_PROMPT_TEMPLATE.format(
            current_date=current_date,
            messages_text=messages_text,
            existing_deadlines=format_existing_deadlines(existing_deadlines),
        )

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": prompt},
                ],
            )
            deadlines = json.loads(response.choices[0].message.content)
            if not isinstance(deadlines, list):
                raise ValueError("LLM returned non-list")
            logger.info(f"Extracted {len(deadlines)} deadlines")
            return deadlines
        except Exception as e:
            logger.error(f"LLM API error: {e}")
            return []
