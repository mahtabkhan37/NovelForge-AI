"""
app.py  –  NovelForge AI  –  Primary Entry Point
Mobile-optimised Gradio interface wrapping the 5-agent novel writing pipeline.
Designed for zero-install cloud deployment on Hugging Face Spaces (Gradio SDK).
"""

from __future__ import annotations

import os
import time
import threading
import traceback
from pathlib import Path
from typing import Generator

import gradio as gr

from agents import run_novel_pipeline

# ─── Load CSS ─────────────────────────────────────────────────────────────────

CSS_PATH = Path(__file__).parent / "theme.css"
CUSTOM_CSS = CSS_PATH.read_text(encoding="utf-8") if CSS_PATH.exists() else ""

# ─── Example Outline ──────────────────────────────────────────────────────────

EXAMPLE_OUTLINE = """Chapter 1: The Arrival
- Protagonist Asha (28, climate scientist) arrives in the flooded coastal city of New Meridian aboard the last operating ferry
- She witnesses the stark divide between the elevated "Skyway" districts of the wealthy and the flooded lower wards
- A suspicious official confiscates her research drives at the docks under dubious emergency law
- She meets Cai, a teenage courier who knows the city's illegal underwater routes
- Ends on: Asha standing at the edge of the pier at night, staring at the faint glow beneath the floodwater

Chapter 2: The Drowned Archive
- Cai leads Asha through submerged streets via inflatable rafts to an old university library still partially above water
- They discover the library's underground floors are now a black market data repository
- Asha finds a cache of her own stolen research — timestamped before she even began it — suggesting someone knew her findings in advance
- A confrontation with the archive's armoured keeper, Madame Oshu, who offers to trade the drives for a favour
- Ends on: Asha agreeing to the trade, realising she has just become part of the city's grey economy"""

# ─── Shared State for Log Streaming ──────────────────────────────────────────

class StreamBuffer:
    """Thread-safe string buffer for real-time log streaming."""

    def __init__(self):
        self._lines: list[str] = []
        self._lock  = threading.Lock()

    def append(self, line: str) -> None:
        with self._lock:
            self._lines.append(line)

    def get_all(self) -> str:
        with self._lock:
            return "\n".join(self._lines)

    def clear(self) -> None:
        with self._lock:
            self._lines.clear()


# ─── Generation Runner ────────────────────────────────────────────────────────

def generate_novel(
    gemini_key: str,
    groq_key: str,
    outline: str,
    words_per_chapter: int,
) -> Generator[tuple[str, str, str], None, None]:
    """
    Gradio generator function. Yields (log_text, manuscript_text, critique_text).
    Called by the Gradio .click() event with live streaming.
    """

    buf = StreamBuffer()
    buf.clear()

    # ── Input validation (fast-fail with user-friendly messages) ──────────────
    if not gemini_key or not gemini_key.strip():
        yield (
            "❌ ERROR: Google Gemini API key is empty.\n"
            "Get a free key from: https://aistudio.google.com/app/apikey",
            "",
            "",
        )
        return

    if not groq_key or not groq_key.strip():
        yield (
            "❌ ERROR: Groq API key is empty.\n"
            "Get a free key from: https://console.groq.com",
            "",
            "",
        )
        return

    if not outline or not outline.strip():
        yield (
            "❌ ERROR: Outline is empty.\n"
            "Please enter your story outline in the text box.",
            "",
            "",
        )
        return

    words_per_chapter = max(300, int(words_per_chapter or 1200))

    # ── Start the pipeline ────────────────────────────────────────────────────
    manuscript = ""
    critiques  = ""

    try:
        pipeline = run_novel_pipeline(
            gemini_key=gemini_key,
            groq_key=groq_key,
            outline=outline,
            words_per_chapter=words_per_chapter,
            log_fn=buf.append,
        )

        for manuscript, critiques in pipeline:
            # Yield current state after each chapter finishes
            yield buf.get_all(), manuscript, critiques

        # Final yield
        buf.append("\n✨ All done. Your manuscript is ready below.")
        yield buf.get_all(), manuscript, critiques

    except Exception as exc:
        tb = traceback.format_exc()
        error_block = (
            f"\n\n❌ PIPELINE ERROR\n"
            f"{'─' * 40}\n"
            f"{exc}\n\n"
            f"Full traceback:\n{tb}"
        )
        buf.append(error_block)
        yield buf.get_all(), manuscript or "[No manuscript generated — see error log.]", critiques


# ─── UI Build ─────────────────────────────────────────────────────────────────

