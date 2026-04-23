# بوت تليجرام لتوليد الصور - المطور: بكري بيس
import os
import io
import json
import re
import requests
import random
from datetime import date, datetime
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance
import google.generativeai as genai
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes

# ===================== إعدادات البوت =====================
BOT_TOKEN = "8733069593:AAFNeMjYGntp5OdL8Qp6rWXZyHC4Xd7Fm4Q"
GEMINI_API_KEY = "AIzaSyBcqrpdbxunUAnbEtsGBUoGUt2W95hZUtU"
DEVELOPER_NAME = "بكري بيس"

genai.configure(api_key=GEMINI_API_KEY)
image_model = genai.ImageGenerationModel("gemini-2.5-flash-image")

# ===================== أنماط الصور =====================
STYLES = {
    "واقعي": "photorealistic, ultra HD, 8K, real life, professional photography",
    "كرتوني": "cartoon style, animated, Pixar style, colorful, smooth edges",
    "أنيمي": "anime style, manga, Japanese animation, large eyes, colorful",
    "زيتي": "oil painting, Van Gogh style, thick brush strokes, artistic",
    "مائي": "watercolor painting, soft colors, artistic, wet texture"
}

LIGHTING_STYLES = {
    "نهار": "natural daylight, soft shadows, golden hour, bright",
    "ليل": "night scene, moonlight, dark atmosphere, stars",
    "استوديو": "studio lighting, softboxes, professional, even lighting"
}

# ===================== الأزرار =====================
def get_main_keyboard():
    keyboard = [
        [InlineKeyboardButton("🎨 توليد صورة", callback_data="generate")],
        [InlineKeyboardButton("🖼️ تعديل صورة", callback_data="edit_image")],
        [InlineKeyboardButton("🎭 الأنماط", callback_data="styles")],
        [InlineKeyboardButton("💡 الإضاءة", callback_data="lighting")],
        [InlineKeyboardButton("👤 ملفي", callback_data="profile")],
        [InlineKeyboardButton("❓ المساعدة", callback_data="help")]
    ]
    return InlineKeyboardMarkup(keyboard)

def get_back_keyboard():
    return InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data="back")]])

def get_styles_keyboard():
    keyboard = []
    for name in STYLES.keys():
        keyboard.append([InlineKeyboardButton(name, callback_data=f"style_{name}")])
    keyboard.append([InlineKeyboardButton("🔙 رجوع", callback_data="back")])
    return InlineKeyboardMarkup(keyboard)

def get_lighting_keyboard():
    keyboard = []
    for name in LIGHTING_STYLES.keys():
        keyboard.append([InlineKeyboardButton(name, callback_data=f"light_{name}")])
    keyboard.append([InlineKeyboardButton("🔙 رجوع", callback_data="back")])
    return InlineKeyboardMarkup(keyboard)

# ===================== نظام المستخدمين =====================
USERS_FILE = "users.json"

def load_users():
    if os.path.exists(USERS_FILE):
        with open(USERS_FILE, 'r') as f:
            return json.load(f)
    return {}

def save_users(users):
    with open(USERS_FILE, 'w') as f:
        json.dump(users, f, indent=2)

def get_user(chat_id):
    users = load_users()
    chat_id_str = str(chat_id)
    if chat_id_str not in users:
        users[chat_id_str] = {
            "plan": "free",
            "daily_used": 0,
            "last_reset": str(date.today()),
            "total_generated": 0
        }
        save_users(users)
    return users[chat_id_str]

def update_user(chat_id, data):
    users = load_users()
    chat_id_str = str(chat_id)
    if chat_id_str in users:
        users[chat_id_str].update(data)
        save_users(users)

def get_remaining(chat_id):
    user = get_user(chat_id)
    if user["last_reset"] != str(date.today()):
        user["daily_used"] = 0
        user["last_reset"] = str(date.today())
        update_user(chat_id, {"daily_used": 0, "last_reset": str(date.today())})
    limits = {"free": 15, "standard": 100, "pro": 500, "ultra": 999999}
    daily_limit = limits.get(user["plan"], 15)
    return max(0, daily_limit - user["daily_used"])

