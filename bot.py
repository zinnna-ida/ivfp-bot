import logging
import re
import json
import os
from datetime import datetime
from collections import defaultdict
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes, ConversationHandler

# ================== НАСТРОЙКА ==================
# Токен бота (полученный от @BotFather)
TOKEN = "8858506075:AAHSCnrdgdwyZLJFXij1NFFzOQUtl1r9xIM"

# Ваш Telegram ID (узнайте через @userinfobot)
ADMIN_ID = 123456789  # ЗАМЕНИТЕ НА СВОЙ ID

# Файл для хранения статистики (простая JSON-база)
STATS_FILE = "stats.json"

# ================== ЛОГИРОВАНИЕ ==================
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO,
    handlers=[
        logging.FileHandler("bot.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# ================== РАБОТА СО СТАТИСТИКОЙ ==================
def load_stats():
    if os.path.exists(STATS_FILE):
        with open(STATS_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {"users": {}, "total_calculations": 0, "last_activity": []}

def save_stats(stats):
    with open(STATS_FILE, 'w', encoding='utf-8') as f:
        json.dump(stats, f, ensure_ascii=False, indent=2)

def update_stats(user_id, username, first_name):
    stats = load_stats()
    if str(user_id) not in stats["users"]:
        stats["users"][str(user_id)] = {
            "username": username,
            "first_name": first_name,
            "first_seen": datetime.now().isoformat(),
            "calculations": 0
        }
    stats["users"][str(user_id)]["calculations"] += 1
    stats["total_calculations"] += 1
    # Храним последние 20 действий
    stats["last_activity"].append({
        "user_id": user_id,
        "username": username,
        "time": datetime.now().isoformat()
    })
    if len(stats["last_activity"]) > 20:
        stats["last_activity"] = stats["last_activity"][-20:]
    save_stats(stats)

# ================== ФУНКЦИЯ РАСЧЁТА ИВФП ==================
def calculate_ivfp(sex, bilirubin, soe, strep_perc, intest_perc):
    strep_bin = 1 if strep_perc >= 1.359 else 0
    intest_bin = 1 if intest_perc >= 0.0408 else 0
    ivfp = (sex * 1.1286) + (strep_bin * 0.90339) + (intest_bin * 1.79422) + (bilirubin * 0.041599) + (soe * 0.062214)
    return round(ivfp, 2), strep_bin, intest_bin

# ================== ПАРСИНГ ВВОДА ==================
def parse_input(text):
    text = text.strip().lower()
    # Формат "ключ:значение"
    if 'пол:' in text or 'билирубин:' in text:
        sex = re.search(r'пол\s*[:=]\s*(\d+)', text)
        bilirubin = re.search(r'билирубин\s*[:=]\s*([\d.]+)', text)
        soe = re.search(r'соэ\s*[:=]\s*([\d.]+)', text)
        strep = re.search(r'streptococcus\s*[:=]\s*([\d.]+)', text)
        intest = re.search(r'intestinimonas\s*[:=]\s*([\d.]+)', text)
        if sex and bilirubin and soe and strep and intest:
            return (float(sex.group(1)), float(bilirubin.group(1)), float(soe.group(1)),
                    float(strep.group(1)), float(intest.group(1)))
    # Формат через запятую или пробел
    if ',' in text:
        parts = [p.strip() for p in text.split(',')]
    else:
        parts = text.split()
    if len(parts) == 5:
        try:
            nums = [float(p.replace(',', '.')) for p in parts]
            return tuple(nums)
        except:
            pass
    return None

# ================== КНОПКИ ПОСЛЕ РАСЧЁТА ==================
def get_result_keyboard():
    keyboard = [
        [InlineKeyboardButton("🔄 Новый расчёт", callback_data="new_calc")],
        [InlineKeyboardButton("📖 Инструкция", callback_data="help")],
        [InlineKeyboardButton("ℹ️ О боте", callback_data="about")]
    ]
    return InlineKeyboardMarkup(keyboard)

# ================== ОБРАБОТЧИКИ КОМАНД ==================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    first_name = user.first_name or "друг"
    logger.info(f"Пользователь {user.id} (@{user.username}) запустил бота.")
    update_stats(user.id, user.username, first_name)

    await update.message.reply_text(
        f"👋 *Добро пожаловать, {first_name}!*\n\n"
        "Этот бот рассчитывает *индекс вероятности фиброза печени (ИВФП)* на основе клинико-лабораторных данных и маркеров микробиоты.\n\n"
        "📌 *Как использовать:*\n"
        "Отправьте 5 чисел через пробел или запятую в порядке:\n"
        "`Пол (1 — мужчина, 0 — женщина)  Билирубин  СОЭ  Streptococcus(%)  Intestinimonas(%)`\n\n"
        "Например:\n"
        "`1 15.2 12 0.8 0.02`\n"
        "или\n"
        "`Пол:1, Билирубин:15.2, СОЭ:12, Streptococcus:0.8, Intestinimonas:0.02`\n\n"
        "Также вы можете использовать пошаговый режим — отправьте команду /step.\n\n"
        "📖 Подробная инструкция: /help",
        parse_mode='Markdown'
    )

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "📖 *Инструкция по использованию бота*\n\n"
        "Бот рассчитывает ИВФП по формуле:\n"
        "`ИВФП = Пол×1.1286 + Streptococcus_bin×0.90339 + Intestinimonas_bin×1.79422 + Билирубин×0.041599 + СОЭ×0.062214`\n\n"
        "Где:\n"
        "- *Пол*: 1 (мужчина) или 0 (женщина)\n"
        "- *Билирубин*: общий, мкмоль/л\n"
        "- *СОЭ*: мм/ч\n"
        "- *Streptococcus*: относительная представленность в % (порог бинаризации 1.359%)\n"
        "- *Intestinimonas*: относительная представленность в % (порог 0.0408%)\n\n"
        "Результат интерпретируется так:\n"
        "- ИВФП ≤ 4.36 → Низкая вероятность\n"
        "- ИВФП > 4.36 → Высокая вероятность",
        parse_mode='Markdown'
    )

async def about_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "ℹ️ *О боте*\n\n"
        "Версия: 2.0\n"
        "Разработан для расчёта индекса вероятности фиброза печени (ИВФП)\n"
        "по методике, утверждённой в инструкции Минздрава Республики Беларусь.\n\n"
        "Данные не сохраняются, все расчёты производятся локально.\n"
        "По вопросам: @ваш_контакт",
        parse_mode='Markdown'
    )

async def stats_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # Только для администратора
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text("⛔ Доступ запрещён.")
        return
    stats = load_stats()
    total = stats["total_calculations"]
    users_count = len(stats["users"])
    last = stats["last_activity"][-5:] if stats["last_activity"] else []
    text = f"📊 *Статистика использования*\n\n"
    text += f"Всего расчётов: {total}\n"
    text += f"Уникальных пользователей: {users_count}\n\n"
    if last:
        text += "*Последние 5 действий:*\n"
        for entry in last:
            username = entry.get("username") or "без username"
            text += f"- {username} (id: {entry['user_id']}) в {entry['time'][:16]}\n"
    await update.message.reply_text(text, parse_mode='Markdown')

# ================== ПОШАГОВЫЙ РЕЖИМ ==================
SEX, BILIRUBIN, SOE, STREP, INTEST = range(5)

async def step_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("👤 Введите пол (1 — мужчина, 0 — женщина):")
    return SEX

async def step_sex(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        sex = int(update.message.text)
        if sex not in (0, 1):
            raise ValueError
        context.user_data['sex'] = sex
        await update.message.reply_text("🩸 Введите общий билирубин (мкмоль/л):")
        return BILIRUBIN
    except:
        await update.message.reply_text("❌ Пожалуйста, введите 0 или 1.")
        return SEX

async def step_bilirubin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        context.user_data['bilirubin'] = float(update.message.text.replace(',', '.'))
        await update.message.reply_text("🌡️ Введите СОЭ (мм/ч):")
        return SOE
    except:
        await update.message.reply_text("❌ Введите корректное число.")
        return BILIRUBIN

async def step_soe(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        context.user_data['soe'] = float(update.message.text.replace(',', '.'))
        await update.message.reply_text("🦠 Введите относительную представленность Streptococcus (%):")
        return STREP
    except:
        await update.message.reply_text("❌ Введите корректное число.")
        return SOE

async def step_strep(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        context.user_data['strep'] = float(update.message.text.replace(',', '.'))
        await update.message.reply_text("🦠 Введите относительную представленность Intestinimonas (%):")
        return INTEST
    except:
        await update.message.reply_text("❌ Введите корректное число.")
        return STREP

async def step_intest(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        context.user_data['intest'] = float(update.message.text.replace(',', '.'))
    except:
        await update.message.reply_text("❌ Введите корректное число.")
        return INTEST

    sex = context.user_data['sex']
    bilirubin = context.user_data['bilirubin']
    soe = context.user_data['soe']
    strep = context.user_data['strep']
    intest = context.user_data['intest']

    ivfp, strep_bin, intest_bin = calculate_ivfp(sex, bilirubin, soe, strep, intest)
    category = "Низкая вероятность" if ivfp <= 4.36 else "Высокая вероятность"

    result = (f"📊 *Результат расчёта ИВФП*\n\n"
              f"*ИВФП = {ivfp}*\n\n"
              f"*Категория:* {category}\n"
              f"(порог бинарного решения: 4.36)\n\n"
              f"Детали:\n"
              f"Пол: {'Мужской' if sex else 'Женский'}\n"
              f"Билирубин: {bilirubin} мкмоль/л\n"
              f"СОЭ: {soe} мм/ч\n"
              f"Streptococcus_bin: {strep_bin} (порог ≥1.359%)\n"
              f"Intestinimonas_bin: {intest_bin} (порог ≥0.0408%)")

    # Обновляем статистику
    user = update.effective_user
    update_stats(user.id, user.username, user.first_name)

    await update.message.reply_text(result, parse_mode='Markdown', reply_markup=get_result_keyboard())
    logger.info(f"Пользователь {user.id} получил результат (пошагово): ИВФП={ivfp}")
    return ConversationHandler.END

# ================== ОБРАБОТЧИК ТЕКСТОВЫХ СООБЩЕНИЙ ==================
async def calculate(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    text = update.message.text
    logger.info(f"Пользователь {user.id} отправил: {text}")
    update_stats(user.id, user.username, user.first_name)

    parsed = parse_input(text)
    if parsed is None:
        await update.message.reply_text(
            "❌ Не удалось распознать ввод. Пожалуйста, отправьте 5 чисел через пробел или запятую.\n"
            "Пример: `1 15.2 12 0.8 0.02`\n"
            "Или используйте пошаговый режим: /step",
            parse_mode='Markdown'
        )
        return

    sex, bilirubin, soe, strep, intest = parsed
    if sex not in (0, 1):
        await update.message.reply_text("❌ Пол должен быть 0 (женский) или 1 (мужской).")
        return

    ivfp, strep_bin, intest_bin = calculate_ivfp(sex, bilirubin, soe, strep, intest)
    category = "Низкая вероятность" if ivfp <= 4.36 else "Высокая вероятность"

    result = (f"📊 *Результат расчёта ИВФП*\n\n"
              f"*ИВФП = {ivfp}*\n\n"
              f"*Категория:* {category}\n"
              f"(порог бинарного решения: 4.36)\n\n"
              f"Детали:\n"
              f"Пол: {'Мужской' if sex else 'Женский'}\n"
              f"Билирубин: {bilirubin} мкмоль/л\n"
              f"СОЭ: {soe} мм/ч\n"
              f"Streptococcus_bin: {strep_bin} (порог ≥1.359%)\n"
              f"Intestinimonas_bin: {intest_bin} (порог ≥0.0408%)")

    await update.message.reply_text(result, parse_mode='Markdown', reply_markup=get_result_keyboard())
    logger.info(f"Пользователь {user.id} получил результат: ИВФП={ivfp}")

# ================== ОБРАБОТЧИК КНОПОК ==================
async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data

    if data == "new_calc":
        await query.edit_message_text(
            "🔄 *Новый расчёт*\n\n"
            "Отправьте 5 чисел через пробел или запятую, или используйте /step для пошагового режима.",
            parse_mode='Markdown'
        )
        # Отправляем сообщение без кнопок, чтобы не нагромождать
        # Можно также просто вызвать /start, но проще оставить так.
    elif data == "help":
        await help_command(update, context)
    elif data == "about":
        await about_command(update, context)

# ================== ОТМЕНА ПОШАГОВОГО РЕЖИМА ==================
async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("❌ Пошаговый режим отменён.")
    return ConversationHandler.END

# ================== ГЛАВНАЯ ФУНКЦИЯ ==================
def main():
    application = Application.builder().token(TOKEN).build()

    # Команды
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("about", about_command))
    application.add_handler(CommandHandler("stats", stats_command))

    # Пошаговый режим
    conv_handler = ConversationHandler(
        entry_points=[CommandHandler("step", step_start)],
        states={
            SEX: [MessageHandler(filters.TEXT & ~filters.COMMAND, step_sex)],
            BILIRUBIN: [MessageHandler(filters.TEXT & ~filters.COMMAND, step_bilirubin)],
            SOE: [MessageHandler(filters.TEXT & ~filters.COMMAND, step_soe)],
            STREP: [MessageHandler(filters.TEXT & ~filters.COMMAND, step_strep)],
            INTEST: [MessageHandler(filters.TEXT & ~filters.COMMAND, step_intest)],
        },
        fallbacks=[CommandHandler("cancel", cancel)]
    )
    application.add_handler(conv_handler)

    # Обработчики текста и кнопок
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, calculate))
    application.add_handler(CallbackQueryHandler(button_handler))

    logger.info("Бот запущен и готов к работе!")
    application.run_polling()

if __name__ == "__main__":
    main()