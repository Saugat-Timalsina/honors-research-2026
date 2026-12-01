# StudyChat dataset

The honors project uses the Fall 2024 and Spring 2025 StudyChat release. Hugging Face lists this dataset as gated. Sign in and follow the publisher’s access prompt on the [StudyChat dataset page](https://huggingface.co/datasets/wmcnicho/StudyChat).

The December feasibility audit used revision `24d7987d9fbb30d9da12acc53455a10f1cdd2d7f`. After obtaining access, open the [exact release used for the audit](https://huggingface.co/datasets/wmcnicho/StudyChat/tree/24d7987d9fbb30d9da12acc53455a10f1cdd2d7f). Keep its directory structure under `data/StudyChat/` in a local checkout.

The semester and block scripts use the two semester-specific JSONL files under `dialogues/` and the two normalized grade CSVs under `scores/`. The general inventory script also inspects the other release resources.

Hunter McNichols, Fareya Ikram, and Andrew Lan. *The StudyChat Dataset: Analyzing Student Dialogues With ChatGPT in an Artificial Intelligence Course*. LAK 2026, pp. 53–63. The dataset card specifies research or educational use and identifies the [CC BY 4.0 license](https://creativecommons.org/licenses/by/4.0/).
