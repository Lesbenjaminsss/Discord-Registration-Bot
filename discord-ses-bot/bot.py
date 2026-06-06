"""
Discord ses botu — sese girince istedigin sesi calar.
Ayri Discord uygulamasi (yeni bot token) gerekir.
"""
import sys

import discord
from discord import app_commands

from settings import (
    check_token,
    get_afk_voice_channel_id,
    get_guild_id,
    get_loop_default,
    get_restart_on_join,
    get_sounds_dir,
    get_token,
)
from voice_afk import bind_bot, connect_afk_voice, schedule_reconnect
from voice_player import (
    ffmpeg_ok,
    get_guild_sound,
    list_sound_names,
    play_sound_async,
    resolve_sound,
    voice_deps_ok,
)

_loop_state: dict[int, bool] = {}


class SesBot(discord.Client):
    def __init__(self):
        intents = discord.Intents.default()
        intents.voice_states = True
        super().__init__(intents=intents)
        self.tree = app_commands.CommandTree(self)
        self._synced = False

    async def _sync_commands(self) -> None:
        gid = get_guild_id()
        if gid.isdigit():
            guild_id = int(gid)
            guild_obj = self.get_guild(guild_id)
            if guild_obj is None:
                try:
                    guild_obj = await self.fetch_guild(guild_id)
                except (discord.NotFound, discord.Forbidden):
                    guild_obj = None
            if guild_obj is None:
                print()
                print("=" * 50, flush=True)
                print("HATA: Bot bu sunucuda YOK (403 Missing Access)", flush=True)
                print(f"  DISCORD_GUILD_ID = {gid}", flush=True)
                print("  Cozum: Botu sunucuya ekle (README invite linki)", flush=True)
                print("=" * 50, flush=True)
                return
            guild = discord.Object(id=guild_id)
            self.tree.copy_global_to(guild=guild)
            try:
                synced = await self.tree.sync(guild=guild)
                where = f"sunucu {gid}"
            except discord.Forbidden:
                print(
                    f"UYARI: Sunucu {gid} komut senkronu reddedildi — bot yetkilerini kontrol et.",
                    flush=True,
                )
                synced = await self.tree.sync()
                where = "global (yedek)"
        else:
            synced = await self.tree.sync()
            where = "global"
        names = [c.name for c in synced]
        print(f"Komutlar [{where}]: {', '.join(f'/{n}' for n in names)}", flush=True)

    async def on_ready(self) -> None:
        if not self._synced:
            self._synced = True
            await self._sync_commands()

        sounds = list_sound_names()
        default = resolve_sound()
        print("=" * 50, flush=True)
        print("SES BOT AKTIF", flush=True)
        print(f"  {self.user} ({self.user.id})", flush=True)
        print(f"  Ses klasoru: {get_sounds_dir()}", flush=True)
        if default:
            print(f"  Varsayilan ses: {default}", flush=True)
        else:
            print("  UYARI: Varsayilan ses bulunamadi!", flush=True)
            print("  Cozum: mp3 dosyani sounds/ klasorune koy, .env DEFAULT_SOUND= dosya_adi.mp3", flush=True)
        if sounds:
            print(f"  Mevcut sesler: {', '.join(sounds)}", flush=True)
        afk = get_afk_voice_channel_id()
        if afk:
            print(f"  AFK kanal: {afk} (acilista otomatik girer)", flush=True)
        print("=" * 50, flush=True)
        await self.change_presence(activity=discord.Activity(type=discord.ActivityType.watching, name="Kayıt Odası"))
        await connect_afk_voice()

    async def on_voice_state_update(
        self,
        member: discord.Member,
        before: discord.VoiceState,
        after: discord.VoiceState,
    ) -> None:
        if self.user is None:
            return

        if member.id == self.user.id:
            if before.channel is not None and after.channel is None:
                schedule_reconnect()
            return

        vc = member.guild.voice_client
        if vc is None or not vc.is_connected() or vc.channel is None:
            return

        joined_bot_channel = (
            after.channel is not None
            and after.channel.id == vc.channel.id
            and (before.channel is None or before.channel.id != vc.channel.id)
        )
        if not joined_bot_channel:
            return

        # Özel Rol Kontrolü (1512933267421270166)
        has_role = any(role.id == 1512933267421270166 for role in member.roles)
        if has_role:
            target_channel_id = 1512933448208224297
            target_role_id = 1512933513182056559
            
            text_channel = member.guild.get_channel(target_channel_id)
            if text_channel is None:
                try:
                    text_channel = await member.guild.fetch_channel(target_channel_id)
                except Exception as e:
                    print(f"Hedef yazi kanali bulunamadi ({target_channel_id}): {e}", flush=True)
            
            if text_channel is not None:
                try:
                    await text_channel.send(f"<@&{target_role_id}> Kayıt yerinde biri bekliyo")
                    print(f"Kayıt uyarısı gonderildi: {member.display_name} -> {text_channel.name}", flush=True)
                except Exception as e:
                    print(f"Yazi gonderme hatasi: {e}", flush=True)

        if not get_restart_on_join():
            return

        path = get_guild_sound(member.guild.id) or resolve_sound()
        if path is None:
            return

        loop = _guild_loop(member.guild.id)
        print(f"{member.display_name} kanala girdi — ses bastan basliyor", flush=True)
        await play_sound_async(vc, path, loop=loop)


client = SesBot()
bind_bot(client)


def _guild_loop(guild_id: int) -> bool:
    return _loop_state.get(guild_id, get_loop_default())


def _set_guild_loop(guild_id: int, value: bool) -> None:
    _loop_state[guild_id] = value


def main() -> None:
    token = get_token()
    ok, msg = check_token(token)
    print(msg)
    if not ok:
        print(f"\n.env yolu: {__import__('settings').ENV_PATH}")
        sys.exit(1)

    gid = get_guild_id()
    if not gid.isdigit():
        print()
        print("ONEMLI: .env dosyasina DISCORD_GUILD_ID ekle (komutlar hemen gorunsun)")

    voice_deps_ok()
    ffmpeg_ok()

    client.run(token)


if __name__ == "__main__":
    main()
