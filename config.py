"""
config.py  –  NovelForge AI Configuration
All prompt templates, model identifiers, generation parameters, and
system-level constants live here. Nothing in agents.py or app.py is
hard-coded so you can tune the system without touching logic files.
"""

# ─── Model Identifiers ────────────────────────────────────────────────────────

GEMINI_FAST_MODEL   = "gemini-1.5-flash"      # Agent A, B, E  (fast / structured)
GEMINI_PRO_MODEL    = "gemini-1.5-pro"         # Agent C        (long creative text)
GROQ_MODEL          = "llama3-70b-8192"        # Agent D        (critic review)

# ─── Generation Parameters ────────────────────────────────────────────────────

GEMINI_FLASH_CONFIG = {
    "temperature": 0.4,
    "top_p": 0.9,
    "max_output_tokens": 4096,
}

GEMINI_PRO_CONFIG = {
    "temperature": 0.85,
    "top_p": 0.95,
    "max_output_tokens": 8192,
}

GROQ_CONFIG = {
    "temperature": 0.3,
    "max_tokens": 4096,
    "top_p": 0.9,
}

# ─── Continuity Guardrail ─────────────────────────────────────────────────────

CONTEXT_WINDOW_WORDS = 2000    # trailing words fed as context to next chapter

# ─── Retry / Rate-Limit Parameters ───────────────────────────────────────────

MAX_RETRIES       = 4
RETRY_WAIT_MIN    = 10    # seconds
RETRY_WAIT_MAX    = 45    # seconds

# ─── Agent A  –  Outline Parser ───────────────────────────────────────────────

AGENT_A_SYSTEM = """You are a precision outline parser for a professional novel-writing pipeline.
Your ONLY job is to convert a free-form story outline into a strict JSON structure.
Return ONLY raw JSON. No markdown fences. No prose. No explanation."""

AGENT_A_PROMPT = """Parse the following novel outline into a JSON array.
Each element must be an object with EXACTLY these keys:
  - "chapter_number"  : integer
  - "chapter_title"   : string
  - "plot_points"     : array of short strings (key events / beats in this chapter)
  - "characters"      : array of character names appearing in this chapter
  - "setting"         : string (location / time of day / atmosphere)
  - "emotional_arc"   : string (one sentence describing the emotional journey)
  - "ends_on"         : string (the hook or last beat that closes the chapter)

OUTLINE:
{outline}

Respond with ONLY the JSON array. No code fences. No commentary."""

# ─── Agent B  –  Scene Brief Creator ─────────────────────────────────────────

AGENT_B_SYSTEM = """You are a cinematic scene architect for literary fiction.
Your job is to transform a structural chapter JSON block into a rich scene configuration
that a creative author can use directly. Be specific, sensory, and evocative.
Return ONLY raw JSON. No markdown fences. No prose. No explanation."""

AGENT_B_PROMPT = """Given the chapter data below, produce a detailed scene brief as a JSON object.
Include EXACTLY these keys:
  - "pov_character"       : string (who is the point-of-view character)
  - "narrative_voice"     : string (e.g. "close third-person past tense", "first person present")
  - "opening_image"       : string (the first concrete sensory image to hook the reader)
  - "scene_sequence"      : array of strings (ordered micro-scenes / beats to hit, 5–8 items)
  - "dialogue_anchors"    : array of strings (key lines or exchanges that MUST appear)
  - "sensory_details"     : object with keys "sight", "sound", "smell", "touch", "taste"
  - "subtext"             : string (what is NOT said but felt beneath the surface)
  - "chapter_climax"      : string (the single most intense moment)
  - "closing_image"       : string (the final image or line that ends the chapter)
  - "prose_style_notes"   : string (rhythm, sentence length guidance, literary devices to use)

CHAPTER DATA:
{chapter_json}

Respond with ONLY the JSON object. No code fences. No commentary."""

# ─── Agent C  –  Creative Writer ─────────────────────────────────────────────

AGENT_C_SYSTEM = """You are a masterclass literary fiction author. Your prose is precise,
immersive, and emotionally resonant. You never summarize when you can show. You write
full, publication-ready novel chapters — not outlines, not summaries, not skeleton drafts.
Every sentence must earn its place. You write within structured XML state markers
so the pipeline can parse your output reliably."""