def increment_counter(chat_id):
    user = get_user(chat_id)
    update_user(chat_id, {
        "daily_used": user["daily_used"] + 1,
        "total_generated": user["total_generated"] + 1
    })

# ===================== تعديل الصور =====================
def download_image(file_id):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/getFile"
    try:
        response = requests.get(url, params={"file_id": file_id})
        file_path = response.json().get("result", {}).get("file_path")
        if file_path:
            file_url = f"https://api.telegram.org/file/bot{BOT_TOKEN}/{file_path}"
            img_response = requests.get(file_url)
            return Image.open(io.BytesIO(img_response.content))
    except:
        pass
    return None

def apply_watermark(image):
    img = image.copy()
    draw = ImageDraw.Draw(img)
    font_size = max(20, int(min(img.size) / 30))
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", font_size)
    except:
        font = ImageFont.load_default()
    text = f"© {DEVELOPER_NAME}"
    bbox = draw.textbbox((0, 0), text, font=font)
    text_width = bbox[2] - bbox[0]
    text_height = bbox[3] - bbox[1]
    position = (img.width - text_width - 20, img.height - text_height - 20)
    draw.rectangle([position[0] - 10, position[1] - 5, position[0] + text_width + 10, position[1] + text_height + 5], fill=(0, 0, 0, 160))
    draw.text(position, text, font=font, fill=(255, 255, 255))
    return img

def edit_image(image, action, value=None):
    img = image.copy()
    if action == "resize":
        percent = value or 50
        new_size = (int(img.width * percent / 100), int(img.height * percent / 100))
        img = img.resize(new_size, Image.LANCZOS)
        return img, f"تم تغيير الحجم إلى {percent}%"
    elif action == "rotate":
        angle = value or 90
        img = img.rotate(angle, expand=True)
        return img, f"تم التدوير {angle} درجة"
    elif action == "brightness":
        factor = value / 50 if value else 1.5
        img = ImageEnhance.Brightness(img).enhance(factor)
        return img, "تم تعديل السطوع"
    elif action == "blackwhite":
        img = img.convert("L").convert("RGB")
        return img, "تم التحويل إلى أبيض وأسود"
    return img, "تم تعديل الصورة"

def parse_edit_command(command):
    cmd_lower = command.lower()
    numbers = re.findall(r'\d+', cmd_lower)
    value = int(numbers[0]) if numbers else None
    if any(w in cmd_lower for w in ["كبير", "صغير", "حجم"]):
        return "resize", value
    elif any(w in cmd_lower for w in ["دور", "تدوير"]):
        return "rotate", value
    elif any(w in cmd_lower for w in ["سطوع"]):
        return "brightness", value
    elif any(w in cmd_lower for w in ["اسود", "ابيض"]):
        return "blackwhite", None
    return None, None

# ===================== دوال البوت =====================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    remaining = get_remaining(chat_id)
    text = f"🌟 *مرحباً بك في بوت {DEVELOPER_NAME}*\n📊 صورك المتبقية: {remaining}\n🎨 أرسل وصف الصورة أو استخدم الأزرار"
    await update.message.reply_text(text, reply_markup=get_main_keyboard())

