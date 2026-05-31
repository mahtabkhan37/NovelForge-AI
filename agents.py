"""
agents.py  –  NovelForge AI  –  Multi-Agent Backend
Implements all five pipeline agents (A–E) plus utility helpers.
All API calls are wrapped with tenacity retry logic for free-tier resilience.
"""

from __future__ import annotations

import json
import re
import time
import logging
from typing import Generator, Optional

import google.generativeai as genai
from groq import Groq
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
    before_sleep_log,
)

import config

# ─── Logging ──────────────────────────────────────────────────────────────────

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("NovelForge")

# ─── Module-Level Client Singletons (initialised lazily) ─────────────────────

_gemini_initialized: bool = False
_groq_client: Optional[Groq] = None


def init_clients(gemini_key: str, groq_key: str) -> None:
    """Configure API clients. Must be called before running any agent."""
    global _gemini_initialized, _groq_client
    genai.configure(api_key=gemini_key.strip())
    _gemini_initialized = True
    _groq_client = Groq(api_key=groq_key.strip())


def _get_groq() -> Groq:
    if _groq_client is None:
        raise RuntimeError("Groq client not initialised. Call init_clients() first.")
    return _groq_client


# ─── Retry Decorator Factory ──────────────────────────────────────────────────

def _make_retry_decorator():
    return retry(
        stop=stop_after_attempt(config.MAX_RETRIES),
        wait=wait_exponential(
            multiplier=2,
            min=config.RETRY_WAIT_MIN,
            max=config.RETRY_WAIT_MAX,
        ),
        retry=retry_if_exception_type(Exception),
        before_sleep=before_sleep_log(logger, logging.WARNING),
        reraise=True,
    )


_gemini_retry = _make_retry_decorator()
_groq_retry   = _make_retry_decorator()


# ─── Low-Level API Wrappers ───────────────────────────────────────────────────

@_gemini_retry
def _call_gemini(
    model_name: str,
    system_instruction: str,
    user_prompt: str,
    generation_config: dict,
) -> str:
    """Call a Gemini model and return the raw text response."""
    model = genai.GenerativeModel(
        model_name=model_name,
        system_instruction=system_instruction,
        generation_config=genai.types.GenerationConfig(**generation_config),
    )
    response = model.generate_content(user_prompt)
    return response.text.strip()


@_groq_retry
def _call_groq(system_prompt: str, user_prompt: str, config_dict: dict) -> str:
    """Call Groq LLaMA and return the raw text response."""
    client = _get_groq()
    completion = client.chat.completions.create(
        model=config.GROQ_MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user",   "content": user_prompt},
        ],
        **config_dict,
    )
    return completion.choices[0].message.content.strip()


# ─── JSON Sanitiser ───────────────────────────────────────────────────────────

def _parse_json_safe(raw: str) -> dict | list:
    """
    Strip optional markdown fences and parse JSON.
    Returns parsed object or raises ValueError with descriptive message.
    """
    # Remove ```json ... ``` or ``` ... ``` fences if present
    cleaned = re.sub(r"^```(?:json)?\s*", "", raw.strip(), flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned.strip())
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError as e:
        raise ValueError(
            f"JSON parse failed: {e}\n\nRaw response snippet:\n{raw[:500]}"
        ) from e


# ─── XML Tag Extractor ────────────────────────────────────────────────────────

def _extract_xml_block(text: str, tag: str) -> str:
    """
    Extract the content between <tag> ... </tag>.
    Falls back to the entire text if tags are absent (graceful degradation).
    """
    pattern = rf"<{tag}>(.*?)</{tag}>"
    match = re.search(pattern, text, re.DOTALL)
    if match:
        return match.group(1).strip()
    logger.warning("XML tag <%s> not found in response. Using full text.", tag)
    return text.strip()


# ─── Continuity Guardrail ─────────────────────────────────────────────────────

