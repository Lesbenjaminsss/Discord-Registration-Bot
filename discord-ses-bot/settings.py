"""Ses botu ayarlari."""
import json
import os
import urllib.error
import urllib.request
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
ENV_PATH = BASE_DIR / ".env"

SOUND_EXTENSIONS = (".mp3", ".wav", ".ogg", ".flac", ".m4a", ".opus", ".webm")


def _clean(value: str) -> str:
    for ch in "\r\n\ufeff\u200b":
        value = value.replace(ch, "")
    value = value.strip().strip('"').strip("'")
    if value.lower().startswith("bot "):
        value = value[4:].strip()
    return value


def load_env_file() -> dict[str, str]:
    if not ENV_PATH.is_file():
        return {}
    for enc in ("utf-8-sig", "utf-8", "utf-16", "utf-16-le"):
        try:
            text = ENV_PATH.read_text(encoding=enc)
            break
        except UnicodeError:
            continue
    else:
        return {}

    out: dict[str, str] = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        out[key.strip().upper()] = _clean(val)
    return out


def get_token() -> str:
    env = load_env_file()
    return _clean(env.get("DISCORD_TOKEN", os.environ.get("DISCORD_TOKEN", "")))


def get_guild_id() -> str:
    env = load_env_file()
    return _clean(env.get("DISCORD_GUILD_ID", os.environ.get("DISCORD_GUILD_ID", "")))


def get_default_sound() -> str:
    env = load_env_file()
    raw = env.get("DEFAULT_SOUND", os.environ.get("DEFAULT_SOUND", "ses.mp3"))
    return _clean(raw) or "ses.mp3"


def get_sounds_dir() -> Path:
    env = load_env_file()
    raw = _clean(env.get("SOUNDS_DIR", os.environ.get("SOUNDS_DIR", "sounds")))
    path = Path(raw)
    if not path.is_absolute():
        path = BASE_DIR / path
    return path


def get_loop_default() -> bool:
    env = load_env_file()
    raw = _clean(env.get("LOOP_SOUND", os.environ.get("LOOP_SOUND", "true"))).lower()
    return raw in ("1", "true", "yes", "evet")


def get_auto_play() -> bool:
    env = load_env_file()
    raw = _clean(env.get("AUTO_PLAY", os.environ.get("AUTO_PLAY", "true"))).lower()
    return raw in ("1", "true", "yes", "evet")


def get_restart_on_join() -> bool:
    env = load_env_file()
    raw = _clean(
        env.get("RESTART_ON_JOIN", os.environ.get("RESTART_ON_JOIN", "true"))
    ).lower()
    return raw in ("1", "true", "yes", "evet")


def get_afk_voice_channel_id() -> int | None:
    env = load_env_file()
    raw = env.get("AFK_VOICE_CHANNEL_ID", os.environ.get("AFK_VOICE_CHANNEL_ID", ""))
    raw = _clean(raw)
    if not raw:
        return None
    try:
        return int(raw)
    except ValueError:
        return None


def get_ffmpeg_path() -> str:
    env = load_env_file()
    return _clean(env.get("FFMPEG_PATH", os.environ.get("FFMPEG_PATH", "")))


def get_google_form_link() -> str:
    env = load_env_file()
    return _clean(env.get("GOOGLE_FORM_LINK", os.environ.get("GOOGLE_FORM_LINK", "")))


CONFIG_PATH = BASE_DIR / "bot_config.json"


def _load_config() -> dict:
    if not CONFIG_PATH.is_file():
        return {}
    try:
        return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save_config(cfg: dict) -> None:
    CONFIG_PATH.write_text(json.dumps(cfg, indent=2), encoding="utf-8")


def get_auto_role_id() -> int | None:
    """Sunucuya katılan herkese verilecek otomatik rol ID'si."""
    cfg = _load_config()
    val = cfg.get("auto_role_id")
    if val is not None:
        try:
            return int(val)
        except (ValueError, TypeError):
            return None
    return None


def set_auto_role_id(role_id: int | None) -> None:
    """Otomatik rol ID'sini kaydeder. None ise siler."""
    cfg = _load_config()
    if role_id is None:
        cfg.pop("auto_role_id", None)
    else:
        cfg["auto_role_id"] = role_id
    _save_config(cfg)


def check_token(token: str) -> tuple[bool, str]:
    if not token:
        return False, "Token bos — .env dosyasinda DISCORD_TOKEN=... olmali"
    req = urllib.request.Request(
        "https://discord.com/api/v10/users/@me",
        headers={
            "Authorization": f"Bot {token}",
            "User-Agent": "DiscordBot (https://github.com/discord/discord-api-docs)",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode())
            return True, f"Token gecerli (@{data.get('username', '?')})"
    except urllib.error.HTTPError as e:
        if e.code == 401:
            return False, "Token gecersiz (401). Bot -> Reset Token, .env guncelle."
        return False, f"Discord API hata: {e.code}"
    except Exception as e:
        return False, f"Baglanti hatasi: {e}"
