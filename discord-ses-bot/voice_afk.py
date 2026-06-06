"""Belirlenen ses kanalina baglanir, sesi calar ve odada kalir."""
from __future__ import annotations

import asyncio

import discord

from settings import get_afk_voice_channel_id, get_auto_play, get_guild_id, get_loop_default
from voice_player import (
    check_channel_perms,
    connect_channel,
    ffmpeg_ok,
    play_sound_async,
    resolve_sound,
    voice_deps_ok,
)

_client: discord.Client | None = None
_connecting = False


def bind_bot(client: discord.Client) -> None:
    global _client
    _client = client


async def _resolve_channel(channel_id: int) -> discord.VoiceChannel | None:
    if _client is None:
        return None

    channel = _client.get_channel(channel_id)
    if isinstance(channel, discord.VoiceChannel):
        return channel

    gid = get_guild_id()
    if gid.isdigit():
        guild = _client.get_guild(int(gid))
        if guild is not None:
            ch = guild.get_channel(channel_id)
            if isinstance(ch, discord.VoiceChannel):
                return ch

    try:
        fetched = await _client.fetch_channel(channel_id)
    except discord.HTTPException:
        print(f"UYARI: Ses kanali bulunamadi ({channel_id})", flush=True)
        return None

    if isinstance(fetched, discord.VoiceChannel):
        return fetched
    print(f"UYARI: {channel_id} bir ses kanali degil", flush=True)
    return None


async def _start_playback(vc: discord.VoiceClient) -> None:
    if not get_auto_play():
        return
    path = resolve_sound()
    if path is None:
        print("UYARI: Calinacak ses yok — sounds/ klasorune dosya ekle", flush=True)
        return
    ok = await play_sound_async(vc, path, loop=get_loop_default())
    if ok:
        print(f"Ses caliniyor: {path.name} (dongu={get_loop_default()})", flush=True)


async def connect_afk_voice() -> None:
    global _connecting
    if _client is None or _connecting:
        return

    channel_id = get_afk_voice_channel_id()
    if channel_id is None:
        return
    if not voice_deps_ok() or not ffmpeg_ok():
        return

    for vc in _client.voice_clients:
        if vc.channel and vc.channel.id == channel_id and vc.is_connected():
            if get_auto_play() and not vc.is_playing():
                await _start_playback(vc)
            return

    _connecting = True
    try:
        channel = await _resolve_channel(channel_id)
        if channel is None:
            return

        perm_err = check_channel_perms(channel)
        if perm_err:
            print(f"UYARI: {perm_err}", flush=True)
            return

        for vc in list(_client.voice_clients):
            if vc.channel != channel:
                await vc.disconnect(force=True)

        vc = await connect_channel(channel)
        print(f"Ses kanalina baglandi: {channel.name} ({channel_id})", flush=True)
        await _start_playback(vc)
    except discord.Forbidden:
        print("Ses kanalina baglanamadi: yetki yok", flush=True)
    except discord.ClientException as e:
        print(f"Ses baglanti hatasi: {e}", flush=True)
    except Exception as e:
        print(f"Ses baglanti hatasi: {e}", flush=True)
    finally:
        _connecting = False


def schedule_reconnect(delay: float = 3.0) -> None:
    if _client is None:
        return

    async def _reconnect() -> None:
        await asyncio.sleep(delay)
        await connect_afk_voice()

    try:
        _client.loop.create_task(_reconnect())
    except RuntimeError:
        pass
