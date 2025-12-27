# Тестирование API (беру бесплатный корпоративный, но можно любой поддерживающий openapi)

import os

from openai import OpenAI

client = OpenAI(
    base_url="https://api.eliza.yandex.net/raw/openai/v1",
    api_key=os.getenv("SOY_TOKEN"),
)

completion = client.chat.completions.create(
    model="gpt-5", messages=[{"role": "user", "content": "Hello, world!"}]
)

print(completion.choices[0].message)
