# ✍️ Resume and AI guide

## 🧠 AI backends and credentials

Install the project's Python dependencies first with `setup.ps1` or `setup.sh`. Then choose one AI
backend and configure credentials in the root `.env` file before running `jb init`. Setup creates
`.env` from `.env.example`; the profile importer uses AI.

### ☁️ OpenAI-compatible API

Set `ai.backend: api`. The endpoint must support OpenAI-compatible chat completions; `api_model` is
required and is used for every AI request.

```yaml
ai:
  backend: api
  api_base: "https://api.example.com/v1"
  api_model: "provider/model-name"
```

Add the key to `.env` as `AI_API_KEY` (or `OPENAI_API_KEY`). `AI_API_BASE` can override `api_base`;
otherwise it comes from `settings/ai.yaml` and defaults to OpenAI's API base. The key must match the
service configured by the base URL.

### 🧩 CLI and local backends

| Backend | Install | Authentication / settings |
|---|---|---|
| 🟣 **Claude Code** | `npm install -g @anthropic-ai/claude-code` | Run `claude` to log in, or set `ANTHROPIC_API_KEY` in the root `.env`. Configure `ai.backend: claude`, `ai.claude_model`, and `ai.claude_fast_model`. |
| 💎 **Gemini CLI** | `npm install -g @google/gemini-cli` | Run `gemini` and complete its sign-in flow; set `ai.backend: gemini`. |
| 🟢 **Codex CLI** | `npm install -g @openai/codex` | Run `codex login`; set `ai.backend: codex`. |

### ⚠️ Ollama and local models

Do not use Ollama or a similarly weak local model for the complete scrape, resume, and cover-letter
workflow. Profile extraction and job tailoring need strong instruction following and a sufficiently
large context window. Prefer Claude, Gemini, Codex, or a capable OpenAI-compatible API for normal use.

Claude Code is invoked as a CLI; this project does **not** implement Anthropic's native Messages API.
Do not use a native Anthropic API key as `AI_API_KEY` unless using an OpenAI-compatible gateway
that accepts that key and supports the chat-completions endpoint.

Keep API keys in the ignored root `.env`, not in YAML or shared terminal logs.

With `ai.backend: auto`, jobbot checks for `claude`, `gemini`, and `codex` in that order.
Set a specific backend to force it. API mode has no separate fast model or automatic model fallback.

### 🔎 Google Jobs provider credentials

SerpApi is a separate job-search provider, not an AI backend. If you use Google Jobs, get its key at
[SerpApi API key management](https://serpapi.com/manage-api-key), set `SERPAPI_API_KEY` in `.env`,
and configure `search.google_jobs_provider: serpapi` in `settings/job-search.yaml`. See the
[Google Jobs guide](./google-jobs-guide.md).

## 🔄 Job workflow

1. 🔎 Discover jobs from a supported source.
2. 🧹 Apply title, company, experience, and skill filters.
3. 🤝 Check candidate fit against the description.
4. ✍️ Tailor a résumé and calculate a local ATS score.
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
2. ⚙️ Fixed answers in `settings/answers.yaml`.
3. 🧠 AI-generated answers.

AI answers are cached in `data/answers_cache.json`; review or edit the cache when needed. Check all
answers for accuracy before submitting an application.
