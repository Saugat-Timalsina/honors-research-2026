import json
import csv
from collections import Counter, defaultdict

files = {
    "f24": "dialogues/f24_labeled_dialogues.jsonl",
    "s25": "dialogues/s25_labeled_dialogues.jsonl"
}

semester_data = {}

for semester, file in files.items():

    users = Counter()
    chats = set()
    topics = Counter()
    labels = Counter()
    semester_field = Counter()
    user_topics = defaultdict(Counter)

    rows = 0
    bad_json = 0

    with open(file, encoding="utf-8") as f:

        for line in f:

            try:
                row = json.loads(line)
            except:
                bad_json += 1
                continue

            rows += 1

            uid = row.get("userId")
            chat = row.get("chatId")
            topic = row.get("topic")
            sem_field = row.get("semester")

            if uid:
                users[uid] += 1

            if chat:
                chats.add(chat)

            if topic:
                topics[topic] += 1

            semester_field[str(sem_field)] += 1

            label = row.get("llm_label")

            if isinstance(label, dict):
                label = label.get("label")

            if label:
                labels[label] += 1

            if uid and topic:
                user_topics[uid][topic] += 1

    semester_data[semester] = {
        "users": set(users),
        "user_topics": user_topics
    }

    print("\n" + "=" * 60)
    print("SEMESTER:", semester)
    print("=" * 60)

    print("Dialogue rows:", rows)
    print("Unique students:", len(users))
    print("Unique chats:", len(chats))
    print("Bad JSON lines:", bad_json)

    print("\nTopic counts:")
    for topic, count in sorted(topics.items()):
        print(topic, count)

    print("\nSemester-field values:")
    print(dict(semester_field))

    print("\nTop 15 dialogue labels:")
    for label, count in labels.most_common(15):
        print(count, label)

    print("\nStudents using StudyChat across assignments:")

    for threshold in range(1, 8):

        n = sum(
            len([a for a,c in assignments.items() if c > 0]) >= threshold
            for assignments in user_topics.values()
        )

        print(f">= {threshold} assignments: {n}")


print("\n" + "=" * 60)
print("GRADE LINKAGE")
print("=" * 60)

for semester, gradefile in [
    ("f24", "scores/f24_grades_released_normalized.csv"),
    ("s25", "scores/s25_grades_released_normalized.csv")
]:

    with open(gradefile, encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))

    grade_ids = {
        r["userId"]
        for r in rows
        if r.get("userId")
    }

    dialogue_ids = semester_data[semester]["users"]

    overlap = grade_ids & dialogue_ids

    print("\n", semester)

    print("Students in grade file:", len(grade_ids))
    print("Students in dialogue data:", len(dialogue_ids))
    print("Students with BOTH:", len(overlap))


    for exam in ["e1", "e2", "e3"]:

        with_exam = {
            r["userId"]
            for r in rows
            if r.get("userId") in overlap
            and r.get(exam) not in [None, ""]
        }

        print(f"Dialogue + {exam} score:", len(with_exam))


print("\n" + "=" * 60)
print("CROSS-SEMESTER CHECK")
print("=" * 60)

both = semester_data["f24"]["users"] & semester_data["s25"]["users"]

print("Same userId appearing in both semesters:", len(both))

