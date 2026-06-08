"""Ses dosyasi cozumleme ve Discord ses kanalinda calma."""
from __future__ import annotations

import asyncio
import os
import shutil
import subprocess
import sys
from pathlib import Path

import discord

from settings import SOUND_EXTENSIONS, get_default_sound, get_ffmpeg_path, get_sounds_dir

_ffmpeg_exe: str | None = None
_guild_sound: dict[int, Path] = {}


def remember_guild_sound(guild_id: int, path: Path) -> None:
    _guild_sound[guild_id] = path


def get_guild_sound(guild_id: int) -> Path | None:
    return _guild_sound.get(guild_id)


def voice_deps_ok() -> bool:
    try:
        import nacl  # noqa: F401
        import davey  # noqa: F401
    except ImportError:
        print(
            "SES ICIN EK PAKET GEREKLI:\n"
            "  pip install -r requirements.txt\n"
            "  (PyNaCl + davey)",
            flush=True,
        )
        return False
    return True


def _winget_ffmpeg_candidates() -> list[Path]:
    local = os.environ.get("LOCALAPPDATA", "")
    if not local:
        return []
    root = Path(local) / "Microsoft" / "WinGet" / "Packages"
    if not root.is_dir():
        return []
    return sorted(root.glob("Gyan.FFmpeg*/ffmpeg-*/bin/ffmpeg.exe"))


def find_ffmpeg_executable() -> str | None:
    global _ffmpeg_exe
    if _ffmpeg_exe:
        return _ffmpeg_exe

    custom = get_ffmpeg_path()
    if custom:
        path = Path(custom)
        if path.is_file():
            _ffmpeg_exe = str(path)
            return _ffmpeg_exe

    found = shutil.which("ffmpeg")
    if found:
        _ffmpeg_exe = found
        return _ffmpeg_exe

    for candidate in _winget_ffmpeg_candidates():
        if candidate.is_file():
            _ffmpeg_exe = str(candidate)
            return _ffmpeg_exe

    return None


def ffmpeg_ok() -> bool:
    exe = find_ffmpeg_executable()
    if exe:
        print(f"FFmpeg bulundu: {exe}", flush=True)
        return True
    print(
        "FFmpeg bulunamadi. Kurulum:\n"
        "  winget install Gyan.FFmpeg\n"
        "  veya https://ffmpeg.org/download.html\n"
        "Kurduktan sonra terminali/Cursor'u yeniden baslat.",
        flush=True,
    )
    return False


def check_channel_perms(channel: discord.abc.Connectable) -> str | None:
    guild = channel.guild
    me = guild.me
    if me is None:
        return "Bot sunucu uyeligi bulunamadi."
    perms = channel.permissions_for(me)
    missing = []
    if not perms.connect:
        missing.append("Baglan")
    if not perms.speak:
        missing.append("Konus")
    if isinstance(channel, discord.StageChannel) and not perms.request_to_speak:
        missing.append("Sahne Konusmasi Istegi")
    if missing:
        return f"Eksik yetki: {', '.join(missing)}"
    return None


def ensure_sounds_dir() -> Path:
    sounds_dir = get_sounds_dir()
    sounds_dir.mkdir(parents=True, exist_ok=True)
    return sounds_dir


def list_sound_files() -> list[Path]:
    sounds_dir = ensure_sounds_dir()
    files = [
        p
        for p in sounds_dir.iterdir()
        if p.is_file() and p.suffix.lower() in SOUND_EXTENSIONS
    ]
    return sorted(files, key=lambda p: p.name.lower())


def list_sound_names() -> list[str]:
    return [p.name for p in list_sound_files()]


def _resolve_in_dir(name: str) -> Path | None:
    safe = Path(name).name
    if not safe:
        return None
    path = ensure_sounds_dir() / safe
    if path.is_file():
        return path
    stem = Path(safe).stem
    for ext in SOUND_EXTENSIONS:
        candidate = ensure_sounds_dir() / f"{stem}{ext}"
        if candidate.is_file():
            return candidate
    return None


