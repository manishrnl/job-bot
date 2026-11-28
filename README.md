# 🤖 jobbot

**Turn your LinkedIn profile into tailored, ATS-friendly resumes and prepare job applications.**

jobbot imports your profile once, discovers jobs, tailors a resume to each job description, and
tracks applications. LinkedIn Easy Apply can be automated; Google Jobs is discovery and document
preparation only, so you submit on the employer's website.

> ⚠️ Read [Risks and troubleshooting](./docs/safety-and-troubleshooting.md) before running live.

## 🧭 Guides

- 🚀 [Setup guide](./docs/setup-guide.md) — install jobbot and prepare your profile.
- 🛠️ [Command reference](./docs/command-reference.md) — daily commands and options.
- 🔎 [Google Jobs guide](./docs/google-jobs-guide.md) — required SerpApi key setup and Google search.
- ⚙️ [Configuration reference](./docs/configuration-reference.md) — settings, generated files, and local data.
- ✍️ [Resume and AI guide](./docs/resume-and-ai.md) — AI backends and resume workflow.
- 🛡️ [Risks and troubleshooting](./docs/safety-and-troubleshooting.md) — safety notes and common fixes.

## ⚡ Quick start

1. 📥 Follow the [setup guide](./docs/setup-guide.md) to install and import your profile.
2. 🔐 Configure your AI backend in `config.yaml`; see [AI backends](./docs/resume-and-ai.md#-ai-backends).
3. 🔎 For Google Jobs, add a SerpApi key and select the `serpapi` provider as described in the
   [Google Jobs guide](./docs/google-jobs-guide.md). A key is required for this provider.
4. 🧪 Try discovery first with `.\jb apply google --dry-run -n 3`.
5. 📄 Prepare materials with `.\jb apply google -n 5`; review the PDFs in `output/` and apply on
   each employer's site.

## 🔗 Project notes

- 🧰 Python 3.10+; Google Chrome is recommended. Node.js is only needed for CLI-based AI backends.
- 🔒 `config.yaml`, `data/profile.json`, browser sessions, and application history are local and
  ignored by Git. Never publish API keys or browser profiles.
- 📝 See [Configuration reference](./docs/configuration-reference.md) for what is stored locally.

## 📄 License

This projest is licensed by MIT and is for educational purposes only. Read full license at next tabs of this page
