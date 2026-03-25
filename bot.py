import os
import re
import logging
import base64
import tempfile
import httpx
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, MessageHandler,
    CallbackQueryHandler, filters, ContextTypes
)

# ─── Logging ───────────────────────────────────────────────────────────────────
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# ─── Config ────────────────────────────────────────────────────────────────────
TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "")
GROQ_API_KEY   = os.environ.get("GROQ_API_KEY", "")
GROQ_API_URL   = "https://api.groq.com/openai/v1/chat/completions"

# ─── Conversation history ──────────────────────────────────────────────────────
conversation_history: dict = {}
MAX_HISTORY = 20

SYSTEM_PROMPT = """Sen yordamchi AI assistantsan.
- O'zbek, Rus va Ingliz tillarini bilasan
- Foydalanuvchi qaysi tilda yozsa, o'sha tilda javob ber
- Rasmlarni tahlil qila olasan
- HTML, CSS, JS, Python kodlarini yoza olasan
- HTML kod so'ralsa, faqat to'liq ishlaydigan HTML yoz (CSS va JS ichida)
- Har doim foydali va aniq javob ber"""


# ─── Groq API ──────────────────────────────────────────────────────────────────
async def get_groq_response(chat_id: int, new_message: dict) -> str:
    if chat_id not in conversation_history:
        conversation_history[chat_id] = []

    conversation_history[chat_id].append(new_message)

    if len(conversation_history[chat_id]) > MAX_HISTORY:
        conversation_history[chat_id] = conversation_history[chat_id][-MAX_HISTORY:]

    headers = {
        "Authorization": f"Bearer {GROQ_API_KEY}",
        "Content-Type": "application/json"
    }
    payload = {
        "model": "llama-3.2-11b-vision-preview",
        "messages": [{"role": "system", "content": SYSTEM_PROMPT}] + conversation_history[chat_id],
        "max_tokens": 4096,
        "temperature": 0.7
    }

    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(GROQ_API_URL, headers=headers, json=payload)
            resp.raise_for_status()
            data  = resp.json()
            reply = data["choices"][0]["message"]["content"]
            conversation_history[chat_id].append({"role": "assistant", "content": reply})
            return reply
    except httpx.HTTPStatusError as e:
        logger.error(f"Groq xatosi: {e.response.status_code} - {e.response.text}")
        return f"Groq API xatosi: {e.response.status_code}"
    except Exception as e:
        logger.error(f"Xato: {e}")
        return f"Xato yuz berdi: {str(e)}"


# ─── HTML yordamchi funksiyalar ────────────────────────────────────────────────
def extract_html(text: str):
    """Javobdan HTML kodni ajratib olish."""
    # ```html ... ``` bloki
    m = re.search(r"```(?:html)?\s*([\s\S]*?)\s*```", text, re.IGNORECASE)
    if m:
        code = m.group(1).strip()
        if "<html" in code.lower() or "<!doctype" in code.lower():
            return code
    # To'g'ridan-to'g'ri HTML teg
    m2 = re.search(r"(<!DOCTYPE[\s\S]*?</html>|<html[\s\S]*?</html>)", text, re.IGNORECASE)
    if m2:
        return m2.group(1).strip()
    return None


async def send_html_file(update: Update, html_content: str, filename: str = "page.html"):
    """HTML ni .html fayl sifatida yuborish."""
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".html", encoding="utf-8", delete=False
    ) as f:
        f.write(html_content)
        tmp_path = f.name
    try:
        with open(tmp_path, "rb") as f:
            await update.message.reply_document(
                document=f,
                filename=filename,
                caption="HTML fayl tayyor! Brauzerda oching."
            )
    finally:
        os.unlink(tmp_path)


async def send_long(update: Update, text: str):
    """Uzun matnni bo'lib yuborish."""
    for i in range(0, len(text), 4096):
        await update.message.reply_text(text[i:i+4096])


# ─── /start ────────────────────────────────────────────────────────────────────
async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    conversation_history[update.effective_chat.id] = []

    await update.message.reply_text(
        f"Salom, {user.first_name}!\n\n"
        "Men Groq AI (Llama 3.2 Vision) bilan ishlayman.\n\n"
        "Imkoniyatlarim:\n"
        "- Suhbat tarixi (eslab qolaman)\n"
        "- Rasmlarni tahlil qilish\n"
        "- HTML fayl QABUL QILISH va tahlil\n"
        "- HTML fayl YARATIB YUBORISH\n"
        "- Kod yozish (HTML / CSS / JS / Python)\n\n"
        "Buyruqlar:\n"
        "/html [tavsif] - HTML fayl yaratish\n"
        "/clear         - Tarixni tozalash\n"
        "/help          - Yordam\n\n"
        "Yoki shunchaki yozing:\n"
        "   html yoz: chiroyli login sahifasi\n"
        "   html fayl ber: kalkulyator\n\n"
        "Yozing yoki rasm/fayl yuboring!"
    )