def extract_trailing_context(full_manuscript: str, word_limit: int = config.CONTEXT_WINDOW_WORDS) -> str:
    """
    Return the last `word_limit` words from the accumulated manuscript.
    This is injected as <previous_chapter_context> into each new chapter prompt.
    """
    if not full_manuscript.strip():
        return ""
    words = full_manuscript.split()
    if len(words) <= word_limit:
        return full_manuscript
    return " ".join(words[-word_limit:])


def build_context_block(trailing_text: str) -> str:
    """Wrap trailing context in the XML template defined in config."""
    if not trailing_text.strip():
        return ""
    word_count = len(trailing_text.split())
    return config.AGENT_C_CONTEXT_TEMPLATE.format(
        word_count=word_count,
        trailing_text=trailing_text,
    )


# ─── Agent A  –  Outline Parser ───────────────────────────────────────────────

def agent_a_parse_outline(outline: str) -> list[dict]:
    """
    Parse a free-form outline string into a list of chapter dicts.
    Returns a validated list; raises ValueError on failure.
    """
    prompt = config.AGENT_A_PROMPT.format(outline=outline)
    raw = _call_gemini(
        model_name=config.GEMINI_FAST_MODEL,
        system_instruction=config.AGENT_A_SYSTEM,
        user_prompt=prompt,
        generation_config=config.GEMINI_FLASH_CONFIG,
    )
    parsed = _parse_json_safe(raw)
    if not isinstance(parsed, list):
        raise ValueError(f"Agent A expected a JSON array, got: {type(parsed)}")
    # Validate minimal required keys
    for i, chapter in enumerate(parsed):
        for key in ("chapter_number", "chapter_title", "plot_points"):
            if key not in chapter:
                raise ValueError(f"Agent A: chapter {i} missing key '{key}'")
    return parsed


# ─── Agent B  –  Scene Brief Creator ─────────────────────────────────────────

def agent_b_create_scene_brief(chapter_json: dict) -> dict:
    """
    Transform a single chapter dict into a rich scene brief dict.
    Returns a validated dict; raises ValueError on failure.
    """
    chapter_str = json.dumps(chapter_json, indent=2)
    prompt = config.AGENT_B_PROMPT.format(chapter_json=chapter_str)
    raw = _call_gemini(
        model_name=config.GEMINI_FAST_MODEL,
        system_instruction=config.AGENT_B_SYSTEM,
        user_prompt=prompt,
        generation_config=config.GEMINI_FLASH_CONFIG,
    )
    parsed = _parse_json_safe(raw)
    if not isinstance(parsed, dict):
        raise ValueError(f"Agent B expected a JSON object, got: {type(parsed)}")
    for key in ("pov_character", "scene_sequence", "chapter_climax", "closing_image"):
        if key not in parsed:
            raise ValueError(f"Agent B: scene brief missing key '{key}'")
    return parsed


# ─── Agent C  –  Creative Writer ─────────────────────────────────────────────

def agent_c_write_chapter(
    scene_brief: dict,
    chapter_number: int,
    chapter_title: str,
    target_words: int,
    trailing_context: str,
) -> str:
    """
    Generate a full chapter draft.
    Returns the raw chapter text (already stripped of XML wrapper).
    """
    context_block = build_context_block(trailing_context)
    brief_str = json.dumps(scene_brief, indent=2)
    prompt = config.AGENT_C_PROMPT.format(
        target_words=target_words,
        scene_brief=brief_str,
        context_block=context_block,
        chapter_number=chapter_number,
        chapter_title=chapter_title,
    )
    raw = _call_gemini(
        model_name=config.GEMINI_PRO_MODEL,
        system_instruction=config.AGENT_C_SYSTEM,
        user_prompt=prompt,
        generation_config=config.GEMINI_PRO_CONFIG,
    )
    return _extract_xml_block(raw, "chapter_draft")


# ─── Agent D  –  The Critic ───────────────────────────────────────────────────

