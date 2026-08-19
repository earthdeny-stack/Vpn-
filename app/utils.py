import html
import re
import secrets
from dataclasses import dataclass
from urllib.parse import urlparse

BOT_RE = re.compile(r"^@(?P<name>[A-Za-z][A-Za-z0-9_]{4,31})$")
TME_RE = re.compile(
    r"^https?://(?:t\.me|telegram\.me)/(?P<name>[A-Za-z][A-Za-z0-9_]{4,31})(?:\?(?P<query>[^\s#]+))?/?$",
    re.IGNORECASE,
)
SUBSCRIPTION_SCHEMES = {"ss", "ssr", "trojan", "vless", "vmess", "wireguard"}


@dataclass(frozen=True)
class ParsedInput:
    kind: str
    value: str


def parse_provider_input(raw: str) -> ParsedInput | None:
    value = raw.strip()
    bot = BOT_RE.fullmatch(value)
    if bot:
        return ParsedInput("bot", f"@{bot.group('name')}")

    tme = TME_RE.fullmatch(value)
    if tme:
        # Keep referral/deep-link query intact rather than silently stripping it.
        return ParsedInput("telegram_link", value)

    try:
        parsed = urlparse(value)
    except ValueError:
        return None
    if parsed.scheme.lower() in {"http", "https"} and parsed.netloc:
        return ParsedInput("referral_link", value)
    if parsed.scheme.lower() in SUBSCRIPTION_SCHEMES and (parsed.netloc or parsed.path):
        return ParsedInput("subscription", value)
    return None


def parse_provider_list(raw: str, limit: int = 50) -> list[ParsedInput] | None:
    """Parse one value per line, accepting common list bullet prefixes."""
    lines = [line.strip() for line in raw.splitlines() if line.strip()]
    if not lines or len(lines) > limit:
        return None
    parsed_items: list[ParsedInput] = []
    seen: set[str] = set()
    for line in lines:
        cleaned = re.sub(r"^(?:[-*•]\s+|\d+[.)]\s+)", "", line)
        parsed = parse_provider_input(cleaned)
        if not parsed:
            return None
        if parsed.value not in seen:
            parsed_items.append(parsed)
            seen.add(parsed.value)
    return parsed_items


def make_invite_code(prefix: str = "Invite") -> str:
    return f"{prefix}{secrets.token_urlsafe(6).replace('-', '').replace('_', '')}"


def mention(user_id: int, label: str) -> str:
    return f'<a href="tg://user?id={user_id}">{html.escape(label)}</a>'


def safe_username(username: str | None, user_id: int) -> str:
    return f"@{username}" if username else f"ID {user_id}"
