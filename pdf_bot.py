import os
import sqlite3
import telebot
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton
import img2pdf
from dotenv import load_dotenv

# قراءة التوكن من ملف .env محلياً أو من Secrets على السيرفر
load_dotenv()
TOKEN = os.environ.get("BOT_TOKEN")
bot = telebot.TeleBot(TOKEN)

CHANNEL_USERNAME = "@levelup9571"  # اسم القناة
ADMIN_ID = 6030462664  # الآيدي الخاص بك
DAILY_LIMIT = 3
user_images = {}

# =========================================================
# قاعدة البيانات
# =========================================================
def init_db():
    conn = sqlite3.connect("bot_database.db")
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            usage_count INTEGER DEFAULT 0,
            is_vip INTEGER DEFAULT 0
        )
    ''')
    conn.commit()
    conn.close()

init_db()

def get_user_data(user_id):
    conn = sqlite3.connect("bot_database.db")
    cursor = conn.cursor()
    cursor.execute("SELECT usage_count, is_vip FROM users WHERE user_id = ?", (user_id,))
    row = cursor.fetchone()
    if not row:
        cursor.execute("INSERT INTO users (user_id, usage_count, is_vip) VALUES (?, 0, 0)", (user_id,))
        conn.commit()
        data = (0, 0)
    else:
        data = row
    conn.close()
    return data

def increment_usage(user_id):
    conn = sqlite3.connect("bot_database.db")
    cursor = conn.cursor()
    cursor.execute("UPDATE users SET usage_count = usage_count + 1 WHERE user_id = ?", (user_id,))
    conn.commit()
    conn.close()

# =========================================================
# الأدوات والتحقق
# =========================================================
def is_user_subscribed(user_id):
    try:
        member = bot.get_chat_member(CHANNEL_USERNAME, user_id)
        return member.status in ['member', 'administrator', 'creator']
    except Exception:
        return True

def force_sub_keyboard():
    markup = InlineKeyboardMarkup()
    markup.row(InlineKeyboardButton("📢 الاشتراك في القناة", url=f"https://t.me/{CHANNEL_USERNAME.replace('@', '')}"))
    markup.row(InlineKeyboardButton("✅ تفعيل البوت (تحقق)", callback_data='check_sub'))
    return markup

def main_menu():
    markup = InlineKeyboardMarkup()
    markup.row(InlineKeyboardButton("🖼️ تحويل صور إلى PDF", callback_data='service_img2pdf'))
    markup.row(InlineKeyboardButton("⭐ الاشتراك المدفوع (VIP)", callback_data='service_vip'))
    markup.row(InlineKeyboardButton("❓ طريقة الاستخدام والدعم", callback_data='service_help'))
    return markup

def convert_menu():
    markup = InlineKeyboardMarkup()
    markup.row(InlineKeyboardButton("⚙️ إنشاء ملف الـ PDF الآن", callback_data='make_pdf'))
    markup.row(InlineKeyboardButton("❌ إلغاء وحذف الصور", callback_data='cancel_images'))
    return markup

# =========================================================
# الأوامر والأزرار
# =========================================================
@bot.message_handler(commands=['start'])
def send_welcome(message):
    user_id = message.from_user.id
    if not is_user_subscribed(user_id):
        bot.send_message(message.chat.id, "⚠️ **يجب عليك الاشتراك في قناة البوت أولاً!**", parse_mode="Markdown", reply_markup=force_sub_keyboard())
        return

    usage_count, is_vip = get_user_data(user_id)
    status_text = "✨ حساب VIP (استخدام لا محدود)" if is_vip else f"📊 الاستخدام اليومي: ({usage_count}/{DAILY_LIMIT})"

    welcome_text = (
        f"👋 **أهلاً بك يا {message.from_user.first_name}!**\n"
        f"الحالة: {status_text}\n\n"
        "اختر الخدمة المطلوبة من الأسفل:"
    )
    bot.send_message(message.chat.id, welcome_text, parse_mode="Markdown", reply_markup=main_menu())

@bot.callback_query_handler(func=lambda call: True)
def handle_clicks(call):
    chat_id = call.message.chat.id
    user_id = call.from_user.id
    bot.answer_callback_query(call.id)

    if call.data == 'check_sub':
        if is_user_subscribed(user_id):
            bot.send_message(chat_id, "🎉 **تم التحقق بنجاح!**", reply_markup=main_menu())
        else:
            bot.send_message(chat_id, "❌ **لم تشترك في القناة بعد!**", reply_markup=force_sub_keyboard())
        return

    if call.data == 'service_img2pdf':
        usage_count, is_vip = get_user_data(user_id)
        if not is_vip and usage_count >= DAILY_LIMIT:
            bot.send_message(chat_id, "🚫 **لقد وصلت للحد الأقصى المجاني اليوم (3 عمليات).**\n\nقم بالترقية لـ ⭐ VIP للاستخدام اللامحدود!", reply_markup=main_menu())
            return

        user_images[user_id] = []
        bot.send_message(chat_id, "🖼️ **أرسل الصور الآن واحدة تلو الأخرى.**\nعند الانتهاء اضغط إنشاء PDF:", parse_mode="Markdown")

    elif call.data == 'make_pdf':
        generate_pdf(chat_id, user_id)

    elif call.data == 'cancel_images':
        clean_user_images(user_id)
        bot.send_message(chat_id, "❌ تم إلغاء العملية.", reply_markup=main_menu())

    elif call.data == 'service_vip':
        text = (
            "⭐ **ترقية الحساب إلى VIP**\n\n"
            "• تحويل بلا حدود يومياً.\n"
            "• معالجة فائقة السرعة.\n\n"
            "📲 **للتفعيل تواصل معنا:** @YourUsername"
        )
        bot.send_message(chat_id, text, parse_mode="Markdown")

    elif call.data == 'service_help':
        bot.send_message(chat_id, "❓ أرسل الصور، اضغط إنشاء PDF، وسيقوم البوت بالباقي!")

# =========================================================
# الصور والتحويل
# =========================================================
@bot.message_handler(content_types=['photo'])
def handle_photos(message):
    user_id = message.from_user.id
    chat_id = message.chat.id

    if user_id not in user_images:
        user_images[user_id] = []

    file_info = bot.get_file(message.photo[-1].file_id)
    downloaded_file = bot.download_file(file_info.file_path)

    image_name = f"image_{user_id}_{len(user_images[user_id])}.jpg"
    with open(image_name, 'wb') as new_file:
        new_file.write(downloaded_file)

    user_images[user_id].append(image_name)
    bot.reply_to(message, f"✅ تم استلام الصورة رقم ({len(user_images[user_id])}).", reply_markup=convert_menu())

def generate_pdf(chat_id, user_id):
    images = user_images.get(user_id, [])
    if not images:
        bot.send_message(chat_id, "⚠️ لم تقم بإرسال صور بعد!")
        return

    msg = bot.send_message(chat_id, "⏳ جاري تحويل الصور...")
    pdf_filename = f"document_{user_id}.pdf"

    try:
        with open(pdf_filename, "wb") as f:
            f.write(img2pdf.convert(images))

        with open(pdf_filename, "rb") as f:
            bot.send_document(chat_id, f, caption="📄 تفضل ملف الـ PDF الخاص بك!")
            increment_usage(user_id)

    except Exception as e:
        bot.send_message(chat_id, f"❌ حدث خطأ: {e}")

    finally:
        bot.delete_message(chat_id, msg.message_id)
        clean_user_images(user_id)
        if os.path.exists(pdf_filename):
            os.remove(pdf_filename)

def clean_user_images(user_id):
    if user_id in user_images:
        for img in user_images[user_id]:
            if os.path.exists(img):
                os.remove(img)
        user_images[user_id] = []

# =========================================================
# أمر الإذاعة للأدمن
# =========================================================
@bot.message_handler(commands=['bc'])
def broadcast(message):
    if message.from_user.id != ADMIN_ID:
        return

    msg_to_send = message.text.replace('/bc ', '')
    if not msg_to_send or msg_to_send == '/bc':
        bot.reply_to(message, "⚠️ اكتب الرسالة بعد الأمر هكذا:\n`/bc أهلاً بكم في البوت`", parse_mode="Markdown")
        return

    conn = sqlite3.connect("bot_database.db")
    cursor = conn.cursor()
    cursor.execute("SELECT user_id FROM users")
    users = cursor.fetchall()
    conn.close()

    success = 0
    for u in users:
        try:
            bot.send_message(u[0], msg_to_send)
            success += 1
        except Exception:
            pass

    bot.reply_to(message, f"📢 تم إرسال الإعلان إلى ({success}) مستخدم بنجاح!")

# =========================================================
# التشغيل
# =========================================================
print("✅ البوت جاهز ويعمل بآمان...")
bot.infinity_polling()