def agent_d_critique(draft: str) -> dict:
    """
    Run editorial critique on a chapter draft.
    Returns a parsed improvement matrix dict.
    """
    prompt = config.AGENT_D_PROMPT.format(draft=draft)
    raw = _call_groq(
        system_prompt=config.AGENT_D_SYSTEM,
        user_prompt=prompt,
        config_dict=config.GROQ_CONFIG,
    )
    parsed = _parse_json_safe(raw)
    if not isinstance(parsed, dict):
        raise ValueError(f"Agent D expected a JSON object, got: {type(parsed)}")
    return parsed


# ─── Agent E  –  The Executioner ─────────────────────────────────────────────

def agent_e_rewrite(draft: str, critique: dict, chapter_heading: str) -> str:
    """
    Execute targeted rewrite based on critique matrix.
    Returns the final polished chapter text.
    """
    critique_str = json.dumps(critique, indent=2)
    prompt = config.AGENT_E_PROMPT.format(
        draft=draft,
        critique=critique_str,
        chapter_heading=chapter_heading,
    )
    raw = _call_gemini(
        model_name=config.GEMINI_FAST_MODEL,
        system_instruction=config.AGENT_E_SYSTEM,
        user_prompt=prompt,
        generation_config=config.GEMINI_FLASH_CONFIG,
    )
    return _extract_xml_block(raw, "final_chapter")


# ─── Full Chapter Pipeline ────────────────────────────────────────────────────

def run_chapter_pipeline(
    chapter_data: dict,
    full_manuscript: str,
    words_per_chapter: int,
    log_fn,
) -> tuple[str, dict]:
    """
    Orchestrates agents B → C → D → E for one chapter.

    Args:
        chapter_data      : Parsed chapter JSON from Agent A
        full_manuscript   : The accumulated novel text so far
        words_per_chapter : Target word count per chapter
        log_fn            : Callable(str) for streaming status logs to the UI

    Returns:
        (final_chapter_text, critique_matrix)
    """
    num   = chapter_data["chapter_number"]
    title = chapter_data["chapter_title"]
    heading = f"## Chapter {num}: {title}"

    # ── Agent B ──────────────────────────────────────────────────────────────
    log_fn(f"  🎬 Agent B: Building scene brief for Chapter {num}…")
    scene_brief = agent_b_create_scene_brief(chapter_data)
    log_fn(f"  ✅ Scene brief ready. POV: {scene_brief.get('pov_character', 'N/A')}")

    # ── Continuity context ───────────────────────────────────────────────────
    trailing = extract_trailing_context(full_manuscript)
    if trailing:
        log_fn(f"  🔗 Injecting {config.CONTEXT_WINDOW_WORDS}-word continuity context…")
    else:
        log_fn(f"  📖 No prior context (this is the opening chapter).")

    # ── Agent C ──────────────────────────────────────────────────────────────
    log_fn(f"  ✍️  Agent C: Writing Chapter {num} (~{words_per_chapter} words)…")
    draft = agent_c_write_chapter(
        scene_brief=scene_brief,
        chapter_number=num,
        chapter_title=title,
        target_words=words_per_chapter,
        trailing_context=trailing,
    )
    actual_words = len(draft.split())
    log_fn(f"  ✅ Draft complete. Word count: {actual_words:,}")

    # ── Agent D ──────────────────────────────────────────────────────────────
    log_fn(f"  🔍 Agent D (Critic): Reviewing Chapter {num}…")
    critique = agent_d_critique(draft)
    grade = critique.get("overall_grade", "N/A")
    priority = critique.get("rewrite_priority", "N/A")
    issue_count = len(critique.get("critical_issues", []))
    log_fn(f"  ✅ Critique complete. Grade: {grade} | Priority: {priority} | Issues: {issue_count}")

    # ── Agent E ──────────────────────────────────────────────────────────────
    log_fn(f"  ⚡ Agent E (Executioner): Rewriting Chapter {num} based on critique…")
    final = agent_e_rewrite(
        draft=draft,
        critique=critique,
        chapter_heading=heading,
    )
    final_words = len(final.split())
    log_fn(f"  ✅ Final chapter ready. Word count: {final_words:,}")

    return final, critique


