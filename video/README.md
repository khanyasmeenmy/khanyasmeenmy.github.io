# Marketing video renderer (Phase 1)

Free, local renderer for vertical (1080x1920) product videos. No paid services,
no API keys, no audio (a silent track is included for platform compatibility).

- `render.py` – draws the moving layers with Pillow and all text with FFmpeg/libass
  (correct Arabic shaping and right-to-left order), then encodes H.264 MP4.
- `render_samples.py` – renders two **sample** products from generated sample photos.
  No real store or vendor data is used.
- `fetch_fonts.py` – downloads the store's fonts (IBM Plex Sans Arabic, Reem Kufi; SIL OFL)
  from Google Fonts at render time.
- `send_telegram.py` – sends the videos to the owner's Telegram chat using the
  `TELEGRAM_BOT_TOKEN` / `TELEGRAM_CHAT_ID` GitHub Actions secrets.

The language of each video follows the product description (Arabic or English);
one video per product. WhatsApp numbers are shown only when `show_wa` is set,
which the vendor opt-in (Phase 3) will control.

Run locally (needs `ffmpeg` with libass and Pillow 10+):

    python3 render_samples.py --out out

GitHub Actions: `.github/workflows/video-sample.yml` runs on pushes that change
`video/` on `claude/**` branches, or manually, and sends the samples to Telegram.
