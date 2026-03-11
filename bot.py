
import os
import sqlite3
import random
import asyncio
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, ChatPermissions
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, ContextTypes, filters

TOKEN = os.getenv("BOT_TOKEN")

# ---------------- DATABASE ---------------- #
db = sqlite3.connect("bot.db", check_same_thread=False)
cursor = db.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS users(
user_id INTEGER,
username TEXT,
chat_id INTEGER
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS filters(
chat_id INTEGER,
word TEXT,
reply TEXT
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS welcomes(
chat_id INTEGER PRIMARY KEY,
text TEXT,
image TEXT
)
""")

db.commit()

captcha_answers = {}

# ---------------- ADMIN CHECK ---------------- #
async def is_admin(update: Update):
    member = await update.effective_chat.get_member(update.effective_user.id)
    return member.status in ["administrator","creator"]

# ---------------- START ---------------- #
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat.type == "private":
        keyboard = [
            [InlineKeyboardButton("➕ Add to Group", url="https://t.me/Novazonexi_bot?startgroup=true")],
            [InlineKeyboardButton("Help", callback_data="help")]
        ]
        await update.message.reply_text("NovaZoneXi Security Bot", reply_markup=InlineKeyboardMarkup(keyboard))
    else:
        keyboard = [
            [InlineKeyboardButton("⚙ Configure", callback_data="configure")],
            [InlineKeyboardButton("Help", callback_data="help")]
        ]
        await update.message.reply_text("Protection Enabled", reply_markup=InlineKeyboardMarkup(keyboard))

# ---------------- HELP ---------------- #
async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = """
Admin Commands

/configure
/ban
/unban
/mute
/unmute

/setwelcome
/setwelcomeimg

/filter
/removefilter
/delfilters

/tagall
"""
    await update.effective_message.reply_text(text)

# ---------------- CONFIGURE PANEL ---------------- #
async def configure(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_admin(update):
        return
    keyboard = [
        [InlineKeyboardButton("👋 Greetings", callback_data="greetings")],
        [InlineKeyboardButton("🔎 Filters", callback_data="filters")],
        [InlineKeyboardButton("⬅ Back", callback_data="back")]
    ]
    await update.message.reply_text("Control Panel", reply_markup=InlineKeyboardMarkup(keyboard))

# ---------------- BUTTON HANDLER ---------------- #
async def buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()

    if q.data == "help":
        await help_cmd(update, context)

    elif q.data == "configure":
        keyboard = [
            [InlineKeyboardButton("👋 Greetings", callback_data="greetings")],
            [InlineKeyboardButton("🔎 Filters", callback_data="filters")]
        ]
        await q.message.edit_text("Control Panel", reply_markup=InlineKeyboardMarkup(keyboard))

    elif q.data == "filters":
        keyboard = [
            [InlineKeyboardButton("➕ Add Filter", callback_data="addfilter")],
            [InlineKeyboardButton("➖ Remove Filter", callback_data="removefilter")],
            [InlineKeyboardButton("🗑 Delete All", callback_data="delfilters")],
            [InlineKeyboardButton("⬅ Back", callback_data="configure")]
        ]
        await q.message.edit_text("Filters Panel", reply_markup=InlineKeyboardMarkup(keyboard))

    elif q.data == "greetings":
        keyboard = [
            [InlineKeyboardButton("✏ Set Welcome", callback_data="setwelcome")],
            [InlineKeyboardButton("🖼 Set Welcome Image", callback_data="setwelcomeimg")],
            [InlineKeyboardButton("⬅ Back", callback_data="configure")]
        ]
        await q.message.edit_text("Welcome Settings", reply_markup=InlineKeyboardMarkup(keyboard))

# ---------------- SAVE USER ---------------- #
async def save_user(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.message.from_user
    cursor.execute("INSERT OR IGNORE INTO users VALUES (?,?,?)",
        (user.id, user.username, update.effective_chat.id))
    db.commit()

# ---------------- MODERATION ---------------- #
async def ban(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_admin(update):
        return
    if update.message.reply_to_message:
        uid = update.message.reply_to_message.from_user.id
        await update.effective_chat.ban_member(uid)
        await update.message.reply_text("User banned")

async def unban(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_admin(update):
        return
    if context.args:
        uid = int(context.args[0])
        await update.effective_chat.unban_member(uid)
        await update.message.reply_text("User unbanned")

async def mute(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_admin(update):
        return
    if update.message.reply_to_message:
        uid = update.message.reply_to_message.from_user.id
        await update.effective_chat.restrict_member(uid, ChatPermissions(can_send_messages=False))
        await update.message.reply_text("User muted")

async def unmute(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_admin(update):
        return
    if update.message.reply_to_message:
        uid = update.message.reply_to_message.from_user.id
        await update.effective_chat.restrict_member(uid, ChatPermissions(can_send_messages=True))
        await update.message.reply_text("User unmuted")

# ---------------- FILTERS ---------------- #
async def add_filter(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if len(context.args) < 2:
        return
    word = context.args[0].lower()
    reply = " ".join(context.args[1:])
    cursor.execute("INSERT INTO filters VALUES (?,?,?)",
        (update.effective_chat.id, word, reply))
    db.commit()
    await update.message.reply_text(f"{word} has been saved")

async def remove_filter(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        return
    word = context.args[0]
    cursor.execute("DELETE FROM filters WHERE chat_id=? AND word=?",
        (update.effective_chat.id, word))
    db.commit()
    await update.message.reply_text("Filter removed")

async def delete_filters(update: Update, context: ContextTypes.DEFAULT_TYPE):
    cursor.execute("DELETE FROM filters WHERE chat_id=?",
        (update.effective_chat.id,))
    db.commit()
    await update.message.reply_text("All filters deleted")

async def check_filters(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message:
        return
    text = update.message.text.lower()
    cursor.execute("SELECT word,reply FROM filters WHERE chat_id=?",
        (update.effective_chat.id,))
    rows = cursor.fetchall()
    for word, reply in rows:
        if word in text:
            await update.message.reply_text(reply)

# ---------------- TAGALL ---------------- #
async def tagall(update: Update, context: ContextTypes.DEFAULT_TYPE):
    cursor.execute("SELECT username FROM users WHERE chat_id=?",
        (update.effective_chat.id,))
    users = cursor.fetchall()
    msg = ""
    for u in users:
        if u[0]:
            msg += f"@{u[0]} "
    await update.message.reply_text(msg if msg else "No users stored yet.")

# ---------------- WELCOME ---------------- #
async def welcome(update: Update, context: ContextTypes.DEFAULT_TYPE):
    for user in update.message.new_chat_members:

        if user.is_bot:
            continue

        cursor.execute("INSERT OR IGNORE INTO users VALUES (?,?,?)",
            (user.id, user.username, update.effective_chat.id))
        db.commit()

        a = random.randint(1,9)
        b = random.randint(1,9)
        answer = a+b
        captcha_answers[user.id] = answer

        options = [answer, answer+1, answer-1, answer+2]
        random.shuffle(options)

        keyboard = []
        for o in options:
            keyboard.append([InlineKeyboardButton(str(o), callback_data=f"captcha_{user.id}_{o}")])

        await update.message.reply_text(
            f"Welcome {user.first_name}\nSolve {a}+{b}",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )

        asyncio.create_task(captcha_timeout(update,user.id))

        cursor.execute("SELECT text,image FROM welcomes WHERE chat_id=?",
            (update.effective_chat.id,))
        row = cursor.fetchone()

        if row:
            text,image = row
            if image:
                await context.bot.send_photo(
                    chat_id=update.effective_chat.id,
                    photo=image,
                    caption=text.replace("{user}", user.first_name)
                )
            elif text:
                await context.bot.send_message(
                    chat_id=update.effective_chat.id,
                    text=text.replace("{user}", user.first_name)
                )

async def captcha_timeout(update,uid):
    await asyncio.sleep(60)
    if uid in captcha_answers:
        try:
            await update.effective_chat.ban_member(uid)
            captcha_answers.pop(uid)
        except:
            pass

async def captcha_button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    data = query.data.split("_")
    user_id = int(data[1])
    answer = int(data[2])

    if query.from_user.id != user_id:
        await query.answer("This CAPTCHA is not for you", show_alert=True)
        return

    correct = captcha_answers.get(user_id)

    if correct and answer == correct:
        captcha_answers.pop(user_id)
        await query.message.edit_text("Verification successful. Welcome!")

# ---------------- WELCOME SETTINGS ---------------- #
async def set_welcome(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = " ".join(context.args)
    cursor.execute("REPLACE INTO welcomes(chat_id,text) VALUES (?,?)",
        (update.effective_chat.id,text))
    db.commit()
    await update.message.reply_text("Welcome message saved")

async def set_welcome_img(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message.reply_to_message:
        return
    if not update.message.reply_to_message.photo:
        return
    file_id = update.message.reply_to_message.photo[-1].file_id
    cursor.execute("UPDATE welcomes SET image=? WHERE chat_id=?",
        (file_id,update.effective_chat.id))
    db.commit()
    await update.message.reply_text("Welcome image saved")

# ---------------- MAIN ---------------- #
def main():
    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start",start))
    app.add_handler(CommandHandler("help",help_cmd))
    app.add_handler(CommandHandler("configure",configure))

    app.add_handler(CommandHandler("ban",ban))
    app.add_handler(CommandHandler("unban",unban))
    app.add_handler(CommandHandler("mute",mute))
    app.add_handler(CommandHandler("unmute",unmute))

    app.add_handler(CommandHandler("filter",add_filter))
    app.add_handler(CommandHandler("removefilter",remove_filter))
    app.add_handler(CommandHandler("delfilters",delete_filters))

    app.add_handler(CommandHandler("tagall",tagall))

    app.add_handler(CommandHandler("setwelcome",set_welcome))
    app.add_handler(CommandHandler("setwelcomeimg",set_welcome_img))

    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, check_filters))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, save_user))

    app.add_handler(MessageHandler(filters.StatusUpdate.NEW_CHAT_MEMBERS,welcome))

    app.add_handler(CallbackQueryHandler(buttons))
    app.add_handler(CallbackQueryHandler(captcha_button,pattern="captcha"))

    print("NovaZoneXi Bot Running")
    app.run_polling()

if __name__ == "__main__":
    main()
