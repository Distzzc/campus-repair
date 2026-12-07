"""Explicit environment parsing; error messages never include input values."""
import os
from pathlib import Path
import re

COURSE_AI_HOST = "ai-gateway.devops.hello1023.com"
COURSE_AI_BASE_URL = f"https://{COURSE_AI_HOST}/v1"
COURSE_AI_MODEL = "course-chat"


class ConfigurationError(Exception):
    def __init__(self, code, field, rule):
        self.code, self.field, self.rule = code, field, rule
        super().__init__(f"{code}: {field}: {rule}")


def invalid(field, rule):
    return ConfigurationError("CONFIG_INVALID", field, rule)


def decimal_integer(value, field, minimum, maximum):
    rule = f"Expected decimal integer {minimum}..{maximum}"
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]+", value):
        raise invalid(field, rule)
    # Bound input length before converting untrusted strings.
    if len(value) > 10 or not minimum <= int(value) <= maximum:
        raise invalid(field, rule)
    return int(value)


def load_config(overrides=None):
    names = ("APP_ENV", "DATABASE_PATH", "LOG_LEVEL", "DB_TIMEOUT_SECONDS",
             "COOKIE_SECURE", "DEMO_MODE", "DEMO_PASSWORD", "ADMIN_INVITE_CODE",
             "WORKER_INVITE_CODE", "AI_BASE_URL", "AI_API_KEY", "AI_MODEL",
             "AI_TIMEOUT_SECONDS", "MCP_AUTH_TOKEN")
    values = {name: os.environ[name] for name in names if name in os.environ}
    if overrides:
        values.update({key: val for key, val in overrides.items() if key in names})
    for field in ("APP_ENV", "DATABASE_PATH"):
        if field not in values or values[field] in ("", None):
            raise ConfigurationError("CONFIG_MISSING", field, "Required configuration")
    if values["APP_ENV"] not in ("development", "testing", "production"):
        raise invalid("APP_ENV", "Expected development, testing or production")
    raw_path = values["DATABASE_PATH"]
    rule = "Expected absolute .sqlite3 file and existing writable parent directory"
    if not isinstance(raw_path, str) or "\x00" in raw_path:
        raise invalid("DATABASE_PATH", rule)
    path = Path(raw_path)
    try:
        if (not path.is_absolute() or path.suffix != ".sqlite3"
                or not path.parent.is_dir() or not os.access(path.parent, os.W_OK)
                or not path.parent.stat().st_mode & 0o222
                or (path.exists() and not path.is_file())):
            raise invalid("DATABASE_PATH", rule)
    except OSError:
        raise invalid("DATABASE_PATH", rule) from None
    level = values.get("LOG_LEVEL", "INFO")
    if level not in ("DEBUG", "INFO", "WARNING", "ERROR"):
        raise invalid("LOG_LEVEL", "Expected DEBUG, INFO, WARNING or ERROR")
    timeout = decimal_integer(values.get("DB_TIMEOUT_SECONDS", "2"),
                              "DB_TIMEOUT_SECONDS", 1, 10)
    extras = {}
    for key in ('COOKIE_SECURE', 'DEMO_MODE'):
        value = values.get(key, 'false')
        if value not in ('true', 'false'):
            raise invalid(key, 'Expected true or false')
        extras[key] = value == 'true'
    for key in ('DEMO_PASSWORD', 'ADMIN_INVITE_CODE', 'WORKER_INVITE_CODE'):
        value = values.get(key, '')
        if not isinstance(value, str) or (value and len(value) < (12 if key == 'DEMO_PASSWORD' else 16)):
            raise invalid(key, 'Value too short or invalid')
        extras[key] = value
    ai_base_url = values.get("AI_BASE_URL", COURSE_AI_BASE_URL)
    if ai_base_url != COURSE_AI_BASE_URL:
        raise invalid("AI_BASE_URL", "Expected the fixed HTTPS course gateway")
    ai_model = values.get("AI_MODEL", COURSE_AI_MODEL)
    if ai_model != COURSE_AI_MODEL:
        raise invalid("AI_MODEL", "Expected the course chat model")
    ai_key = values.get("AI_API_KEY", "")
    if not isinstance(ai_key, str) or (ai_key and not re.fullmatch(r"[!-~]{16,256}", ai_key)):
        raise invalid("AI_API_KEY", "Expected a printable ASCII key or empty value")
    ai_timeout = decimal_integer(values.get("AI_TIMEOUT_SECONDS", "8"),
                                 "AI_TIMEOUT_SECONDS", 1, 15)
    mcp_token = values.get("MCP_AUTH_TOKEN", "")
    if not isinstance(mcp_token, str) or (mcp_token and not re.fullmatch(r"[A-Za-z0-9_-]{32,128}", mcp_token)):
        raise invalid("MCP_AUTH_TOKEN", "Expected a URL-safe token or empty value")
    return {**extras, "APP_ENV": values["APP_ENV"], "DATABASE_PATH": str(path),
            "LOG_LEVEL": level, "DB_TIMEOUT_SECONDS": timeout, "AI_BASE_URL": ai_base_url,
            "AI_API_KEY": ai_key, "AI_MODEL": ai_model, "AI_TIMEOUT_SECONDS": ai_timeout,
            "MCP_AUTH_TOKEN": mcp_token}
