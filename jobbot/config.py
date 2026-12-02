from copy import deepcopy
import os
from pathlib import Path

from dotenv import dotenv_values, load_dotenv, set_key
import yaml

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
OUT = ROOT / "output"
SETTINGS = ROOT / "settings"
PROFILE_PATH = SETTINGS / "profile.yaml"
LEGACY_PROFILE_PATH = DATA / "profile.json"
BROWSER_DIR = DATA / "browser_profile"

DATA.mkdir(exist_ok=True)
OUT.mkdir(exist_ok=True)
SETTINGS.mkdir(exist_ok=True)

CONFIG_PARTS = {
    "ai.yaml": ("ai",),
    "personal-details.yaml": ("contact",),
    "links.yaml": ("contact",),
    "resume-settings.yaml": ("resume",),
    "job-search.yaml": ("search",),
    "country-settings.yaml": ("country",),
    "visa-status.yaml": ("visa",),
    "employment-type.yaml": ("employment",),
    "application-settings.yaml": ("apply",),
    "answers.yaml": ("answers",),
}


def _merge(base, extra):
    for k, v in (extra or {}).items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            _merge(base[k], v)
        else:
            base[k] = v
    return base


def load():
    load_dotenv(ROOT / ".env", override=False, interpolate=False)
    cfg = yaml.safe_load((ROOT / "config.example.yaml").read_text(encoding="utf-8")) or {}
    legacy_paths = (ROOT / "config.yaml", SETTINGS / "config.yaml")
    for path in legacy_paths:
        if path.is_file():
            _merge(cfg, _read_yaml_mapping(path))
    for name in CONFIG_PARTS:
        path = SETTINGS / name
        if path.is_file():
            _merge(cfg, _read_yaml_mapping(path))

    employment = cfg.pop("employment", {})
    if employment:
        _merge(cfg.setdefault("search", {}), employment)
    api_key = os.getenv("AI_API_KEY") or os.getenv("OPENAI_API_KEY")
    if api_key:
        cfg.setdefault("ai", {})["api_key"] = api_key
    api_base = os.getenv("AI_API_BASE")
    if api_base:
        cfg.setdefault("ai", {})["api_base"] = api_base
    serpapi_key = os.getenv("SERPAPI_API_KEY")
    if serpapi_key:
        cfg.setdefault("search", {})["google_jobs_api_key"] = serpapi_key
    return cfg


def _read_yaml_mapping(path):
    value = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(value, dict):
        raise ValueError(f"Configuration file must contain a YAML mapping: {path}")
    return value


def _config_part(cfg, sections):
    return {section: cfg[section] for section in sections if section in cfg}


def save_settings(cfg):
    """Write configuration to separate, private settings files."""
    SETTINGS.mkdir(exist_ok=True)
    split_cfg = deepcopy(cfg)
    employment_types = (split_cfg.get("search") or {}).pop("employment_types", [])
    split_cfg["employment"] = {"employment_types": employment_types}
    for name, sections in CONFIG_PARTS.items():
        path = SETTINGS / name
        content = _config_part(split_cfg, sections)
        if name == "personal-details.yaml" and isinstance(content.get("contact"), dict):
            content["contact"] = {
                key: value for key, value in content["contact"].items() if key != "links"
            }
        elif name == "links.yaml":
            content = {"contact": {"links": (split_cfg.get("contact") or {}).get("links", [])}}
        elif name == "employment-type.yaml":
            content = {"employment": {"employment_types": employment_types}}
        if name == "ai.yaml" and isinstance(content.get("ai"), dict):
            content["ai"].pop("api_key", None)
        elif name == "job-search.yaml" and isinstance(content.get("search"), dict):
            content["search"].pop("google_jobs_api_key", None)
        path.write_text(
            "# User-specific settings. Keep personal information and credentials private.\n"
            + yaml.safe_dump(content, sort_keys=False, allow_unicode=True),
            encoding="utf-8",
        )


