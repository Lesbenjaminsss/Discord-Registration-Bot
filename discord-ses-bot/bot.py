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
    get_auto_role_id,
    get_guild_id,
    get_loop_default,
    get_restart_on_join,
    get_sounds_dir,
    get_token,
    set_auto_role_id,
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
_application_answers: dict[int, dict[str, str]] = {}


WHITELIST_FORM_PAGES = [
    {
        "title": "OOC Bilgiler",
        "fields": [
            ("ooc_name", "Adınız ve Soyadınız", discord.TextStyle.short, 120),
            ("age", "Yaşınız", discord.TextStyle.short, 20),
            ("discord_user", "Discord Kullanıcı Adınız ve ID", discord.TextStyle.short, 120),
            ("steam", "Steam Profil Linkiniz", discord.TextStyle.short, 250),
            ("fivem_hours", "FiveM Saatiniz", discord.TextStyle.short, 80),
        ],
    },
    {
        "title": "Rol Bilgisi",
        "fields": [
            ("rp_servers", "Oynadığınız RP Sunucuları", discord.TextStyle.long, 1000),
            ("fear_rp", "Fear RP açıklaması ve örnek", discord.TextStyle.long, 1000),
            ("combat_log", "Combat Log açıklaması", discord.TextStyle.long, 1000),
            ("robbery_scene", "Silahlı gasp senaryosu", discord.TextStyle.long, 1200),
            ("ems_scene", "Yaralı/EMS rol örneği", discord.TextStyle.long, 1200),
        ],
    },
    {
        "title": "Karakter Konsepti",
        "fields": [
            ("character_name", "Karakterinizin Adı Soyadı", discord.TextStyle.short, 120),
            ("character_origin", "Yaşı ve Kökeni", discord.TextStyle.short, 160),
            ("strengths", "Güçlü Yönler", discord.TextStyle.long, 1000),
            ("weaknesses", "Zayıf Yönler/Korkular", discord.TextStyle.long, 1000),
            ("goals", "Kısa ve Uzun Vadeli Hedefler", discord.TextStyle.long, 1200),
        ],
    },
    {
        "title": "Karakter Hikayesi",
        "fields": [
            ("story", "Karakter Hikayesi", discord.TextStyle.long, 4000),
        ],
    },
]


FORM_FIELD_NAMES = {
    "ooc_name": "Adınız Ve Soyadınız",
    "age": "Yaşınız",
    "discord_user": "Discord Kullanıcı Adınız (ve ID)",
    "steam": "Steam Profil Linkiniz",
    "fivem_hours": "FiveM Saatiniz",
    "rp_servers": "Daha önce hangi RP sunucularında oynadınız?",
    "fear_rp": "Fear RP",
    "combat_log": "Combat Log",
    "robbery_scene": "Silahlı gasp senaryosu",
    "ems_scene": "Yaralı/EMS rol örneği",
    "character_name": "Karakterinizin Adı ve Soyadı",
    "character_origin": "Karakterinizin Yaşı ve Kökeni",
    "strengths": "Güçlü Yönler",
    "weaknesses": "Zayıf Yönler/Korkular",
    "goals": "Kısa ve Uzun Vadeli Hedefler",
    "story": "Karakter Hikayesi",
}


def _shorten(value: str, limit: int = 1024) -> str:
    value = value.strip()
    if len(value) <= limit:
        return value or "-"
    return value[: limit - 3].rstrip() + "..."


async def log_to_channel(client: discord.Client, guild_id: int, embed: discord.Embed) -> None:
    log_channel_id = 1513148988050636870
    guild = client.get_guild(guild_id)
    if guild is None:
        try:
            guild = await client.fetch_guild(guild_id)
        except Exception:
            return
            
    channel = guild.get_channel(log_channel_id)
    if channel is None:
        try:
            channel = await guild.fetch_channel(log_channel_id)
        except Exception:
            return
            
    try:
        await channel.send(embed=embed)
    except Exception as e:
        print(f"Log kanalına mesaj gönderilemedi: {e}", flush=True)