# ─── /help ─────────────────────────────────────────────────────────────────────
async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "YORDAM\n\n"
        "Matn:         Shunchaki yozing\n"
        "Rasm:         Rasm yuboring (caption ixtiyoriy)\n"
        "Fayl qabul:   HTML/TXT/CSS/JS fayl yuboring\n\n"
        "HTML yaratish:\n"
        "  /html kalkulyator\n"
        "  /html chiroyli login sahifasi\n"
        "  yoki: html yoz: [tavsif]\n\n"
        "Faylni tuzatish:\n"
        "  HTML fayl yuboring + caption: tuzat\n\n"
        "/clear - Suhbatni tozalash\n\n"
        "Model: llama-3.2-11b-vision-preview"
    )


# ─── /clear ────────────────────────────────────────────────────────────────────
async def clear_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    conversation_history[update.effective_chat.id] = []
    await update.message.reply_text("Suhbat tarixi tozalandi!")


# ─── /html <tavsif> ────────────────────────────────────────────────────────────
async def html_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    args    = " ".join(context.args).strip()

    if not args:
        await update.message.reply_text(
            "Tavsif kiriting.\n"
            "Masalan: /html chiroyli login sahifasi"
        )
        return

    await update.message.chat.send_action("upload_document")

    prompt = (
        f"Quyidagi tavsif asosida to'liq, ishlaydigan bitta HTML fayl yoz:\n{args}\n\n"
        "Talablar:\n"
        "- Faqat bitta .html fayl (CSS va JS ichida bo'lsin)\n"
        "- Zamonaviy, chiroyli dizayn (gradient, shadow, rounded corners)\n"
        "- Mobil qurilmaga mos (responsive)\n"
        "- ```html ... ``` bloki ichiga yoz, boshqa izoh kerak emas"
    )

    reply     = await get_groq_response(chat_id, {"role": "user", "content": prompt})
    html_code = extract_html(reply)

    if html_code:
        filename = re.sub(r"[^a-z0-9_]", "_", args[:25].lower()) + ".html"
        await send_html_file(update, html_code, filename)
    else:
        await send_long(update, reply)


# ─── Matn xabarlari ────────────────────────────────────────────────────────────
async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id   = update.effective_chat.id
    user_text = update.message.text
    lower     = user_text.lower()

    # HTML fayl yaratib berish so'rovi
    html_triggers = [
        "html yoz", "html fayl", "html kod yoz",
        "html ber", "html yarat", "сделай html",
        "напиши html", "make html", "create html"
    ]
    wants_html = any(t in lower for t in html_triggers)

    await update.message.chat.send_action("upload_document" if wants_html else "typing")

    if wants_html:
        prompt = (
            f"{user_text}\n\n"
            "Bitta to'liq HTML fayl yoz (CSS va JS ichida).\n"
            "Zamonaviy, chiroyli, responsive dizayn.\n"
            "```html ... ``` bloki ichiga yoz."
        )
        reply     = await get_groq_response(chat_id, {"role": "user", "content": prompt})
        html_code = extract_html(reply)

        if html_code:
            await send_html_file(update, html_code, "page.html")
            # Kod bloksiz tushuntirma varsa yubor
            clean = re.sub(r"```[\s\S]*?```", "", reply).strip()
            if clean and len(clean) > 10:
                await send_long(update, clean[:1500])
        else:
            await send_long(update, reply)
    else:
        reply = await get_groq_response(chat_id, {"role": "user", "content": user_text})
        await send_long(update, reply)


