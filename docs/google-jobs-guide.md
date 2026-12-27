# 🔎 Google Jobs guide

For the complete implementation path from React to Spring, Python discovery, URL extraction,
resume generation, and tracking, see [How Job Search Works](../How-job-search-works.md) and the
focused [Google Job Search page](./how-google-job-search.md).

## 🔑 Required SerpApi setup

To search Google Jobs through jobbot, users **must configure a SerpApi API key**. Get the key from
[SerpApi's API key page](https://serpapi.com/manage-api-key), then set `SERPAPI_API_KEY` in the
ignored root `.env` file. Select the provider in `settings/job-search.yaml`:

```yaml
search:
  google_jobs_provider: serpapi
```

Keep the key private. The app reads it from `.env` into its runtime configuration; it is not saved
to YAML. Do not put a real key in `config.example.yaml`, commit it, or share it in logs or screenshots.
See the [configuration reference](./configuration-reference.md).

## 🧪 Quick verification

```powershell
.\jb apply google --dry-run -n 3
.\jb apply google -n 5
```

The first command is recommended for a SerpApi account or a new search. It still sends a provider
request, but it skips resume and cover-letter generation.

## 🧭 Search from your profile

When no explicit query is passed, jobbot builds Google search terms from:

1. 🪪 The headline in `settings/profile.yaml`.
2. 💼 The first two role titles in the profile's experience.
3. ⚙️ The additional `search.keywords` in `settings/job-search.yaml`.

Repeated terms are deduplicated. The configured location is used unless `-l` overrides it.

```powershell
.\jb apply google --dry-run -n 3
.\jb apply google -n 5
```

`--dry-run` lists results only. A regular run uses the built-in job-description, resume, and cover
letter workflows, saves the documents under `output/`, and records the result for manual application.
You still apply on the employer's site; jobbot does not submit Google Jobs applications.

## 🛡️ Direct and SerpApi providers

| Provider | Configure | Best use |
|---|---|---|
| 🌐 `direct` | `search.google_jobs_provider: direct` | Development or low-volume public Google search |
| ☁️ `serpapi` | `search.google_jobs_provider: serpapi` plus `SERPAPI_API_KEY` | Structured search when direct Google traffic is challenged |

The direct provider is supported by the code but can receive Google automated-traffic challenges.
The SerpApi provider is recommended for routine structured searches.

Direct requests to Google's public results may receive an automated-traffic challenge even when the
same search opens normally in your browser. The browser and the bot's HTTP request can have different
session and request context. jobbot does not retry or bypass Google's challenge. The configured
SerpApi provider supplies structured Google Jobs results through its API instead.

SerpApi is a third-party service and may charge for usage. It receives the role search terms and
location, not your complete profile, resume, or cover letter. Google's [Cloud Talent Solution](https://cloud.google.com/talent-solution/job-search/docs)
is for searching a corpus supplied by its integrator, not a public feed of Google's aggregated Jobs listings.

## ⚠️ Limitations

- 🕒 SerpApi's current Google Jobs API does not document a posted-time filter. Do not pass `-t` when
  using this provider; jobbot reports the limitation instead of silently ignoring the filter.
- 🔗 Only results with an external application link can be prepared.
- 📄 If the employer page cannot be read, jobbot can use a sufficiently long description returned
  by the provider. Short or missing descriptions are skipped.
- 💳 `--dry-run` still queries the provider and may count toward SerpApi usage; it only skips document generation.
- 🌐 The API provider is opt-in. The `direct` provider can still be selected, but Google may challenge it.

## 🧰 Troubleshooting

| Message or symptom | Check |
|---|---|
| ⚠️ Google automated-traffic challenge | Confirm `search.google_jobs_provider: serpapi` is set in `settings/job-search.yaml`. |
| 🔑 Key not configured | Add `SERPAPI_API_KEY` to the root `.env` file, then restart jobbot. |
| 🚫 Provider error | Check the key, SerpApi account status, and remaining usage quota. |
| 🕒 Posted filter not supported | Remove `-t` and retry; this provider does not expose a documented time filter. |
| 📭 No jobs returned | Confirm the query, location, and profile roles; some results may not have external links. |

📚 Provider documentation: [SerpApi Google Jobs API](https://serpapi.com/google-jobs-api).