async def handle_external_form_submit(client: discord.Client, data: dict) -> None:
    discord_id_str = data.get("discord_id", "").strip()
    content = data.get("content", "").strip()
    
    if not discord_id_str.isdigit():
        print(f"Hata: Gelen formda geçerli bir Discord ID bulunamadı: '{discord_id_str}'", flush=True)
        return
        
    candidate_id = int(discord_id_str)
    
    gid = get_guild_id()
    if not gid.isdigit():
        print("Hata: DISCORD_GUILD_ID bulunamadı.", flush=True)
        return
    guild_id = int(gid)
    
    guild = client.get_guild(guild_id)
    if guild is None:
        try:
            guild = await client.fetch_guild(guild_id)
        except Exception:
            pass
            
    candidate = None
    if guild is not None:
        try:
            candidate = guild.get_member(candidate_id) or await guild.fetch_member(candidate_id)
        except Exception:
            pass
            
    if candidate is None:
        try:
            candidate = client.get_user(candidate_id) or await client.fetch_user(candidate_id)
        except Exception:
            pass
            
    review_channel_id = 1513236378345934908
    review_channel = client.get_channel(review_channel_id)
    if review_channel is None:
        try:
            review_channel = await client.fetch_channel(review_channel_id)
        except Exception as e:
            print(f"Başvuru inceleme kanalı bulunamadı ({review_channel_id}): {e}", flush=True)
            return
    
    embed = discord.Embed(
        title="Yeni Kayıt Başvurusu (Google Form)",
        color=0x3498DB,
        description=content
    )
    if candidate is not None:
        embed.set_author(name=f"{candidate} ({candidate.id})", icon_url=candidate.display_avatar.url if candidate.display_avatar else None)
    else:
        embed.set_author(name=f"Bilinmeyen Kullanıcı ({candidate_id})")
        
    embed.set_footer(text=f"Onaylamak veya reddetmek için aşağıdaki butonları kullanabilir ya da !onayla {candidate_id} / !reddet {candidate_id} <sebep> yazabilirsiniz.")
    
    view = KayitOnayView(candidate_id=candidate_id, guild_id=guild_id)
    try:
        await review_channel.send(embed=embed, view=view)
        print(f"Google Form Başvurusu inceleme kanalına iletildi: ID {candidate_id}", flush=True)
        
        # Log kanalına yaz
        embed_log = discord.Embed(
            title="📥 Yeni Başvuru Gönderildi (Google Form)",
            color=0x3498DB,
            description=f"**Aday:** {candidate.mention if candidate else f'ID: {candidate_id}'}\n**Cevaplar:**\n{content}"
        )
        await log_to_channel(client, guild_id, embed_log)
        
        # Adaya DM gönder
        if candidate is not None:
            try:
                await candidate.send("Google Form başvurunuz yetkiliye iletildi. Lütfen onaylanmasını bekleyin.")
            except Exception:
                pass
    except Exception as e:
        print(f"Google Form iletilirken hata oluştu: {e}", flush=True)


def on_external_form_submit(data: dict) -> None:
    import asyncio
    asyncio.run_coroutine_threadsafe(
        handle_external_form_submit(client, data),
        client.loop
    )


async def submit_whitelist_application(
    client: discord.Client,
    user: discord.abc.User,
    answers: dict[str, str],
) -> bool:
    gid = get_guild_id()
    if not gid.isdigit():
        print("Hata: DISCORD_GUILD_ID bulunamadı.", flush=True)
        return False
    guild_id = int(gid)

    guild = client.get_guild(guild_id)
    if guild is None:
        try:
            guild = await client.fetch_guild(guild_id)
        except Exception:
            guild = None

    candidate = None
    if guild is not None:
        try:
            candidate = guild.get_member(user.id) or await guild.fetch_member(user.id)
        except Exception:
            pass

    review_channel_id = 1513236378345934908
    review_channel = client.get_channel(review_channel_id)
    if review_channel is None:
        try:
            review_channel = await client.fetch_channel(review_channel_id)
        except Exception as e:
            print(f"Başvuru inceleme kanalı bulunamadı ({review_channel_id}): {e}", flush=True)
            return False

    embed = discord.Embed(
        title="Relas Roleplay TEST - Whitelist Başvuru Formu",
        color=0x3498DB,
    )
    author = candidate or user
    embed.set_author(
        name=f"{author} ({user.id})",
        icon_url=author.display_avatar.url if author.display_avatar else None,
    )
    embed.set_footer(
        text=f"Onaylamak veya reddetmek için butonları kullanabilir ya da !onayla {user.id} / !reddet {user.id} <sebep> yazabilirsiniz."
    )

    for page in WHITELIST_FORM_PAGES:
        for key, _label, _style, _max_length in page["fields"]:
            embed.add_field(
                name=FORM_FIELD_NAMES[key],
                value=_shorten(answers.get(key, "")),
                inline=False,
            )

    view = KayitOnayView(candidate_id=user.id, guild_id=guild_id)
    try:
        await review_channel.send(embed=embed, view=view)
        embed_log = discord.Embed(
            title="Yeni Whitelist Başvurusu Gönderildi",
            color=0x3498DB,
            description=f"**Aday:** {user.mention} ({user.id})",
        )
        await log_to_channel(client, guild_id, embed_log)
        print(f"Discord form başvurusu inceleme kanalına iletildi: {user.id}", flush=True)
        return True
    except Exception as e:
        print(f"Discord form başvurusu iletilirken hata oluştu: {e}", flush=True)
        return False


