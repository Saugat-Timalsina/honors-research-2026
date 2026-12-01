import json

file = "dialogues/f24_labeled_dialogues.jsonl"

with open(file, encoding="utf-8") as f:
    row = json.loads(next(f))

print("FIELDS:")
for key in row:
    print("-", key)

print("\nEXAMPLE METADATA:")
for key in [
    "userId",
    "chatId",
    "topic",
    "semester",
    "timestamp",
    "interactionCount",
    "chatTotalInteractionCount",
    "llm_label"
]:
    print(f"{key}: {row.get(key)}")
