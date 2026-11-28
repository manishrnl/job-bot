# ✍️ Resume and AI guide

## 🧠 AI backends

Set the backend in `config.yaml`. API mode uses `ai.api_model` for every AI call.

| Backend | Cost / setup | Sign-in |
|---|---|---|
| ☁️ **AICredits API** | Usage-based; set `ai.api_key`, `ai.api_base`, and `ai.api_model`. | Not needed |
| 🟣 **Claude Code** | `npm install -g @anthropic-ai/claude-code` | Run `claude` and follow its login. |
| 💎 **Gemini CLI** | `npm install -g @google/gemini-cli` | Run `gemini` and choose Google login. |
| 🟢 **Codex CLI** | `npm install -g @openai/codex` | Run `codex login`. |
| 🦙 **Ollama** | Install from [ollama.com](https://ollama.com/download). | Not needed |

With `ai.backend: auto`, jobbot checks for `claude`, `gemini`, `codex`, and `ollama` in that order.
Set a specific backend to force it. API mode has no separate fast model or automatic model fallback.

## 🔄 Job workflow

1. 🔎 Discover jobs from a supported source.
2. 🧹 Apply title, company, experience, and skill filters.
3. 🤝 Check candidate fit against the description.
4. ✍️ Tailor a resume and calculate a local ATS score.
5. 📄 Save a PDF and supporting metadata.
6. 📈 Track status and links in local application history.

For Google Jobs, jobbot prepares documents for manual applications; it does not submit them.
LinkedIn workflows have separate browser/application behavior.

## 📊 Resume quality checks

- 👀 The model prioritizes a recruiter-friendly scan of title, experience, stack, and measurable outcomes.
- 🧩 Keywords are selected from the job description and placed in relevant resume sections.
- 🧮 ATS scoring is calculated locally from keywords, sections, contact data, bullets, and other factors.
- ✅ Resume content should use facts from the profile; missing requirements are surfaced as gaps rather than invented.
- 📃 PDFs use a single-column, text-based layout designed for readability and ATS parsing.

## 💬 Application form answers

Answers are sourced in this order:

1. 👤 Contact information from the profile.
2. ⚙️ Fixed answers in `config.yaml > answers`.
3. 🧠 AI-generated answers.

AI answers are cached in `data/answers_cache.json`; review or edit the cache when needed. Check all
answers for accuracy before submitting an application.
