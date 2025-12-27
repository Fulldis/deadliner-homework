from textwrap import dedent

SYSTEM_PROMPT = "You are a deadline extraction assistant. Return only valid JSON."


EXTRACTION_PROMPT_TEMPLATE = dedent(
    """
    Today's date: {current_date}
    
    Extract and AGGREGATE all deadlines from these chat messages.
    
    Rules:
    - If a deadline is mentioned multiple times, include it only once
    - If a deadline is updated (e.g., "moved from 20th to 25th"), use the NEW date
    - If a deadline is cancelled, do NOT include it
    - Extract time if mentioned (HH:MM format, 24-hour)
    - Keep task names in the SAME LANGUAGE as the original message
    {existing_deadlines}
    
    Messages:
    {messages_text}
    
    Return ONLY a JSON array with ALL deadlines (new + existing, aggregated):
    [
      {{"task": "Submit homework", "deadline": "2024-12-31", "time": "23:59", "source": "John"}},
      {{"task": "Сдать проект", "deadline": "2025-01-15", "time": null, "source": "Alice"}},
      ...
    ]
    
    Format requirements:
    - "task": keep in original language (English/Russian/etc)
    - "deadline": YYYY-MM-DD format
    - "time": HH:MM format or null
    - "source": person's name
    - Convert relative dates: "tomorrow" → calculate from {current_date}
    - Aggregate duplicates and updates
    - If no deadlines, return: []
"""
).strip()


def format_existing_deadlines(deadlines: list) -> str:
    """Format existing deadlines for prompt"""
    if not deadlines:
        return ""

    lines = ["\n\nExisting deadlines for this chat:"]
    for dl in deadlines:
        time_str = f" at {dl.get('time', 'any time')}" if dl.get("time") else ""
        lines.append(f"- {dl['task']}: {dl['deadline']}{time_str} (by {dl['source']})")

    return "\n".join(lines)
