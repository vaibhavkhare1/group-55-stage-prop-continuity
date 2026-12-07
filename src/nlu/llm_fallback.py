"""Optional local-model fallback for INTENT ONLY.

The model may only choose one label from a fixed list. It never produces slots, ids, SQL
or figures; slot filling stays rule-based and every result is validated as a ResolvedRequest.
If Ollama is down or answers anything unexpected, the caller gets None and asks the user.
"""
import json

from src import config
from src.contracts import Intent

PROMPT = (
    "You classify messages for a stage-production continuity assistant. "
    "Choose exactly one intent from this list: {labels}. "
    'Reply with JSON only, like {{"intent": "<label>"}}. If none fits, use "none".'
)


def classify_intent(utterance: str):
    """Return an Intent, or None (unknown, model unavailable, or invalid output)."""
    try:
        import ollama

        client = ollama.Client(host=config.ollama_host(), timeout=15)
        labels = ", ".join(i.value for i in Intent)
        resp = client.chat(model=config.ollama_model(), format="json", options={"temperature": 0},
                           messages=[{"role": "system", "content": PROMPT.format(labels=labels)},
                                     {"role": "user", "content": utterance}])
        label = json.loads(resp["message"]["content"]).get("intent")
        return Intent(label) if label in {i.value for i in Intent} else None
    except Exception:
        return None