def migrate_yaml_secrets_to_env():
    """Move supported API credentials from legacy YAML settings into the root .env file."""
    dotenv_path = ROOT / ".env"
    env_values = dotenv_values(dotenv_path, interpolate=False) if dotenv_path.is_file() else {}
    configs = {}
    changed = set()
    migrations = {
        "AI_API_KEY": (
            (ROOT / "config.yaml", "ai", "api_key"),
            (SETTINGS / "config.yaml", "ai", "api_key"),
            (SETTINGS / "ai.yaml", "ai", "api_key"),
        ),
        "SERPAPI_API_KEY": (
            (ROOT / "config.yaml", "search", "google_jobs_api_key"),
            (SETTINGS / "config.yaml", "search", "google_jobs_api_key"),
            (SETTINGS / "job-search.yaml", "search", "google_jobs_api_key"),
        ),
    }

    for env_key, locations in migrations.items():
        existing_value = env_values.get(env_key) or os.getenv(env_key)
        selected_value = existing_value
        for path, section, key in reversed(locations):
            if not path.is_file():
                continue
            config = configs.setdefault(path, _read_yaml_mapping(path))
            section_data = config.get(section)
            if not isinstance(section_data, dict):
                continue
            value = section_data.get(key)
            if not selected_value and value:
                selected_value = str(value)
            if key in section_data:
                section_data.pop(key)
                changed.add(path)
        if selected_value and not existing_value:
            set_key(str(dotenv_path), env_key, selected_value, quote_mode="always")
            env_values[env_key] = selected_value
            os.environ[env_key] = selected_value

    for path in changed:
        path.write_text(
            "# API credentials are stored in the root .env file.\n"
            + yaml.safe_dump(configs[path], sort_keys=False, allow_unicode=True),
            encoding="utf-8",
        )


def search_locations(preferred=""):
    """Return home, visa-authorized, and configured global-remote search locations."""
    country = CFG.get("country") or {}
    locations = [str(preferred or country.get("home_country") or "").strip()]
    if country.get("search_outside_home_country"):
        visa_countries = (CFG.get("visa") or {}).get("countries") or []
        if isinstance(visa_countries, str):
            visa_countries = [visa_countries]
        locations.extend(str(name).strip() for name in visa_countries if str(name).strip())
        work_modes = country.get("outside_home_work_modes") or ["remote"]
        if isinstance(work_modes, str):
            work_modes = [work_modes]
        if any(str(mode).strip().lower() == "remote" for mode in work_modes):
            locations.append("Remote")
    return list(dict.fromkeys(locations))


def initialize_settings():
    """Split legacy combined settings into editable, private files under settings/."""
    migrate_yaml_secrets_to_env()
    load_dotenv(ROOT / ".env", override=False, interpolate=False)
    cfg = yaml.safe_load((ROOT / "config.example.yaml").read_text(encoding="utf-8")) or {}
    for path in (ROOT / "config.yaml", SETTINGS / "config.yaml"):
        if path.is_file():
            _merge(cfg, _read_yaml_mapping(path))
    for name in CONFIG_PARTS:
        path = SETTINGS / name
        if path.is_file():
            _merge(cfg, _read_yaml_mapping(path))

    target_role = str((cfg.get("resume") or {}).get("target_role") or "").lower()
    search = cfg.setdefault("search", {})
    if "fresher" in target_role and search.get("max_required_experience_years") is None:
        search["max_required_experience_years"] = 1
    country = cfg.setdefault("country", {})
    if not country.get("home_country"):
        location = str((cfg.get("contact") or {}).get("location") or "")
        if "," in location:
            candidate = location.rsplit(",", 1)[-1].strip()
            if candidate:
                country["home_country"] = candidate

    employment = cfg.pop("employment", {})
    if employment:
        _merge(cfg.setdefault("search", {}), employment)
    save_settings(cfg)
    legacy = SETTINGS / "config.yaml"
    if legacy.is_file():
        legacy.unlink()


CFG = load()
