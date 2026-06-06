# Discord Ses Botu

Sese girince istedigin sesi calar: `/gel`

Diger botlardan (`discord-bot`, `discord-ai-bot`, `discord-tasarla-bot`) ayri. **Yeni bir Discord uygulamasi** olusturup onun tokenini kullan.

## Kurulum

1. [Discord Developer Portal](https://discord.com/developers/applications) -> **New Application** -> Bot -> token al
2. OAuth2 URL Generator:
   - Scopes: `bot` + `applications.commands`
   - Bot permissions: **Baglan**, **Konus**, **Ses Kanalini Goster**
   - Linki acip sunucuya ekle
3. Developer Portal invite ornegi:
   `https://discord.com/api/oauth2/authorize?client_id=BURAYA_CLIENT_ID&permissions=36703232&scope=bot%20applications.commands`
4. **FFmpeg** kur (ses calmak icin zorunlu):
   - Windows: [ffmpeg.org](https://ffmpeg.org/download.html) veya `winget install Gyan.FFmpeg`
   - Kurulumdan sonra terminalde `ffmpeg -version` calismali
5. Bu klasorde:

```
pip install -r requirements.txt
copy .env.example .env
```

`.env` icine yaz:

```
DISCORD_TOKEN=...
DISCORD_GUILD_ID=...
DEFAULT_SOUND=ses.mp3
```

6. Ses dosyani `sounds/` klasorune koy (ornek: `sounds/ses.mp3`)
7. `python token_kontrol.py` sonra `python bot.py` (veya `baslat.bat`)

## Komutlar

| Komut | Aciklama |
| ----- | -------- |
| `/gel` | Bulundugun ses kanalina gir ve sesi cal |
| `/cal` | Sesi cal (gerekirse kanala girer) |
| `/dur` | Calan sesi durdur |
| `/dongu` | Ses bitince tekrar calmayi ac/kapat |
| `/ayril` | Ses kanalindan cik |
| `/sesler` | Mevcut ses dosyalarini listele |
| `/yardim` | Kisa bilgi |

`/gel ses:dosya.mp3` ile belirli bir dosya secebilirsin. Bos birakirsan `.env` icindeki `DEFAULT_SOUND` kullanilir.

Desteklenen formatlar: mp3, wav, ogg, flac, m4a, opus, webm

## Ornek kullanim

1. Discord'da bir ses kanalina gir
2. `/gel` yaz — bot kanala girer ve varsayilan sesi calar
3. Baska ses icin dosyayi `sounds/` klasorune at, `/gel ses:yeni_ses.mp3` kullan

## Klasor

`c:\Users\lesbe\Projects\mta-phone\discord-ses-bot`
