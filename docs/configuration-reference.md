# ⚙️ Configuration reference

User-specific settings belong in the Git-ignored `config.yaml`. Use `config.example.yaml` as a
template, but keep API keys and personal information out of that example file.

## 🔎 Search settings

| Setting | Default | Description |
|---|---|---|
| 🔑 `search.keywords` | — | Job titles and phrases to search. |
| 📍 `search.location` | `""` | Location filter; empty means no configured location restriction. |
| 🔎 `search.google_jobs_provider` | `direct` | `direct` public-page search or `serpapi` structured results. Google Jobs users should configure SerpApi; see the [Google Jobs guide](./google-jobs-guide.md). |
| 🔐 `search.google_jobs_api_key` | `""` | SerpApi API key, required when the provider is set to `serpapi`. |
| 🕒 `search.posted_within` | `2d` | LinkedIn posted-time default. Google provider support differs. |
| 🚫 `search.exclude_title_words` | — | Skip job titles containing these terms. |
| 🎓 `search.min_required_experience_years` | `0` | Minimum allowed experience requirement found in a job description. |
| 🎓 `search.max_required_experience_years` | `1` | Maximum allowed experience; requirements above this are rejected. |
| 🧩 `search.required_skills_any` | `[]` | Require at least one listed term in the title or job description. |
| 🚫 `search.exclude_skills` | `[]` | Skip jobs containing any listed term. |

## 📄 Resume and application settings

| Setting | Default | Description |
|---|---|---|
| 🧭 `resume.target_role` | `Backend Engineer` | Default role for `jb build`. |
| 🎨 `resume.accent_color` | `#1F4E79` | Resume heading color. |
| 📃 `resume.pages` | `auto` | `auto`, `1`, or `2` page layout. |
| 🎯 `resume.min_score` | `90` | Target ATS score used during resume refinement. |
| 🔁 `resume.refine_passes` | `2` | Additional refinement passes when needed. |
| 🔢 `apply.max_per_run` | `5` | Default maximum jobs per run. |
| 🧩 `apply.min_skill_overlap` | `2` | Minimum matching skills before preparation. |
| 🤝 `apply.min_fit` | `35` | Minimum fit score. |
| 📊 `apply.min_match_score` | `45` | Minimum tailored-resume ATS score. |
| ⏱️ `apply.delay_seconds` | `[25, 55]` | Delay range between supported application actions. |
| 💬 `answers` | — | Fixed form answers such as notice period and salary expectations. |

Defaults vary by project version; `config.example.yaml` is the canonical template shipped with the
current checkout.

## 🗃️ Local data

| Path | Contents | Git status |
|---|---|---|
| 🔐 `config.yaml` | Personal settings, answers, and API keys. | Ignored |
| 👤 `data/profile.json` | Imported candidate profile. | Ignored |
| 🌐 `data/browser_profile/` | Browser session, including sign-ins. | Ignored |
| 📈 `data/jobs.db`, `data/applications.xlsm` | Job/application history and embedded formatting macros. | Ignored |
| 📄 `output/` | Generated resumes, cover letters, and metadata. | Ignored |

🛡️ Never share `config.yaml`, `data/profile.json`, or `data/browser_profile/`.