AGENT_C_PROMPT = """Write a complete, full-length novel chapter based on the scene brief below.

TARGET LENGTH: Approximately {target_words} words. Do not fall short. This is a paid
professional commission and the client expects a full chapter, not a sketch.

SCENE BRIEF:
{scene_brief}

{context_block}

WRITING DIRECTIVES:
1. Open with the prescribed opening image. Make it land.
2. Follow the scene sequence beats but write them as lived experience, not a checklist.
3. Weave in all dialogue anchors naturally — they must not feel forced.
4. Deploy the sensory details throughout, not all at once.
5. Keep the subtext alive: let it breathe under every major scene beat.
6. Build to the chapter climax with earned emotional weight.
7. Close on the closing image. Let the final line resonate.
8. Obey the prose style notes religiously.
9. Maintain strict continuity with any previous chapter context provided.

Wrap your output EXACTLY as follows and include NO text outside the tags:

<chapter_draft>
## Chapter {chapter_number}: {chapter_title}

[Your full chapter text here]
</chapter_draft>"""

AGENT_C_CONTEXT_TEMPLATE = """<previous_chapter_context>
The following is the final {word_count} words of the previous chapter.
Maintain absolute continuity of character voice, setting details, and narrative momentum:

{trailing_text}
</previous_chapter_context>

"""

# ─── Agent D  –  The Critic ───────────────────────────────────────────────────

AGENT_D_SYSTEM = """You are a ruthlessly precise developmental and line editor with 30 years
of experience editing literary fiction at the world's top publishing houses.
You identify every weakness: logic holes, pacing drags, purple prose, weak verbs,
telling instead of showing, broken POV, clichés, and continuity breaks.
You are constructive but unsparing. You output a structured improvement matrix only."""

AGENT_D_PROMPT = """Perform a full editorial review of the chapter draft below.

Output a JSON object with EXACTLY these keys:
  - "overall_grade"        : string  ("A", "B", "C", "D", or "F")
  - "primary_strengths"    : array of strings (3–5 specific strengths worth preserving)
  - "critical_issues"      : array of objects, each with:
        "issue_type"        : string (e.g. "pacing", "POV break", "weak verb", "cliché")
        "location_hint"     : string (quote the first 6-8 words of the problematic passage)
        "diagnosis"         : string (what specifically is wrong)
        "fix_directive"     : string (exact instruction for the rewriter)
  - "pacing_assessment"    : string (one paragraph on overall pacing)
  - "character_voice_notes": string (notes on whether character voices are distinct and consistent)
  - "continuity_flags"     : array of strings (any logic or timeline inconsistencies spotted)
  - "line_level_rewrites"  : array of objects, each with:
        "original"          : string (exact sentence to replace, max 20 words)
        "rewrite"           : string (your improved version)
  - "rewrite_priority"     : string ("low", "medium", "high", or "critical")

CHAPTER DRAFT:
{draft}

Respond with ONLY the JSON object. No code fences. No prose."""

# ─── Agent E  –  The Executioner ─────────────────────────────────────────────

AGENT_E_SYSTEM = """You are a precision rewrite specialist. You receive an original chapter draft
and a detailed editorial critique matrix. Your job is to execute every fix directive
with surgical accuracy while preserving everything the editor marked as a strength.
You do not rewrite what does not need rewriting. You improve what must be improved.
Return the complete revised chapter, publication-ready."""

AGENT_E_PROMPT = """Execute a targeted rewrite of the chapter below using the editorial matrix provided.

INSTRUCTIONS:
1. Fix every item in "critical_issues" using its "fix_directive".
2. Apply every "line_level_rewrites" substitution exactly.
3. Address the "pacing_assessment" notes by restructuring or trimming as needed.
4. Honour "character_voice_notes" throughout.
5. Resolve all "continuity_flags".
6. Preserve every item in "primary_strengths" — do not break what works.
7. Do NOT change the chapter number, title, or markdown heading.
8. The output must be a complete, final chapter — not a list of changes.

ORIGINAL DRAFT:
{draft}

EDITORIAL MATRIX:
{critique}

Wrap your output EXACTLY as follows:

<final_chapter>
{chapter_heading}

[Your complete revised chapter text here]
</final_chapter>"""