def build_ui() -> gr.Blocks:
    """Construct and return the Gradio Blocks application."""

    with gr.Blocks(
        css=CUSTOM_CSS,
        title="NovelForge AI",
        theme=gr.themes.Base(
            primary_hue=gr.themes.colors.amber,
            neutral_hue=gr.themes.colors.stone,
            font=[gr.themes.GoogleFont("Source Serif 4"), "Georgia", "serif"],
        ),
    ) as app:

        # ── Header ────────────────────────────────────────────────────────────
        gr.HTML("""
        <div class="novel-header">
          <h1>⚜ NovelForge AI ⚜</h1>
          <p>5-Agent Cloud Novel Writing System · Powered by Gemini & LLaMA 3</p>
        </div>
        """)

        # ── Main Layout ───────────────────────────────────────────────────────
        with gr.Column(elem_classes=["main-content"]):

            # ── API Keys Section ──────────────────────────────────────────────
            gr.HTML('<span class="section-label">🔑 API Credentials</span>')
            with gr.Row(equal_height=True):
                gemini_key_input = gr.Textbox(
                    label="Google Gemini API Key",
                    placeholder="AIza…",
                    type="password",
                    scale=1,
                    info="Free at aistudio.google.com/app/apikey",
                )
                groq_key_input = gr.Textbox(
                    label="Groq API Key",
                    placeholder="gsk_…",
                    type="password",
                    scale=1,
                    info="Free at console.groq.com",
                )

            gr.HTML('<div style="height:16px"></div>')

            # ── Outline Section ───────────────────────────────────────────────
            gr.HTML('<span class="section-label">📖 Story Outline</span>')
            outline_input = gr.Textbox(
                label="",
                placeholder=(
                    "Describe your chapters here. Example:\n\n"
                    "Chapter 1: The Beginning\n"
                    "- Character X arrives in city Y\n"
                    "- Meets Z, discovers ...\n"
                    "- Ends on: ...\n\n"
                    "Chapter 2: Rising Tension\n"
                    "- ..."
                ),
                lines=12,
                max_lines=30,
                elem_classes=["manuscript-box"],
                value=EXAMPLE_OUTLINE,
            )

            gr.HTML('<div style="height:16px"></div>')

            # ── Generation Settings ───────────────────────────────────────────
            gr.HTML('<span class="section-label">⚙️ Generation Settings</span>')
            with gr.Row():
                words_input = gr.Number(
                    label="Target Words Per Chapter",
                    value=1200,
                    minimum=300,
                    maximum=5000,
                    step=100,
                    scale=1,
                    info="Recommended: 1000–2000 for free-tier limits",
                )

            gr.HTML('<div style="height:20px"></div>')

            # ── Generate Button ───────────────────────────────────────────────
            generate_btn = gr.Button(
                "⚡ Generate Novel",
                variant="primary",
                elem_classes=["generate-btn"],
                size="lg",
            )

            # ── Agent Pipeline Visual ─────────────────────────────────────────
            gr.HTML("""
            <div style="margin: 20px 0 8px; padding: 14px 16px;
                        background: rgba(201,151,44,0.06);
                        border: 1px solid rgba(201,151,44,0.2);
                        border-radius: 10px;">
              <div style="font-size:0.72rem; text-transform:uppercase;
                          letter-spacing:0.1em; color:#8a7f72; margin-bottom:10px;
                          font-weight:600;">
                🤖 Agent Pipeline
              </div>
              <div style="display:flex; flex-wrap:wrap; gap:8px; align-items:center;">
                <span style="background:#1e2d1a; color:#6dbf8a; padding:5px 10px;
                             border-radius:20px; font-size:0.75rem; font-weight:600;">
                  A · Outline Parser
                </span>
                <span style="color:#c9972c; font-size:0.8rem;">→</span>
                <span style="background:#1e2d1a; color:#6dbf8a; padding:5px 10px;
                             border-radius:20px; font-size:0.75rem; font-weight:600;">
                  B · Scene Brief
                </span>
                <span style="color:#c9972c; font-size:0.8rem;">→</span>
                <span style="background:#1e2d1a; color:#6dbf8a; padding:5px 10px;
                             border-radius:20px; font-size:0.75rem; font-weight:600;">
                  C · Creative Write
                </span>
                <span style="color:#c9972c; font-size:0.8rem;">→</span>
                <span style="background:#1e2d1a; color:#6dbf8a; padding:5px 10px;
                             border-radius:20px; font-size:0.75rem; font-weight:600;">
                  D · Critic (LLaMA)
                </span>
                <span style="color:#c9972c; font-size:0.8rem;">→</span>
                <span style="background:#1e2d1a; color:#6dbf8a; padding:5px 10px;
                             border-radius:20px; font-size:0.75rem; font-weight:600;">
                  E · Executioner
                </span>
              </div>
            </div>
            """)

            # ── Execution Log ─────────────────────────────────────────────────
            gr.HTML('<span class="section-label" style="margin-top:16px;">📡 Live Execution Log</span>')
            log_output = gr.Textbox(
                label="",
                placeholder="Execution log will appear here once generation starts…",
                lines=14,
                max_lines=40,
                interactive=False,
                elem_classes=["log-box"],
                show_copy_button=True,
            )

            # ── Results Tabs ──────────────────────────────────────────────────
            gr.HTML('<span class="section-label" style="margin-top:20px;">📚 Results</span>')
            with gr.Tabs():
                with gr.Tab("📜 Manuscript"):
                    manuscript_output = gr.Textbox(
                        label="",
                        placeholder=(
                            "Your generated novel will appear here chapter by chapter…\n\n"
                            "Chapters are added in real-time as each one completes."
                        ),
                        lines=28,
                        max_lines=200,
                        interactive=False,
                        elem_classes=["manuscript-box"],
                        show_copy_button=True,
                    )

                with gr.Tab("🔍 Critique Report"):
                    critique_output = gr.Textbox(
                        label="",
                        placeholder=(
                            "The AI Critic's analysis of each chapter will appear here.\n\n"
                            "Includes: grade, issue count, strengths, and rewrite priority."
                        ),
                        lines=20,
                        max_lines=120,
                        interactive=False,
                        elem_classes=["critique-box"],
                        show_copy_button=True,
                    )

            # ── How-to accordion ─────────────────────────────────────────────
            with gr.Accordion("📖 How to use NovelForge AI", open=False):
                gr.Markdown("""
### Quick Start

1. **Get your free API keys:**
   - **Gemini**: Visit [aistudio.google.com/app/apikey](https://aistudio.google.com/app/apikey)
   - **Groq**: Visit [console.groq.com](https://console.groq.com) → API Keys

2. **Write your outline** in the box above.
   Each chapter should start with `Chapter N: Title` and include bullet-point beats.

3. **Set words per chapter** (1000–1500 recommended for free-tier stability).

4. **Tap Generate Novel** and watch the live log.

---

### How the 5-Agent Pipeline Works

| Agent | Model | Job |
|-------|-------|-----|
| **A – Outline Parser** | Gemini Flash | Converts your outline into structured JSON |
| **B – Scene Brief Creator** | Gemini Flash | Builds cinematic scene blueprints per chapter |
| **C – Creative Writer** | Gemini Pro | Writes the full chapter text (~1000–2000 words) |
| **D – The Critic** | LLaMA 3 70B | Reviews the draft and outputs an improvement matrix |
| **E – The Executioner** | Gemini Flash | Rewrites the draft based on the critique |

### Continuity Guardrail
The last **2,000 words** of each completed chapter are automatically fed into the next chapter's prompt inside `<previous_chapter_context>` tags — preventing character amnesia and plot drift.

### Tips for Best Results
- Keep outlines specific: name characters, name places, describe the emotional arc.
- Free-tier API limits may slow generation. If you see retry messages, that's normal.
- For long novels (10+ chapters), generate in batches of 3–4 chapters to stay within free quotas.
                """)

            # ── Footer ────────────────────────────────────────────────────────
            gr.HTML("""
            <div style="text-align:center; padding:24px 16px 16px;
                        color:#4a4438; font-size:0.75rem; font-style:italic;">
              NovelForge AI · 100% free · Gemini + LLaMA 3 via Groq ·
              Built for smartphone-first use on Hugging Face Spaces
            </div>
            """)

        # ── Event Wiring ──────────────────────────────────────────────────────
        generate_btn.click(
            fn=generate_novel,
            inputs=[
                gemini_key_input,
                groq_key_input,
                outline_input,
                words_input,
            ],
            outputs=[
                log_output,
                manuscript_output,
                critique_output,
            ],
            show_progress=False,
        )

    return app


# ─── Entry Point ──────────────────────────────────────────────────────────────

if __name__ == "__main__":
    app = build_ui()
    app.launch(
        server_name="0.0.0.0",
        server_port=int(os.environ.get("PORT", 7860)),
        share=False,
        show_error=True,
        favicon_path=None,
    )