def resolve_sound(name: str | None = None) -> Path | None:
    if name:
        direct = Path(name)
        if direct.is_file():
            return direct
        found = _resolve_in_dir(name)
        if found is not None:
            return found

    default = get_default_sound()
    direct = Path(default)
    if direct.is_file():
        return direct
    return _resolve_in_dir(default)


def _audio_path(path: Path) -> str:
    return str(path.resolve())


def make_audio_source(path: Path) -> discord.AudioSource:
    exe = find_ffmpeg_executable()
    if not exe:
        raise RuntimeError("FFmpeg bulunamadi")

    source = _audio_path(path)
    try:
        return discord.FFmpegOpusAudio(
            source,
            executable=exe,
            before_options="-nostdin",
            bitrate=192,
        )
    except OSError:
        return discord.FFmpegPCMAudio(
            source,
            executable=exe,
            before_options="-nostdin",
        )


def play_sound(
    vc: discord.VoiceClient,
    path: Path,
    *,
    loop: bool = False,
) -> None:
    if not path.is_file():
        print(f"Ses dosyasi yok: {path}", flush=True)
        return
    if vc.is_playing():
        vc.stop()

    def _after(error: Exception | None) -> None:
        if error:
            print(f"Ses calma hatasi: {error}", flush=True)
        if loop and vc.is_connected():
            try:
                vc.play(make_audio_source(path), after=_after)
            except Exception as e:
                print(f"Dongu hatasi: {e}", flush=True)

    try:
        vc.play(make_audio_source(path), after=_after)
        print(f"Calma basladi: {path.name}", flush=True)
    except Exception as e:
        print(f"Ses baslatma hatasi: {e}", flush=True)
        raise


async def wait_voice_ready(vc: discord.VoiceClient, timeout: float = 15.0) -> bool:
    deadline = asyncio.get_running_loop().time() + timeout
    while asyncio.get_running_loop().time() < deadline:
        if vc.is_connected():
            await asyncio.sleep(0.5)
            return True
        await asyncio.sleep(0.2)
    print("Ses baglantisi zaman asimi", flush=True)
    return False


async def play_sound_async(
    vc: discord.VoiceClient,
    path: Path,
    *,
    loop: bool = False,
) -> bool:
    if vc.guild is not None:
        remember_guild_sound(vc.guild.id, path)
    if not await wait_voice_ready(vc):
        return False
    play_sound(vc, path, loop=loop)
    await asyncio.sleep(0.8)
    if vc.is_playing():
        return True
    print("UYARI: Ses baslamadi, tekrar deneniyor...", flush=True)
    play_sound(vc, path, loop=loop)
    await asyncio.sleep(0.8)
    if not vc.is_playing():
        print("HATA: Ses hala baslamadi. Terminal loguna bak.", flush=True)
        return False
    return True


async def connect_channel(
    channel: discord.abc.Connectable,
) -> discord.VoiceClient:
    perm_err = check_channel_perms(channel)
    if perm_err:
        raise discord.ClientException(perm_err)

    guild = channel.guild
    vc = guild.voice_client
    if vc is not None:
        if vc.channel != channel:
            await vc.move_to(channel)
    else:
        vc = await channel.connect(reconnect=True, self_deaf=True, self_mute=False)

    if isinstance(channel, discord.StageChannel):
        me = guild.me
        if me is not None and me.voice is not None and me.voice.suppress:
            try:
                await me.edit(suppress=False)
            except discord.HTTPException as e:
                print(f"Sahne kanali konusma acma hatasi: {e}", flush=True)

    if not await wait_voice_ready(vc):
        raise discord.ClientException("Ses baglantisi hazir degil")
    return vc


async def get_or_join(
    guild: discord.Guild,
    channel: discord.VoiceChannel,
) -> discord.VoiceClient:
    return await connect_channel(channel)


def test_ffmpeg_decode(path: Path) -> tuple[bool, str]:
    exe = find_ffmpeg_executable()
    if not exe:
        return False, "FFmpeg yok"
    cmd = [
        exe,
        "-v",
        "error",
        "-i",
        str(path),
        "-f",
        "null",
        "-",
    ]
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=30,
            creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
        )
    except Exception as e:
        return False, str(e)
    if proc.returncode != 0:
        return False, proc.stderr.strip() or f"cikis kodu {proc.returncode}"
    return True, "OK"
