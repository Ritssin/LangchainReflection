# LangchainReflection

A small [LangChain](https://python.langchain.com/) demo of **agentic reflection**: one chain drafts a concise answer, a second chain acts as a **strict reviewer** (correctness, clarity, completeness), and a third chain **revises** the draft using the reviewer’s issues and improvement suggestions. Revision repeats until the reviewer is satisfied or until **three** review–revise cycles complete.

Repository: [https://github.com/Ritssin/LangchainReflection](https://github.com/Ritssin/LangchainReflection)

## What this project shows

1. **Writer** — Takes the user prompt and returns an answer limited to **at most 10 sentences**.
2. **Reviewer** — Structured output (`issues`, `improvements`, `review_passed`) critiquing the draft.
3. **Reviser** — Applies the listed issues and improvements; output stays within the same sentence cap.
4. **Loop** — Up to **3** cycles of review → (if needed) revise. The printed **report** includes the initial answer, each cycle’s issues and improvements, any revised text, and the **final** answer.

## Requirements

- Python 3.10+
- An [OpenAI](https://platform.openai.com/) API key

## Setup

1. Clone the repository:

   ```bash
   git clone https://github.com/Ritssin/LangchainReflection.git
   cd LangchainReflection
   ```

2. Create a virtual environment (recommended):

   ```bash
   python -m venv .venv
   .venv\Scripts\activate
   ```

3. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

4. Configure the API key:

   - Copy `.env.example` to `.env`.
   - Set `OPENAI_API_KEY` to your key.

   On Windows (PowerShell):

   ```powershell
   copy .env.example .env
   ```

   Then edit `.env` and paste your key after `OPENAI_API_KEY=`.

   Optional: set `OPENAI_MODEL` in `.env` to override the default model (`gpt-4o-mini`).

## Run

Default demo (built-in prompt about agentic reflection):

```bash
python main.py
```

Custom question:

```bash
python main.py "What is the capital of France and one fact about it?"
```

Optional model flag:

```bash
python main.py "Your question here" --model gpt-4o
```

The program prints a single **report** block: user prompt, **initial answer**, for each cycle the reviewer’s **issues** and **possible improvements** (and the **revised answer** when a revision ran), then the **final response**.

## Project layout

| File | Purpose |
|------|---------|
| `main.py` | Writer, reviewer (structured), reviser, loop, CLI, report formatting |
| `requirements.txt` | Python dependencies |
| `.env` | Local secrets (not committed); create from `.env.example` |
| `.env.example` | Template for environment variables |
| `.gitignore` | Ignores `.env`, virtualenvs, caches |

## Design notes

- The **reviewer** uses Pydantic **structured output** so issues and improvements are machine-readable and passed cleanly into the reviser.
- **Early exit**: if `review_passed` is true or both issue and improvement lists are empty, no further revisions run.
- After **three** cycles, the last revised (or last reviewed) answer is the **final** answer, even if the reviewer would still want changes—this caps cost and latency.

## License

Use and modify freely for learning and demos.
