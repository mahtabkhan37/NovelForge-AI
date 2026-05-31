---
title: NovelForge AI
emoji: ⚜
colorFrom: yellow
colorTo: orange
sdk: gradio
sdk_version: 4.44.0
app_file: app.py
pinned: false
license: mit
short_description: 5-agent AI novel writing system. Free. Mobile-first.
---

# ⚜ NovelForge AI

**A 100% free, 5-agent AI novel writing system. Works entirely on your smartphone.**

Built for zero-budget creators using:
- 🔷 **Google Gemini 1.5 Flash + Pro** (via Google AI Studio free tier)
- 🟣 **LLaMA 3 70B** (via Groq free tier)
- 🤗 **Hugging Face Spaces** (free GPU/CPU compute)

---

## Features

- **5-Agent Pipeline**: Outline Parser → Scene Architect → Creative Writer → AI Critic → Precision Rewriter
- **Continuity Guardrail**: Trailing 2,000 words automatically injected into each new chapter to prevent plot drift
- **Mobile-First UI**: Designed for 360–430px smartphone screens
- **Real-Time Log**: Watch every agent execute live
- **Zero Setup**: No terminal, no local install — just paste your API keys and write

---

## 5-Agent Architecture

```
[Your Outline]
      │
      ▼
┌─────────────────────────────────────────────────────┐
│  Agent A  │  Outline Parser  │  Gemini 1.5 Flash    │
│  ─────────────────────────────────────────────────  │
│  Converts free-form outline → strict chapter JSON   │
└───────────────────────────┬─────────────────────────┘
                            │ (chapter JSON × N)
                            ▼
┌─────────────────────────────────────────────────────┐
│  Agent B  │  Scene Brief Creator  │  Gemini Flash   │
│  ─────────────────────────────────────────────────  │
│  Builds cinematic scene config with sensory detail  │
└───────────────────────────┬─────────────────────────┘
                            │ (scene brief JSON)
             ┌──────────────┘
             │  + <previous_chapter_context> (2,000 words)
             ▼
┌─────────────────────────────────────────────────────┐
│  Agent C  │  Creative Writer  │  Gemini 1.5 Pro     │
│  ─────────────────────────────────────────────────  │
│  Writes the full chapter (~1000–2000 words)         │
└───────────────────────────┬─────────────────────────┘
                            │ (raw draft)
                            ▼
┌─────────────────────────────────────────────────────┐
│  Agent D  │  The Critic  │  LLaMA 3 70B via Groq    │
│  ─────────────────────────────────────────────────  │
│  Line-by-line review → JSON improvement matrix      │
└───────────────────────────┬─────────────────────────┘
                            │ (critique matrix + draft)
                            ▼
┌─────────────────────────────────────────────────────┐
│  Agent E  │  The Executioner  │  Gemini 1.5 Flash   │
│  ─────────────────────────────────────────────────  │
│  Executes targeted rewrites → final chapter         │
└───────────────────────────┬─────────────────────────┘
                            │
                            ▼
                   [Final Chapter Text]
```

---

## How to Deploy (5 Minutes, No Computer Needed)

### Step 1 — Fork to GitHub
1. Open this repo on GitHub
2. Tap **Fork** (top-right)

### Step 2 — Create Hugging Face Space
1. Go to [huggingface.co/new-space](https://huggingface.co/new-space)
2. Select **Gradio** as SDK
3. Under "Repository", link your GitHub fork

### Step 3 — Get Free API Keys
| Service | Where | Notes |
|---------|-------|-------|
| **Google Gemini** | [aistudio.google.com/app/apikey](https://aistudio.google.com/app/apikey) | Free tier: 15 RPM, 1M tokens/day |
| **Groq** | [console.groq.com](https://console.groq.com) | Free tier: 30 RPM LLaMA 3 70B |

### Step 4 — Use the App
Enter your keys in the UI — no `.env` file needed, keys never leave your browser session.

---

## File Structure

```
novel-forge/
├── app.py           # Gradio UI + entry point
├── agents.py        # All 5 AI agents + pipeline orchestration
├── config.py        # All prompts, model IDs, and generation params
├── theme.css        # Mobile-first custom stylesheet
├── requirements.txt # Python dependencies
└── README.md        # This file
```

---

## Outline Format Guide

```
Chapter 1: The Arrival
- Protagonist Asha arrives in the flooded city of New Meridian
- She meets Cai, a teenage courier
- Official confiscates her research drives
- Setting: rainy dockside at dusk
- Emotional arc: disorientation → cautious alliance
- Ends on: Asha staring at the faint glow beneath floodwater

Chapter 2: The Drowned Archive
- Cai leads Asha through submerged streets
- They find a black market data repository
- Confrontation with Madame Oshu
- Ends on: Asha agreeing to an unsettling trade
```

The more specific your beats, the richer the output. Name characters. Name places.
Describe the emotional arc. Give the closing hook.

---

## License

MIT — free to use, fork, and modify.

---

*Made with 0 rupees and 5 AI agents.*