class WhitelistFormView(discord.ui.View):
    def __init__(self, candidate_id: int, page_index: int = 0):
        super().__init__(timeout=86400)
        self.candidate_id = candidate_id
        self.page_index = page_index

    @discord.ui.button(label="Formu Aç", style=discord.ButtonStyle.primary)
    async def open_form(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.candidate_id:
            return await interaction.response.send_message(
                "Bu form sadece başvuru sahibi tarafından doldurulabilir.",
                ephemeral=True,
            )
        await interaction.response.send_modal(
            WhitelistApplicationModal(
                candidate_id=self.candidate_id,
                page_index=self.page_index,
            )
        )


class WhitelistApplicationModal(discord.ui.Modal):
    def __init__(self, candidate_id: int, page_index: int):
        self.candidate_id = candidate_id
        self.page_index = page_index
        page = WHITELIST_FORM_PAGES[page_index]
        super().__init__(title=f"Whitelist Başvuru - {page['title']}")
        self.inputs: list[discord.ui.TextInput] = []
        existing = _application_answers.get(candidate_id, {})

        for key, label, style, max_length in page["fields"]:
            item = discord.ui.TextInput(
                label=label,
                style=style,
                required=True,
                max_length=max_length,
                default=existing.get(key),
            )
            self.inputs.append(item)
            self.add_item(item)

    async def on_submit(self, interaction: discord.Interaction):
        page = WHITELIST_FORM_PAGES[self.page_index]
        answers = _application_answers.setdefault(self.candidate_id, {})
        for item, field in zip(self.inputs, page["fields"]):
            key = field[0]
            answers[key] = str(item.value).strip()

        next_page = self.page_index + 1
        if next_page < len(WHITELIST_FORM_PAGES):
            next_title = WHITELIST_FORM_PAGES[next_page]["title"]
            return await interaction.response.send_message(
                f"{page['title']} kaydedildi. Sonraki bölüm: **{next_title}**",
                view=WhitelistFormView(self.candidate_id, next_page),
                ephemeral=interaction.guild is not None,
            )

        ok = await submit_whitelist_application(interaction.client, interaction.user, answers)
        if ok:
            _application_answers.pop(self.candidate_id, None)
            await interaction.response.send_message(
                "Başvurunuz yetkili ekibe iletildi. Lütfen onaylanmasını bekleyin.",
                ephemeral=interaction.guild is not None,
            )
        else:
            await interaction.response.send_message(
                "Başvurunuz şu an iletilemiyor. Lütfen daha sonra tekrar deneyin.",
                ephemeral=interaction.guild is not None,
            )


async def send_whitelist_form_invite(member: discord.Member) -> None:
    embed = discord.Embed(
        title="Relas Roleplay TEST - Whitelist Başvuru Formu",
        color=0x3498DB,
        description=(
            "Başvuruyu Discord formu ile doldurmak için aşağıdaki butona basın.\n"
            "Form OOC bilgiler, rol bilgisi ve karakter hikayesi bölümlerinden oluşur."
        ),
    )
    embed.set_footer(text=f"Discord ID'niz: {member.id}")
    await member.send(embed=embed, view=WhitelistFormView(member.id))


class KayitReddetModal(discord.ui.Modal, title="Başvuruyu Reddet"):
    sebep = discord.ui.TextInput(
        label="Reddetme Nedeni",
        style=discord.TextStyle.long,
        placeholder="Lütfen reddetme nedenini buraya yazın...",
        required=True,
        max_length=200
    )

    def __init__(self, candidate_id: int, guild_id: int, view: discord.ui.View):
        super().__init__()
        self.candidate_id = candidate_id
        self.guild_id = guild_id
        self.view = view

    async def on_submit(self, interaction: discord.Interaction):
        await interaction.response.defer()
        
        guild = interaction.client.get_guild(self.guild_id)
        if guild is None:
            try:
                guild = await interaction.client.fetch_guild(self.guild_id)
            except Exception:
                return await interaction.followup.send("Sunucu bulunamadı.", ephemeral=True)
                
        member = guild.get_member(self.candidate_id)
        if member is None:
            try:
                member = await guild.fetch_member(self.candidate_id)
            except Exception:
                return await interaction.followup.send("Kullanıcı sunucudan ayrılmış.", ephemeral=True)

        for item in self.view.children:
            item.disabled = True
            
        reason_text = self.sebep.value
        await interaction.edit_original_response(
            content=f"❌ **{member.display_name}** için kayıt reddedildi.\n**Sebep:** {reason_text}",
            view=self.view
        )
        
        try:
            await member.send(f"Kayıt başvurunuz yetkili tarafından reddedildi.\n**Sebep:** {reason_text}")
        except Exception:
            pass

        # Log kanalına yaz
        embed_log = discord.Embed(
            title="❌ Başvuru Reddedildi",
            color=0xE74C3C,
            description=f"**Aday:** {member.mention} ({member.id})\n**Yetkili:** {interaction.user.mention} ({interaction.user.id})\n**Sebep:** {reason_text}"
        )
        await log_to_channel(interaction.client, self.guild_id, embed_log)


class KayitOnayView(discord.ui.View):
    def __init__(self, candidate_id: int, guild_id: int):
        super().__init__(timeout=86400)
        self.candidate_id = candidate_id
        self.guild_id = guild_id

    @discord.ui.button(label="Onayla", style=discord.ButtonStyle.success)
    async def onayla(self, interaction: discord.Interaction, button: discord.ui.Button):
        recruiter_role_id = 1513236508805566514
        if not isinstance(interaction.user, discord.Member) or not any(role.id == recruiter_role_id for role in interaction.user.roles):
            return await interaction.response.send_message("Bu işlemi yapmaya yetkiniz yok.", ephemeral=True)

        await interaction.response.defer()
        
        guild = interaction.client.get_guild(self.guild_id)
        if guild is None:
            try:
                guild = await interaction.client.fetch_guild(self.guild_id)
            except Exception:
                return await interaction.followup.send("Sunucu bulunamadı.", ephemeral=True)
                
        member = guild.get_member(self.candidate_id)
        if member is None:
            try:
                member = await guild.fetch_member(self.candidate_id)
            except Exception:
                return await interaction.followup.send("Kullanıcı sunucudan ayrılmış.", ephemeral=True)
                
        role = guild.get_role(1513143036505231520)
        if role is None:
            return await interaction.followup.send("Verilecek rol bulunamadı (1513143036505231520).", ephemeral=True)
            
        remove_role = guild.get_role(1512933267421270166)
            
        try:
            await member.add_roles(role)
            if remove_role is not None:
                try:
                    await member.remove_roles(remove_role)
                except Exception as e:
                    print(f"Eski rol geri alınamadı: {e}", flush=True)
            for item in self.children:
                item.disabled = True
            await interaction.edit_original_response(content=f"✅ **{member.display_name}** için kayıt onaylandı ve rolü verildi.", view=self)
            
            try:
                await member.send("Kayıt başvurunuz yetkili tarafından onaylandı! Keyifli oyunlar dileriz.")
            except Exception:
                pass

            # Log kanalına yaz
            embed_log = discord.Embed(
                title="✅ Başvuru Onaylandı",
                color=0x2ECC71,
                description=f"**Aday:** {member.mention} ({member.id})\n**Yetkili:** {interaction.user.mention} ({interaction.user.id})\n**İşlem:** Rol verildi ve onay DM'i gönderildi."
            )
            await log_to_channel(interaction.client, self.guild_id, embed_log)
        except discord.Forbidden:
            await interaction.followup.send("Botun bu rolü vermeye yetkisi yetmiyor. Rol sırasını kontrol edin.", ephemeral=True)
        except Exception as e:
            await interaction.followup.send(f"Rol verilirken hata oluştu: {e}", ephemeral=True)

    @discord.ui.button(label="Reddet", style=discord.ButtonStyle.danger)
    async def reddet(self, interaction: discord.Interaction, button: discord.ui.Button):
        recruiter_role_id = 1513236508805566514
        if not isinstance(interaction.user, discord.Member) or not any(role.id == recruiter_role_id for role in interaction.user.roles):
            return await interaction.response.send_message("Bu işlemi yapmaya yetkiniz yok.", ephemeral=True)

        modal = KayitReddetModal(candidate_id=self.candidate_id, guild_id=self.guild_id, view=self)
        await interaction.response.send_modal(modal)


class SesBot(discord.Client):
    def __init__(self):
        intents = discord.Intents.default()
        intents.voice_states = True
        intents.members = True
        intents.message_content = True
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
        auto_role = get_auto_role_id()
        if auto_role:
            print(f"  Otorol: {auto_role} (katilanlara otomatik verilir)", flush=True)
        print("=" * 50, flush=True)
        await self.change_presence(activity=discord.Activity(type=discord.ActivityType.watching, name="Kayıt Odası"))
        await connect_afk_voice()

    async def on_member_join(self, member: discord.Member) -> None:
        """Sunucuya yeni üye katıldığında otomatik rol ver."""
        auto_role_id = get_auto_role_id()
        if auto_role_id is None:
            return
        role = member.guild.get_role(auto_role_id)
        if role is None:
            print(f"Otorol hatasi: Rol bulunamadi ({auto_role_id})", flush=True)
            return
        try:
            await member.add_roles(role, reason="Otomatik rol (otorol)")
            print(f"Otorol verildi: {member.display_name} -> {role.name}", flush=True)
        except discord.Forbidden:
            print(f"Otorol hatasi: Bot bu rolu vermeye yetkili degil ({role.name})", flush=True)
        except Exception as e:
            print(f"Otorol hatasi: {e}", flush=True)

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
            
            # Yazı kanalına bildirim gönder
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

            try:
                await send_whitelist_form_invite(member)
                print(f"Whitelist formu DM olarak gonderildi: -> {member.display_name}", flush=True)
            except discord.Forbidden:
                print(f"Kullanıcıya DM gonderilemedi (DM'leri kapalı): -> {member.display_name}", flush=True)
            except Exception as e:
                print(f"DM gonderme hatasi: {e}", flush=True)

        if not get_restart_on_join():
            return

        path = get_guild_sound(member.guild.id) or resolve_sound()
        if path is None:
            return

        loop = _guild_loop(member.guild.id)
        print(f"{member.display_name} kanala girdi — ses bastan basliyor", flush=True)
        await play_sound_async(vc, path, loop=loop)

    async def on_message(self, message: discord.Message) -> None:
        if message.author.bot:
            return

        review_channel_id = 1513236378345934908
        recruiter_role_id = 1513236508805566514
        staff_id = 1324038081896251415

        # ---- !otorol komutu (sunucu içinde, yönetici yetkisi gerekir) ----
        if message.guild is not None and message.content.strip().startswith("!otorol"):
            if not isinstance(message.author, discord.Member):
                return
            if not message.author.guild_permissions.administrator:
                return await message.channel.send("❌ Bu komutu sadece yöneticiler kullanabilir.")

            content = message.content.strip()

            # !otorol kapat
            if content.lower() in ("!otorol kapat", "!otorol sil", "!otorol kaldır"):
                set_auto_role_id(None)
                return await message.channel.send("✅ Otomatik rol kapatıldı. Artık katılanlara rol verilmeyecek.")

            # !otorol (mevcut durumu göster)
            if content == "!otorol":
                current = get_auto_role_id()
                if current:
                    role = message.guild.get_role(current)
                    role_name = role.name if role else f"Bilinmeyen ({current})"
                    return await message.channel.send(f"ℹ️ Şu an aktif otorol: **{role_name}** (`{current}`)\nKapatmak için: `!otorol kapat`")
                else:
                    return await message.channel.send("ℹ️ Otomatik rol ayarlanmamış.\nAyarlamak için: `!otorol @rol`")

            # !otorol @rol veya !otorol <rol_id>
            if message.role_mentions:
                target_role = message.role_mentions[0]
            else:
                parts = content.split(maxsplit=1)
                if len(parts) >= 2 and parts[1].isdigit():
                    target_role = message.guild.get_role(int(parts[1]))
                else:
                    return await message.channel.send("❌ Kullanım: `!otorol @rol` veya `!otorol <rol_id>` veya `!otorol kapat`")

            if target_role is None:
                return await message.channel.send("❌ Belirtilen rol bulunamadı.")

            set_auto_role_id(target_role.id)
            await message.channel.send(f"✅ Otomatik rol ayarlandı: **{target_role.name}**\nBundan sonra sunucuya katılan herkese bu rol verilecek.\nKapatmak için: `!otorol kapat`")
            return

        # Yetkili komutları (İnceleme kanalında veya DM'de)
        is_review_channel = message.channel.id == review_channel_id
        is_dm_from_staff = message.guild is None and message.author.id == staff_id
        
        has_recruiter_permission = False
        if is_dm_from_staff:
            has_recruiter_permission = True
        elif is_review_channel:
            if isinstance(message.author, discord.Member):
                has_recruiter_permission = any(role.id == recruiter_role_id for role in message.author.roles)

        if has_recruiter_permission:
            content = message.content.strip()
            if content.startswith("!onayla ") or content.startswith("!reddet "):
                parts = content.split(maxsplit=2)
                if len(parts) >= 2 and parts[1].isdigit():
                    cmd = parts[0]
                    candidate_id = int(parts[1])
                    
                    gid = get_guild_id()
                    if not gid.isdigit():
                        await message.channel.send("Hata: DISCORD_GUILD_ID bulunamadı.")
                        return
                    guild_id = int(gid)
                    guild = self.get_guild(guild_id) or await self.fetch_guild(guild_id)
                    
                    try:
                        member = guild.get_member(candidate_id) or await guild.fetch_member(candidate_id)
                    except Exception:
                        await message.channel.send("Kullanıcı sunucuda bulunamadı.")
                        return
                        
                    if cmd == "!onayla":
                        role = guild.get_role(1513143036505231520)
                        if role is None:
                            await message.channel.send("Verilecek rol bulunamadı (1513143036505231520).")
                            return
                        remove_role = guild.get_role(1512933267421270166)
                        try:
                            await member.add_roles(role)
                            if remove_role is not None:
                                try:
                                    await member.remove_roles(remove_role)
                                except Exception as e:
                                    print(f"Eski rol geri alınamadı: {e}", flush=True)
                            await message.channel.send(f"✅ **{member.display_name}** onaylandı ve rolü verildi.")
                            try:
                                await member.send("Kayıt başvurunuz yetkili tarafından onaylandı! Keyifli oyunlar dileriz.")
                            except Exception:
                                pass
                            
                            # Log kanalına yaz
                            embed_log = discord.Embed(
                                title="✅ Başvuru Onaylandı (Komut)",
                                color=0x2ECC71,
                                description=f"**Aday:** {member.mention} ({member.id})\n**Yetkili:** {message.author.mention} ({message.author.id})\n**İşlem:** Rol verildi ve onay DM'i gönderildi."
                            )
                            await log_to_channel(self, guild_id, embed_log)
                        except Exception as e:
                            await message.channel.send(f"Rol verilirken hata oluştu: {e}")
                    else:
                        reason_text = parts[2] if len(parts) >= 3 else "Sebep belirtilmedi."
                        await message.channel.send(f"❌ **{member.display_name}** reddedildi. Sebep: {reason_text}")
                        try:
                            await member.send(f"Kayıt başvurunuz yetkili tarafından reddedildi.\n**Sebep:** {reason_text}")
                        except Exception:
                            pass
                            
                        # Log kanalına yaz
                        embed_log = discord.Embed(
                            title="❌ Başvuru Reddedildi (Komut)",
                            color=0xE74C3C,
                            description=f"**Aday:** {member.mention} ({member.id})\n**Yetkili:** {message.author.mention} ({message.author.id})\n**Sebep:** {reason_text}"
                        )
                        await log_to_channel(self, guild_id, embed_log)
                return

        # Sadece adaylardan gelen DM'leri Discord formuna yönlendiriyoruz.
        if message.guild is None and message.author.id != staff_id:
            try:
                await message.channel.send(
                    "Başvuru için aşağıdaki Discord formunu kullanın.",
                    view=WhitelistFormView(message.author.id),
                )
            except Exception as e:
                print(f"Form daveti gonderme hatasi: {e}", flush=True)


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

    # Start Dashboard HTTP API
    try:
        from dashboard_api import start_api_server, register_form_submit_callback
        register_form_submit_callback(on_external_form_submit)
        start_api_server()
    except Exception as e:
        print(f"UYARI: Dashboard API baslatilamadi: {e}", flush=True)

    client.run(token)


if __name__ == "__main__":
    main()
