# ⚙️ Configuration reference

Use this page as the configuration map for terminal and browser runs. The implementation overview is
[How Job Search Works](../How-job-search-works.md).

## 🚀 Fast configuration workflow

1. Import the profile:

   ```powershell
   .\jb init "$HOME\Downloads\Profile.pdf"
   .\jb complete
   ```

2. Edit `settings/job-search.yaml`.
3. Edit `settings/application-settings.yaml`.
4. Edit `settings/country-settings.yaml`.
5. Edit `settings/visa-status.yaml`.
6. Edit `settings/answers.yaml`.
7. Start discovery in dry-run mode:

   ```powershell
   .\jb apply google --dry-run -n 3
   .\jb apply linkedin -n 3
   ```

Settings are split across YAML files in `settings/`, created with safe defaults during setup.
Personal profile, contact, links, answer, and work-authorization files are Git-ignored. API keys are
kept in the ignored root `.env` file and loaded into runtime configuration; never put credentials or
personal information in `config.example.yaml`. Run `.\jb complete` to update the profile and answers.

## 🔎 Search settings

| Setting | Default | Description |
|---|---|---|
| 🔑 `search.keywords` | `[]` | Job titles and phrases to search; when empty, roles are taken from the imported profile. |
| 📍 `search.location` | `""` | Location filter; empty uses the configured home country. |
| 🔎 `search.google_jobs_provider` | `direct` | `direct` public-page search or `serpapi` structured results. Google Jobs users should configure SerpApi; see the [Google Jobs guide](./google-jobs-guide.md). |
| 🔐 `search.google_jobs_api_key` | From `SERPAPI_API_KEY` | SerpApi API key loaded from the root `.env` file when the provider is set to `serpapi`. |
| 🕒 `search.posted_within` | `2d` | LinkedIn posted-time default. Google provider support differs. |
| 🎓 `search.experience_level` | `fresher` | Fresher mode excludes senior titles and, when years are unstated, requires explicit fresher/entry-level evidence. |
| 🎓 `search.min_required_experience_years` | `0` | Minimum allowed experience requirement found in a job description. |
| 🎓 `search.max_required_experience_years` | `1` | Maximum stated requirement; fresher mode always caps this at 1 year. |
| 🧩 `search.required_skills_any` | `[]` | Require at least one listed term in the title or job description. |
| 🚫 `search.exclude_skills` | `[]` | Skip jobs containing any listed term. |
| 🧾 `search.employment_types` | `[]` | Optional allow-list such as `full-time`, `internship`, or `contract`; listings without a matching type are rejected. |
| 🏠 `country.home_country` | `""` | Home-country location used when no search location is supplied; inferred from the final part of a `City, Country` contact location when available. |
| 🌍 `country.search_outside_home_country` | `true` | Search authorized-country locations and configured global remote listings. |
| 🛂 `visa.countries` | `[]` | Countries where you have current work authorization. Without matching authorization, only explicit remote jobs without local-residence or authorization requirements pass. |
| 🏠 `country.outside_home_work_modes` | `["remote"]` | Allowed work modes for jobs outside your home country (`remote`, `hybrid`). |
| 🚚 `country.want_to_apply_for_jobs_if_strictly_wants_to_relocate_to_their_country` | `false` | Allow foreign jobs that explicitly require living in or relocating to that country; a matching work authorization is still required. |
| 🏠 `search.remote_only` | `false` | Restrict searches to explicitly remote jobs, including at home. |

## 🌍 Country and visa behavior

The search gate can reject jobs that:

- Require a specific country or local residency.
- Require relocation unless relocation is explicitly allowed.
- Require an unstated or missing work authorization.
- Do not match the allowed outside-home work modes.
- Do not match fresher/experience constraints.

Configure these files:

- `settings/country-settings.yaml`
- `settings/visa-status.yaml`
- `settings/employment-type.yaml`

## 📄 Resume and application settings

| Setting | Default | Description |
|---|---|---|
| 🧭 `resume.target_role` | Profile headline | Default role for `jb build`; an empty setting uses the imported profile headline. |
| 🎨 `resume.accent_color` | `#1F4E79` | Resume heading color. |
| 📃 `resume.pages` | `auto` | `auto`, `1`, or `2` page layout. |
| 📃 `resume.one_page_max_experience_years` | `7` | Experience threshold for the automatic one- or two-page layout. |
| 🎯 `resume.min_score` | `90` | Target ATS score used during resume refinement. |
| 🔁 `resume.refine_passes` | `2` | Additional refinement passes when needed. |
| 🔢 `apply.max_per_run` | `5` | Default maximum jobs per run. |
| 🧩 `apply.min_skill_overlap` | `2` | Minimum matching skills before preparation. |
| 🤝 `apply.min_fit` | `35` | Minimum fit score. |
| 📊 `apply.min_match_score` | `45` | Minimum tailored-resume ATS score. |
| ⏱️ `apply.delay_seconds` | `[25, 55]` | Delay range between supported application actions. |
| 💬 `answers` | — | Configured form answers such as total experience, notice period, and salary expectations. Leave an answer blank to derive it from the imported profile when possible; remove rules that do not apply to you. |

Jobbot must read a sufficiently complete job description before preparing a resume. In fresher mode,
it rejects senior titles, experience requirements above the configured limit, and roles without
explicit fresher/entry-level evidence when no experience requirement is stated. For foreign roles,
it enforces the configured work mode and rejects local-residence, relocation, or country-specific
work-authorization requirements unless the relocation setting and matching authorization allow them.

## 🗂️ Settings files

| File | Contents |
|---|---|
| `settings/ai.yaml` | AI backend, model, and API base URL; API key comes from `.env`. |
| `settings/personal-details.yaml`, `settings/links.yaml` | Private contact details and profile links. |
| `settings/profile.yaml` | Private profile facts extracted from PDFs and completed profile details. |
| `settings/resume-settings.yaml` | Resume role, layout, and scoring preferences. |
| `settings/job-search.yaml`, `settings/employment-type.yaml` | Search terms, experience limits, provider, and employment-type preferences. |
| `settings/country-settings.yaml`, `settings/visa-status.yaml` | Home country, international search, visa/work authorization, and allowed work modes. |
| `settings/application-settings.yaml`, `settings/answers.yaml` | Application limits and private form answers. |

## 🗃️ Local data

| Path | Contents | Git status |
|---|---|---|
| 🔐 `.env` | API credentials such as `AI_API_KEY`, `SERPAPI_API_KEY`, and `ANTHROPIC_API_KEY`. | Ignored |
| 🔐 `settings/profile.yaml`, `personal-details.yaml`, `links.yaml`, `answers.yaml`, `visa-status.yaml` | Personal profile, contact data, application answers, and work authorization. | Ignored |
| ⚙️ Other `settings/*.yaml` files | Non-secret model, search, resume, country, employment, and application preferences. | May be tracked |
| 👤 `data/profile.json` | Legacy imported candidate profile; migrated to `settings/profile.yaml` on load. | Ignored |
| 🌐 `data/browser_profile/` | Browser session, including sign-ins. | Ignored |
| 📈 `data/jobs.db`, `data/applications.xlsm` | Job/application history and embedded formatting macros. | Ignored |
| 📄 `output/` | Generated resumes, cover letters, and metadata. | Ignored |

🛡️ Never share files under `settings/`, `data/`, or `output/`.