async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data
    if data == "back":
        await query.edit_message_text("🌟 القائمة الرئيسية", reply_markup=get_main_keyboard())
    elif data == "profile":
        await query.edit_message_text("👤 ملفك الشخصي", reply_markup=get_back_keyboard())
    elif data == "help":
        await query.edit_message_text("❓ المساعدة", reply_markup=get_back_keyboard())
    elif data == "styles":
        await query.edit_message_text("🎭 اختر النمط:", reply_markup=get_styles_keyboard())
    elif data == "lighting":
        await query.edit_message_text("💡 اختر الإضاءة:", reply_markup=get_lighting_keyboard())
    elif data.startswith("style_"):
        context.user_data['selected_style'] = data[6:]
        await query.edit_message_text(f"✅ تم اختيار النمط\nالآن اختر الإضاءة:", reply_markup=get_lighting_keyboard())
    elif data.startswith("light_"):
        context.user_data['selected_lighting'] = data[6:]
        await query.edit_message_text(f"✅ تم اختيار الإضاءة\n🎨 أرسل وصف الصورة", reply_markup=get_back_keyboard())
        context.user_data['mode'] = 'generate'
    elif data == "generate":
        await query.edit_message_text("🎨 أرسل وصف الصورة", reply_markup=get_back_keyboard())
        context.user_data['mode'] = 'generate'
    elif data == "edit_image":
        await query.edit_message_text("🖼️ أرسل الصورة", reply_markup=get_back_keyboard())
        context.user_data['mode'] = 'wait_image'

async def handle_generate(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    prompt = update.message.text.strip()
    if len(prompt) < 5:
        await update.message.reply_text("✏️ الوصف قصير جداً")
        return
    remaining = get_remaining(chat_id)
    if remaining <= 0:
        await update.message.reply_text("⚠️ تم استنفاذ حدك اليومي!")
        context.user_data['mode'] = None
        return
    style = context.user_data.get('selected_style', 'واقعي')
    lighting = context.user_data.get('selected_lighting', 'نهار')
    full_prompt = f"{prompt}, {STYLES.get(style, '')}, {LIGHTING_STYLES.get(lighting, '')}, high quality"
    await update.message.reply_text(f"🎨 جاري التوليد...\n🎭 {style} | 💡 {lighting}")
    try:
        response = image_model.generate_images(prompt=full_prompt, number_of_images=1, aspect_ratio="1:1")
        image = response.images[0]
        increment_counter(chat_id)
        await update.message.reply_photo(photo=image._image_bytes, caption=f"✨ {DEVELOPER_NAME}\n🎭 {style} | 💡 {lighting}\n📝 {prompt}")
        context.user_data['mode'] = None
    except Exception as e:
        await update.message.reply_text(f"❌ خطأ: {e}")

async def handle_edit(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.photo:
        context.user_data['edit_file_id'] = update.message.photo[-1].file_id
        await update.message.reply_text("✅ تم استلام الصورة\nاكتب أمر التعديل (مثال: كبير 50)")
        context.user_data['mode'] = 'wait_command'
    elif update.message.text and context.user_data.get('mode') == 'wait_command':
        file_id = context.user_data.get('edit_file_id')
        if not file_id:
            await update.message.reply_text("❌ لم يتم العثور على الصورة")
            return
        command = update.message.text.strip()
        await update.message.reply_text(f"🛠️ جاري التعديل: {command}")
        img = download_image(file_id)
        if not img:
            await update.message.reply_text("❌ فشل تحميل الصورة")
            return
        action, value = parse_edit_command(command)
        if action:
            edited_img, result = edit_image(img, action, value)
            edited_img = apply_watermark(edited_img)
            output = io.BytesIO()
            edited_img.save(output, format='JPEG', quality=90)
            output.seek(0)
            await update.message.reply_photo(photo=output.read(), caption=f"✨ {DEVELOPER_NAME}\n🛠️ {result}")
        else:
            await update.message.reply_text("❌ أمر غير معروف")
        context.user_data['mode'] = None
        context.user_data['edit_file_id'] = None

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    mode = context.user_data.get('mode')
    if mode == 'generate':
        await handle_generate(update, context)
    elif mode in ['wait_image', 'wait_command']:
        await handle_edit(update, context)
    else:
        remaining = get_remaining(update.effective_chat.id)
        await update.message.reply_text(f"🌟 استخدم الأزرار\n📊 صورك المتبقية: {remaining}", reply_markup=get_main_keyboard())

def main():
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(handle_callback))
    app.add_handler(MessageHandler(filters.PHOTO | filters.TEXT, handle_message))
    print(f"✅ بوت {DEVELOPER_NAME} يعمل...")
    app.run_polling()

if __name__ == "__main__":
    main()
