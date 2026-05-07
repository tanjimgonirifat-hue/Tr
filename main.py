import telebot
import pyotp
import requests
import random
import time
import os
import threading
import re
from flask import Flask
from faker import Faker

# --- আপনার দেওয়া কনফিগারেশন ---
TOKEN = '8619212784:AAGNRWitsKF5EScwGnTvhUMAzatrGjj2Glo' 
WEB_APP_URL = "https://script.google.com/macros/s/AKfycbyPUCH-LmF-WOs6SyTYJ0zXtEtqA__YzSDJpLkMTjZmbHgnWpCYb8FT3iDcO97ar-pQ/exec"

bot = telebot.TeleBot(TOKEN)
app = Flask(__name__)
fake = Faker()

user_tasks = {}

# --- ওয়েব সার্ভার (Render এর জন্য) ---
@app.route('/')
def home():
    return "✅ Tanjim's Real-time Bot is Running!"

# --- মেইল জেনারেটর (1secmail ব্যবহার করে) ---
def generate_email():
    username = fake.user_name() + str(random.randint(100, 999))
    domain = "1secmail.com"
    return username, domain

# --- ইনবক্স থেকে লাইভ ওটিপি রিড করা ---
def check_inbox(username, domain):
    try:
        url = f"https://www.1secmail.com/api/v1/?action=getMessages&login={username}&domain={domain}"
        messages = requests.get(url).json()
        if messages:
            msg_id = messages[0]['id']
            read_url = f"https://www.1secmail.com/api/v1/?action=readMessage&login={username}&domain={domain}&id={msg_id}"
            msg_content = requests.get(read_url).json()
            body = msg_content['textBody']
            # ৬ ডিজিটের ওটিপি খোঁজা
            otp = re.findall(r'\b\d{6}\b', body)
            return otp[0] if otp else None
    except:
        return None
    return None

# --- বাটন মেনু ---
def main_menu():
    markup = telebot.types.ReplyKeyboardMarkup(row_width=2, resize_keyboard=True)
    markup.add('🧾 কাজ শুরু', '📞 সাপোর্ট')
    return markup

# --- কমান্ড হ্যান্ডলার ---
@bot.message_handler(commands=['start'])
def send_welcome(message):
    bot.send_message(message.chat.id, f"👋 স্বাগতম {message.from_user.first_name}!\nএটি একটি রিয়েল-টাইম ওটিপি এবং ২এফএ সিস্টেম বট।", reply_markup=main_menu())

@bot.message_handler(func=lambda message: message.text == "🧾 কাজ শুরু")
def start_work(message):
    user, dom = generate_email()
    email = f"{user}@{dom}"
    password = fake.password(length=10)
    
    user_tasks[message.chat.id] = {"user": user, "dom": dom, "email": email, "pass": password}
    
    text = (f"╔════════════════════════╗\n"
            f"      📧 রিয়েল মেইল বরাদ্দ 📧\n"
            f"╚════════════════════════╝\n"
            f"📩 মেইল: `{email}`\n"
            f"🔑 পাস: `{password}`\n\n"
            f"⚠️ এই মেইল দিয়ে যেকোনো সাইটে সাইন-আপ করুন। ওটিপি পাঠালে নিচের বাটনে চাপুন।")
    
    markup = telebot.types.InlineKeyboardMarkup()
    markup.add(telebot.types.InlineKeyboardButton("🔄 ওটিপি চেক করুন (Live)", callback_data="check_otp"))
    bot.send_message(message.chat.id, text, reply_markup=markup, parse_mode="Markdown")

@bot.callback_query_handler(func=lambda call: call.data == "check_otp")
def otp_callback(call):
    data = user_tasks.get(call.message.chat.id)
    if not data:
        bot.answer_callback_query(call.id, "সেশন শেষ! আবার কাজ শুরু করুন।")
        return

    otp = check_inbox(data['user'], data['dom'])
    if otp:
        bot.send_message(call.message.chat.id, f"✅ **আপনার লাইভ ওটিপি: `{otp}`**\n\nএখন আপনার ২এফএ কী (2FA Key) টি পাঠান।", parse_mode="Markdown")
        bot.register_next_step_handler(call.message, get_2fa_key)
    else:
        bot.answer_callback_query(call.id, "❌ কোনো ওটিপি আসেনি। ইনবক্স খালি।", show_alert=True)

def get_2fa_key(message):
    key = message.text.replace(" ", "")
    try:
        # লাইভ ২এফএ কোড বের করা
        totp = pyotp.TOTP(key)
        live_code = totp.now() 
        user_tasks[message.chat.id]['2fa_key'] = key
        
        markup = telebot.types.InlineKeyboardMarkup()
        markup.add(telebot.types.InlineKeyboardButton("🚀 ফাইনাল সাবমিট", callback_data="final_submit"))
        
        bot.send_message(message.chat.id, f"🔐 আপনার লাইভ ২এফএ কোড: `{live_code}`\n\nসব ঠিক থাকলে নিচের বাটনে ক্লিক করে গুগল শিটে জমা দিন।", reply_markup=markup, parse_mode="Markdown")
    except:
        bot.send_message(message.chat.id, "❌ ভুল 2FA Key! সঠিক কি দিন।")

@bot.callback_query_handler(func=lambda call: call.data == "final_submit")
def final_submit(call):
    data = user_tasks.get(call.message.chat.id)
    if data:
        row_data = [str(time.ctime()), str(call.from_user.id), data['email'], data['pass'], data.get('2fa_key', 'N/A'), "Pending"]
        try:
            # গুগল শিটে ডাটা পাঠানো
            requests.post(WEB_APP_URL, json={"row": row_data}, timeout=15)
            bot.edit_message_text("🎉 অভিনন্দন! আপনার রিপোর্টটি সফলভাবে গুগল শিটে জমা হয়েছে।", call.message.chat.id, call.message.message_id)
            user_tasks.pop(call.message.chat.id, None)
        except:
            bot.send_message(call.message.chat.id, "❌ গুগল কানেকশন এরর!")

def run_web():
    port = int(os.environ.get("PORT", 5000))
    app.run(host='0.0.0.0', port=port)

if __name__ == '__main__':
    threading.Thread(target=run_web).start()
    print("✅ System Started...")
    bot.infinity_polling(timeout=10, long_polling_timeout=5)
  
