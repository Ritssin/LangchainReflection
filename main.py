"""
LangChain agentic reflection: writer → strict reviewer → reviser (max 3 cycles).
"""

from __future__ import annotations

import argparse
import os
import sys
from dataclasses import dataclass, field
from dotenv import load_dotenv
from langchain_anthropic import ChatAnthropic
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field


MAX_REVISION_CYCLES = 3
MAX_ANSWER_SENTENCES = 10


class ReviewResult(BaseModel):
    """Structured output from the reviewer agent."""

    issues: list[str] = Field(
        description="Concise bullets on correctness, clarity, or completeness problems."
    )
    improvements: list[str] = Field(
        description="Actionable improvements aligned with each issue or gap."
    )
    review_passed: bool = Field(
        description="True only if the draft fully satisfies the user question with no material gaps."
    )


@dataclass
class CycleLog:
    cycle_index: int
    answer_text: str
    review: ReviewResult | None = None
    revised_answer: str | None = None


@dataclass
class ReflectionRun:
    user_prompt: str
    initial_answer: str
    cycles: list[CycleLog] = field(default_factory=list)
    final_answer: str = ""


def _require_api_keys() -> None:
    load_dotenv()
    if not os.getenv("OPENAI_API_KEY", "").strip():
        print(
            "Missing OPENAI_API_KEY. Set it in .env (see .env.example) or your environment.",
            file=sys.stderr,
        )
        sys.exit(1)
    if not os.getenv("ANTHROPIC_API_KEY", "").strip():
        print(
            "Missing ANTHROPIC_API_KEY. Set it in .env for the Claude reviewer (see .env.example).",
            file=sys.stderr,
        )
        sys.exit(1)


def _openai_llm(model: str | None = None, temperature: float = 0.3) -> ChatOpenAI:
    return ChatOpenAI(
        model=model or os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        temperature=temperature,
    )


def _reviewer_claude(
    model: str | None = None, temperature: float = 0.2
) -> ChatAnthropic:
    return ChatAnthropic(
        model=model or os.getenv("ANTHROPIC_MODEL", "claude-3-5-sonnet-20241022"),
        temperature=temperature,
    )


def run_reflection(
    user_prompt: str,
    model: str | None = None,
    reviewer_model: str | None = None,
) -> ReflectionRun:
    _require_api_keys()
    llm = _openai_llm(model=model)
    reviewer_base = _reviewer_claude(model=reviewer_model)

    writer_prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "You answer the user's question clearly and accurately. "
                f"Use at most {MAX_ANSWER_SENTENCES} sentences. Be concise.",
            ),
            ("human", "{question}"),
        ]
    )
    writer = writer_prompt | llm

    reviewer_system = """You are a strict technical reviewer.
Evaluate the draft answer against the user's question for:
- correctness (factual and logical accuracy),
- clarity (precise, unambiguous wording),
- completeness (all parts of the question addressed).

If the draft is fully adequate, set review_passed to true and use empty lists for issues and improvements.
Otherwise set review_passed to false and list concise issues and matching improvements (same count or clearly paired)."""

    reviewer_prompt = ChatPromptTemplate.from_messages(
        [
            ("system", reviewer_system),
            (
                "human",
                "User question:\n{question}\n\nDraft answer:\n{draft}\n\n"
                "Respond with structured review only.",
            ),
        ]
    )
    reviewer_llm = reviewer_base.with_structured_output(ReviewResult)
    reviewer = reviewer_prompt | reviewer_llm

    reviser_prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "You revise the draft to fix every listed issue and apply every improvement. "
                f"Keep the answer concise: at most {MAX_ANSWER_SENTENCES} sentences. "
                "Preserve accuracy; do not add unsupported claims.",
            ),
            (
                "human",
                "User question:\n{question}\n\nCurrent draft:\n{draft}\n\n"
                "Issues:\n{issues}\n\nImprovements:\n{improvements}\n\n"
                "Output only the revised answer.",
            ),
        ]
    )
    reviser = reviser_prompt | llm

    initial = writer.invoke({"question": user_prompt})
    current = (initial.content or "").strip()
    run = ReflectionRun(user_prompt=user_prompt, initial_answer=current, final_answer=current)

    for cycle in range(1, MAX_REVISION_CYCLES + 1):
        review: ReviewResult = reviewer.invoke({"question": user_prompt, "draft": current})
        log = CycleLog(cycle_index=cycle, answer_text=current, review=review)
        run.cycles.append(log)

        if review.review_passed or (not review.issues and not review.improvements):
            run.final_answer = current
            return run

        issues_block = "\n".join(f"- {i}" for i in review.issues) or "(none listed)"
        improvements_block = "\n".join(f"- {i}" for i in review.improvements) or "(none listed)"
        revised = reviser.invoke(
            {
                "question": user_prompt,
                "draft": current,
                "issues": issues_block,
                "improvements": improvements_block,
            }
        )
        revised_text = (revised.content or "").strip()
        log.revised_answer = revised_text
        current = revised_text
        run.final_answer = current

    return run


def format_report(run: ReflectionRun) -> str:
    lines: list[str] = []
    lines.append("=" * 72)
    lines.append("AGENTIC REFLECTION REPORT")
    lines.append("=" * 72)
    lines.append("")
    lines.append("USER PROMPT")
    lines.append("-" * 72)
    lines.append(run.user_prompt.strip())
    lines.append("")
    lines.append("INITIAL ANSWER (writer)")
    lines.append("-" * 72)
    lines.append(run.initial_answer)
    lines.append("")

    for log in run.cycles:
        lines.append(f"CYCLE {log.cycle_index} — REVIEWER (Claude)")
        lines.append("-" * 72)
        if log.review:
            r = log.review
            lines.append(f"Review passed: {r.review_passed}")
            lines.append("")
            lines.append("Issues:")
            if r.issues:
                for item in r.issues:
                    lines.append(f"  • {item}")
            else:
                lines.append("  (none)")
            lines.append("")
            lines.append("Possible improvements:")
            if r.improvements:
                for item in r.improvements:
                    lines.append(f"  • {item}")
            else:
                lines.append("  (none)")
        lines.append("")
        if log.revised_answer is not None:
            lines.append(f"CYCLE {log.cycle_index} — REVISED ANSWER")
            lines.append("-" * 72)
            lines.append(log.revised_answer)
            lines.append("")

    lines.append("FINAL RESPONSE")
    lines.append("-" * 72)
    lines.append(run.final_answer)
    lines.append("")
    lines.append("=" * 72)
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="LangChain agentic reflection demo.")
    parser.add_argument(
        "prompt",
        nargs="?",
        default=(
            "Explain what agentic reflection means in LLM systems in one short overview, "
            "including why a separate critic or reviewer model is useful."
        ),
        help="User question (default: built-in demo prompt).",
    )
    parser.add_argument(
        "--model",
        default=None,
        help="OpenAI model for writer/reviser (default: gpt-4o-mini or OPENAI_MODEL env).",
    )
    parser.add_argument(
        "--reviewer-model",
        default=None,
        help="Anthropic Claude model for reviewer (default: claude-3-5-sonnet-20241022 or ANTHROPIC_MODEL env).",
    )
    args = parser.parse_args()

    run = run_reflection(
        args.prompt.strip(),
        model=args.model,
        reviewer_model=args.reviewer_model,
    )
    print(format_report(run))


if __name__ == "__main__":
    main()
