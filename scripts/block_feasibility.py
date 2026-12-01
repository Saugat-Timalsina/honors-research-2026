import json
import csv
from collections import defaultdict, Counter
from pathlib import Path

# ----------------------------
# Paths
# ----------------------------

ROOT = Path(".")
OUT = Path("../../audit_outputs")
OUT.mkdir(parents=True, exist_ok=True)

DIALOGUE_FILES = {
    "f24": ROOT / "dialogues/f24_labeled_dialogues.jsonl",
    "s25": ROOT / "dialogues/s25_labeled_dialogues.jsonl"
}

GRADE_FILES = {
    "f24": ROOT / "scores/f24_grades_released_normalized.csv",
    "s25": ROOT / "scores/s25_grades_released_normalized.csv"
}

BLOCKS = {
    "block1": {
        "assignments": ["a1", "a2"],
        "exam": "e1"
    },
    "block2": {
        "assignments": ["a3", "a4"],
        "exam": "e2"
    },
    "block3": {
        "assignments": ["a5", "a6", "a7"],
        "exam": "e3"
    }
}

THRESHOLDS = [1, 5, 10]

# ----------------------------
# Load dialogue counts
# ----------------------------

dialogue_counts = {}
dialogue_users = {}

for semester, path in DIALOGUE_FILES.items():

    counts = defaultdict(lambda: Counter())

    with open(path, encoding="utf-8") as f:

        for line in f:

            row = json.loads(line)

            uid = row.get("userId")
            topic = row.get("topic")

            if uid and topic:
                counts[uid][topic] += 1

    dialogue_counts[semester] = counts
    dialogue_users[semester] = set(counts.keys())


# ----------------------------
# Load grades
# ----------------------------

grade_rows = {}

for semester, path in GRADE_FILES.items():

    with open(path, encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))

    grade_rows[semester] = {
        row["userId"]: row
        for row in rows
        if row.get("userId")
    }


# ----------------------------
# Helpers
# ----------------------------

def numeric(value):
    if value is None or value == "":
        return False
    try:
        float(value)
        return True
    except:
        return False


# ----------------------------
# Build linked student table
# ----------------------------

private_rows = []

summary = {
    semester: {}
    for semester in ["f24", "s25"]
}

overall_linked = 0

for semester in ["f24", "s25"]:

    linked_ids = (
        dialogue_users[semester]
        & set(grade_rows[semester].keys())
    )

    overall_linked += len(linked_ids)

    summary[semester]["linked_students"] = len(linked_ids)

    print("\n" + "=" * 70)
    print("SEMESTER:", semester)
    print("=" * 70)

    print("Linked dialogue + grade students:", len(linked_ids))

    # Check exam validity
    for exam in ["e1", "e2", "e3"]:

        valid = sum(
            numeric(grade_rows[semester][uid].get(exam))
            for uid in linked_ids
        )

        print(f"Numeric {exam} scores: {valid}/{len(linked_ids)}")

    print("\nBLOCK COVERAGE")

    for block_name, block in BLOCKS.items():

        assignments = block["assignments"]
        exam = block["exam"]

        print("\n", block_name.upper(),
              assignments,
              "→",
              exam)

        # Any interaction in block
        any_use = 0

        # Activity threshold based on total utterances in block
        threshold_counts = {
            threshold: 0
            for threshold in THRESHOLDS
        }

        # Used every assignment in the block
        all_assignments_used = 0

        for uid in linked_ids:

            assignment_counts = dialogue_counts[semester][uid]

            total_block = sum(
                assignment_counts[a]
                for a in assignments
            )

            if total_block >= 1:
                any_use += 1

            for threshold in THRESHOLDS:

                if total_block >= threshold:
                    threshold_counts[threshold] += 1

            if all(
                assignment_counts[a] >= 1
                for a in assignments
            ):
                all_assignments_used += 1

        print("Any StudyChat use:", any_use)

        for threshold in THRESHOLDS:
            print(
                f">= {threshold} utterances in block:",
                threshold_counts[threshold]
            )

        print(
            "Used StudyChat in EVERY assignment in block:",
            all_assignments_used
        )

    # ----------------------------
    # Repeated usable windows
    # ----------------------------

    print("\nREPEATED WINDOWS PER STUDENT")

    for threshold in THRESHOLDS:

        window_distribution = Counter()

        for uid in linked_ids:

            usable = 0

            for block in BLOCKS.values():

                total_block = sum(
                    dialogue_counts[semester][uid][a]
                    for a in block["assignments"]
                )

                exam = block["exam"]

                if (
                    total_block >= threshold
                    and numeric(
                        grade_rows[semester][uid].get(exam)
                    )
                ):
                    usable += 1

            window_distribution[usable] += 1

        print(f"\nThreshold = >= {threshold} utterances per block")

        for windows in range(4):
            print(
                f"{windows} usable blocks:",
                window_distribution[windows]
            )

        two_or_more = sum(
            count
            for windows, count in window_distribution.items()
            if windows >= 2
        )

        all_three = window_distribution[3]

        print(">= 2 usable blocks:", two_or_more)
        print("All 3 usable blocks:", all_three)

    # ----------------------------
    # Save private row-level file
    # ----------------------------

    for uid in sorted(linked_ids):

        counts = dialogue_counts[semester][uid]
        grades = grade_rows[semester][uid]

        row = {
            "semester": semester,
            "userId": uid
        }

        for a in [
            "a1","a2","a3","a4",
            "a5","a6","a7"
        ]:
            row[f"{a}_utterances"] = counts[a]

        row["block1_utterances"] = counts["a1"] + counts["a2"]
        row["block2_utterances"] = counts["a3"] + counts["a4"]
        row["block3_utterances"] = (
            counts["a5"] +
            counts["a6"] +
            counts["a7"]
        )

        for exam in ["e1","e2","e3"]:
            row[exam] = grades.get(exam)

        private_rows.append(row)


# ----------------------------
# Write private CSV
# ----------------------------

private_path = OUT / "block_feasibility_PRIVATE.csv"

if private_rows:

    fields = list(private_rows[0].keys())

    with open(
        private_path,
        "w",
        newline="",
        encoding="utf-8"
    ) as f:

        writer = csv.DictWriter(
            f,
            fieldnames=fields
        )

        writer.writeheader()
        writer.writerows(private_rows)


print("\n" + "=" * 70)
print("COMBINED")
print("=" * 70)

print("Total linked students:", overall_linked)

print("\nPrivate row-level file saved to:")
print(private_path)

print("\nIMPORTANT:")
print(
    "Do NOT upload block_feasibility_PRIVATE.csv to GitHub."
)