# ─── Full Novel Pipeline ──────────────────────────────────────────────────────

def run_novel_pipeline(
    gemini_key: str,
    groq_key: str,
    outline: str,
    words_per_chapter: int,
    log_fn,
) -> Generator[tuple[str, str, str], None, None]:
    """
    Top-level generator that orchestrates the full novel pipeline.

    Yields (status_log, partial_manuscript, critique_report) after each chapter.

    Args:
        gemini_key        : Google AI Studio API key
        groq_key          : Groq API key
        outline           : Raw text outline from user
        words_per_chapter : Target word count per chapter
        log_fn            : External callable to append to a log string

    Yields:
        (accumulated_log, accumulated_manuscript, critique_report_md)
    """
    # ── Validate inputs ───────────────────────────────────────────────────────
    if not gemini_key.strip():
        raise ValueError("Gemini API key is missing. Enter it in the sidebar.")
    if not groq_key.strip():
        raise ValueError("Groq API key is missing. Enter it in the sidebar.")
    if not outline.strip():
        raise ValueError("Outline is empty. Please provide a story outline.")
    if words_per_chapter < 300:
        raise ValueError("words_per_chapter must be ≥ 300.")

    # ── Initialise API clients ────────────────────────────────────────────────
    log_fn("🔑 Initialising API clients…")
    init_clients(gemini_key, groq_key)
    log_fn("✅ Clients ready.\n")

    # ── Agent A: Parse outline ────────────────────────────────────────────────
    log_fn("📋 Agent A: Parsing outline into chapter structure…")
    chapters = agent_a_parse_outline(outline)
    total = len(chapters)
    log_fn(f"✅ Outline parsed. {total} chapter(s) detected.\n")

    manuscript   = ""
    critiques_md = "# NovelForge Critique Report\n\n"

    for idx, chapter_data in enumerate(chapters, start=1):
        num   = chapter_data.get("chapter_number", idx)
        title = chapter_data.get("chapter_title", f"Chapter {num}")
        log_fn(f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
        log_fn(f"📚 Chapter {num} / {total}: \"{title}\"")
        log_fn(f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")

        try:
            final_text, critique = run_chapter_pipeline(
                chapter_data=chapter_data,
                full_manuscript=manuscript,
                words_per_chapter=words_per_chapter,
                log_fn=log_fn,
            )
        except Exception as exc:
            error_msg = (
                f"\n\n⚠️  ERROR on Chapter {num}: {exc}\n"
                "The pipeline will attempt to continue with the next chapter.\n\n"
            )
            log_fn(error_msg)
            # Emit a placeholder so the user can see the gap
            final_text = f"## Chapter {num}: {title}\n\n[Generation failed – see error log.]\n"
            critique   = {}

        manuscript += f"\n\n{final_text}\n"

        # Append critique to report
        critiques_md += f"## Chapter {num}: {title}\n\n"
        critiques_md += f"- **Grade**: {critique.get('overall_grade', 'N/A')}\n"
        critiques_md += f"- **Rewrite Priority**: {critique.get('rewrite_priority', 'N/A')}\n"
        critiques_md += f"- **Issues Found**: {len(critique.get('critical_issues', []))}\n"
        strengths = critique.get("primary_strengths", [])
        if strengths:
            critiques_md += "- **Strengths**:\n"
            for s in strengths:
                critiques_md += f"  - {s}\n"
        critiques_md += "\n"

        total_words = len(manuscript.split())
        log_fn(f"\n📊 Manuscript total so far: {total_words:,} words\n")

        yield manuscript.strip(), critiques_md

    log_fn("\n🎉 Novel generation complete!")
    log_fn(f"📖 Final manuscript: {len(manuscript.split()):,} words across {total} chapters.")