# ─── Rasm xabarlari ────────────────────────────────────────────────────────────
async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    await update.message.chat.send_action("typing")

    photo = update.message.photo[-1]
    file  = await context.bot.get_file(photo.file_id)

    async with httpx.AsyncClient() as client:
        resp       = await client.get(file.file_path)
        image_b64  = base64.b64encode(resp.content).decode("utf-8")

    caption = update.message.caption or "Bu rasmni batafsil tahlil qilib ber"

    message = {
        "role": "user",
        "content": [
            {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{image_b64}"}},
            {"type": "text", "text": caption}
        ]
    }

    reply = await get_groq_response(chat_id, message)
    await send_long(update, reply)


# ─── Fayl xabarlari ────────────────────────────────────────────────────────────
async def handle_document(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id  = update.effective_chat.id
    document = update.message.document
    file_name = document.file_name or "fayl"
    mime_type = document.mime_type or ""
    ext       = os.path.splitext(file_name)[1].lower()

    allowed_types = [
        "text/html", "text/plain", "text/css",
        "text/javascript", "application/json",
        "text/x-python", "application/x-python-code"
    ]
    allowed_exts = [".html", ".htm", ".txt", ".css", ".js", ".json", ".py", ".md"]

    if mime_type not in allowed_types and ext not in allowed_exts:
        await update.message.reply_text(
            "Qo'llab-quvvatlanmagan fayl turi.\n"
            "Qabul qilinadigan: HTML, TXT, CSS, JS, JSON, PY, MD"
        )
        return

    await update.message.chat.send_action("typing")

    file = await context.bot.get_file(document.file_id)
    async with httpx.AsyncClient() as client:
        resp = await client.get(file.file_path)
        try:
            content = resp.content.decode("utf-8")
        except UnicodeDecodeError:
            content = resp.content.decode("latin-1")

    if len(content) > 50000:
        content = content[:50000] + "\n\n... [fayl qisqartirildi]"

    caption   = update.message.caption or f"Bu {ext} faylni tahlil qilib ber"
    lang      = ext[1:] if ext else "html"

    # Tuzatish so'rovi
    fix_words = ["tuzat", "fix", "исправь", "o'zgartir", "yangilangan", "update", "edit", "to'g'irla"]
    wants_fix = any(w in caption.lower() for w in fix_words)

    if wants_fix:
        await update.message.chat.send_action("upload_document")
        prompt = (
            f"{caption}\n\n```{lang}\n{content}\n```\n\n"
            "Tuzatilgan to'liq faylni ```html ... ``` bloki ichida yoz."
        )
        reply     = await get_groq_response(chat_id, {"role": "user", "content": prompt})
        html_code = extract_html(reply)

        if html_code:
            await send_html_file(update, html_code, "tuzatilgan_" + file_name)
            clean = re.sub(r"```[\s\S]*?```", "", reply).strip()
            if clean and len(clean) > 10:
                await send_long(update, clean[:1200])
        else:
            await send_long(update, reply)

    else:
        prompt = f"{caption}\n\n```{lang}\n{content}\n```"
        reply  = await get_groq_response(chat_id, {"role": "user", "content": prompt})

        # Javobda HTML kod bo'lsa — inline tugma taklif qilish
        html_code = extract_html(reply)
        clean_reply = re.sub(r"```[\s\S]*?```", "", reply).strip()

        if html_code and ext in [".html", ".htm"]:
            key = f"html_{update.message.message_id}"
            context.bot_data[key] = html_code
            keyboard = InlineKeyboardMarkup([[
                InlineKeyboardButton(
                    "HTML fayl sifatida yuklab olish",
                    callback_data=f"sendhtml:{update.message.message_id}"
                )
            ]])
            await send_long(update, clean_reply or "Tahlil tayyor!")
            await update.message.reply_text(
                "Javobdan HTML fayl yaratib beraymi?",
                reply_markup=keyboard
            )
        else:
            await send_long(update, reply)


# ─── Inline tugma callback ─────────────────────────────────────────────────────
async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.data.startswith("sendhtml:"):
        msg_id    = query.data.split(":")[1]
        html_code = context.bot_data.get(f"html_{msg_id}")

        if html_code:
            with tempfile.NamedTemporaryFile(
                mode="w", suffix=".html", encoding="utf-8", delete=False
            ) as f:
                f.write(html_code)
                tmp = f.name
            try:
                with open(tmp, "rb") as f:
                    await query.message.reply_document(
                        document=f,
                        filename="output.html",
                        caption="HTML fayl tayyor! Brauzerda oching."
                    )
            finally:
                os.unlink(tmp)
        else:
            await query.message.reply_text("Fayl topilmadi.")


# ─── Main ──────────────────────────────────────────────────────────────────────
def main():
    if not TELEGRAM_TOKEN:
        logger.error("TELEGRAM_TOKEN topilmadi!")
        return
    if not GROQ_API_KEY:
        logger.error("GROQ_API_KEY topilmadi!")
        return

    app = Application.builder().token(TELEGRAM_TOKEN).build()

    app.add_handler(CommandHandler("start",  start_command))
    app.add_handler(CommandHandler("help",   help_command))
    app.add_handler(CommandHandler("clear",  clear_command))
    app.add_handler(CommandHandler("html",   html_command))
    app.add_handler(CallbackQueryHandler(button_callback))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    app.add_handler(MessageHandler(filters.PHOTO,        handle_photo))
    app.add_handler(MessageHandler(filters.Document.ALL, handle_document))

    logger.info("Bot ishga tushdi!")
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
