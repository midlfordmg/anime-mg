from zoneinfo import ZoneInfo
import telebot
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton
import calendar
import datetime
import time
from pybooru import Danbooru
import threading
import sqlite3
import os
import random

print("ArknightsBot v1.2.1 TG2TG")
print("By midlford_mg")

danbooruClient = Danbooru("danbooru", username=os.environ['DANBOORU_USERNAME'], api_key=os.environ['DANBOORU_API_KEY'])


def init_db():
    with sqlite3.connect('images.db') as conn:
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS Images (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                DanbooruID INTEGER,
                post_text TEXT,
                file_url TEXT,
                source_url TEXT
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS ScheduledQueue (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                DanbooruID INTEGER,
                unix_time INTEGER
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS PrecheckQueue (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                DanbooruID INTEGER,
                unix_time INTEGER
            )
        """)
init_db()


teleClient = telebot.TeleBot(os.environ['TELEGRAM_BOT_TOKEN'])
chat_id = int(os.environ['TELEGRAM_CHAT_ID'])
channel_id = int(os.environ['TELEGRAM_CHANNEL_ID'])

webs = {"pixiv.com":"Pixiv", "x.com":"X", "twitter.com":"X", "pximg":"Pixiv"}
blacklist = ["sex", "nude", "nipples", "penis", "pussy", "futanari", "cum", "official_art"]

isToday, isThisMonth, isProcessing, isCorrect = False, False, False, False


class TeleBot:
    def __init__(self, tele_client, danbooru_client, chat_id, channel_id):
        self.danbooru = danbooru_client
        self.teleBot = tele_client
        self.lastid = 0
        self.animage_id = 0
        self.chat = chat_id
        self.channel = channel_id

    def gen_markup(self, danbooruID=None, isBack=False):
        if isBack:
            danbooruID = self.dbID
        markup = InlineKeyboardMarkup()
        markup.row_width = 2
        markup.add(InlineKeyboardButton("На публикацию", callback_data=f"publicate_{danbooruID}"),
                   InlineKeyboardButton("Удалить", callback_data=f"delete_{danbooruID}"))
        return markup

    def regular_pars(self):
        while True:
            time.sleep(5)
            self.danbooruPars()

    def danbooruPars(self):
        try:
            post = self.danbooru.post_list(limit=1, page=1, tags="arknights")
            post = post[0]
            if post['id'] == self.lastid:
                return
            else:
                self.lastid = post['id']
                print(self.lastid)
            self.danbooruGrab(post)
        except Exception as e:
            print(f"Произошла ошибка при парсинге: {e}")

    def danbooruGrab(self, post):
        tags = post['tag_string'].split()
        for check in tags:
            if check in blacklist:
                print("BlackList return")
                return
        try:
            file_url = post['file_url']
        except KeyError:
            print("KeyError return")
            return
        now = int(datetime.datetime.now(ZoneInfo("Europe/Moscow")).timestamp())
        target = now + 600
        with sqlite3.connect('images.db') as con:
            cursor = con.cursor()
            cursor.execute("""
                INSERT INTO PrecheckQueue (DanbooruID, unix_time)
                VALUES (?, ?)
            """, (post['id'], target))
            print(f"Отложил следующее: {post['id']}, на время {target} (текущее время {now})")

    def danbooruSuperGrab(self, danbooru_id):
        global isCorrect
        isCorrect = False
        try:
            post = self.danbooru.post_list(limit=1, page=1, tags=f"id:{danbooru_id}")
        except Exception as e:
            print(f"Критическая ошибка при вторичной обработке поста: {e}")
            return
        post = post[0]
        tags = post['tag_string'].split()
        for check in tags:
            if check in blacklist:
                print("BlackList return")
                return
        try:
            file_url = post['file_url']
        except KeyError:
            print("KeyError return")
            return
        source_url, danbooruID, artist = post['source'], post['id'], post['tag_string_artist']
        if "pximg" in source_url:
            source_url = "https://www.pixiv.net/en/artworks/" + str(post['pixiv_id'])
        characters = self.format_characters(post['tag_string_character'])
        if "endfield" in post['tag_string']:
            message = characters + "\n" + "#Arknights #Endfield" + "\n\n" + f"by {artist}" if artist else characters + "\n" + "#Arknights #Endfield" + "\n\n"
        else:
            message = characters + "\n" + "#Arknights" + "\n\n" + f"by {artist}" if artist else characters + "\n" + "#Arknights" + "\n\n"
        message = message.replace("_(", " (").replace("'", "")
        for site in webs:
            if site in source_url:
                message = message + f" | from {webs[site]}" if artist else message + f"from {webs[site]}"
                isCorrect = True
        if not isCorrect:
            source_url = f"https://danbooru.donmai.us/posts/{str(post['id'])}"
            message = message + f" | from Danbooru" if artist else message + "from Danbooru"
        file_ext = post['file_ext']
        file_size = post['file_size'] / 1000 / 1024
        if post['file_size'] > 10000000:
            try:
                self.teleBot.send_photo(self.chat, post['large_file_url'], caption = message + "\n\n" + source_url + "\n\n" + file_ext + f" {file_size} Mb", reply_markup=self.gen_markup(danbooruID))
                self.save_image_data(danbooruID, message, post['large_file_url'], source_url)
            except Exception as e:
                print(f"Ошибка постинга в канал управления: {e}")
        else:
            try:
                self.teleBot.send_photo(self.chat, file_url, caption = message + "\n\n" + source_url + "\n\n" + file_ext + f" {file_size} Mb", reply_markup=self.gen_markup(danbooruID))
                self.save_image_data(danbooruID, message, file_url, source_url)
            except Exception as e:
                print(f"Ошибка постинга в канал управления: {e}")
        return

    def format_characters(self, tag_string):
        text = ""
        for tag in tag_string.split():
            if tag == "female_endministrator_(arknights)" or tag == "male_endministrator_(arknights)":
                continue
            tag = tag.replace('_(arknights)', '')
            if "_" in tag:
                if "_(" in tag:
                    continue
                if "_the_" in tag:
                    continue
                else:
                    q = tag.find("_") + 1
                    tag = tag[:q] + tag[q].upper() + tag[q + 1:]
                    text += f"\n#{tag[0].upper() + tag[1:]}@arknightsmg"
                    print(text)
            else:
                text += f"\n#{tag[0].upper() + tag[1:]}@arknightsmg"
                print(text)
        return text

    def save_image_data(self, danbooruID, post_text, file_url, source_url):
        with sqlite3.connect('images.db') as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO Images (DanbooruID, post_text, file_url, source_url)
                VALUES (?, ?, ?, ?)
            """, (danbooruID, post_text, file_url, source_url))

    def start(self):
        timer_thread = threading.Thread(target=self.regular_pars)
        timer_thread.daemon = True
        timer_thread.start()
        dateTime_thread = threading.Thread(target=self.calendar)
        dateTime_thread.daemon = True
        dateTime_thread.start()
        scheduler_thread = threading.Thread(target=self.scheduler)
        scheduler_thread.daemon = True
        scheduler_thread.start()
        pre_scheduler_thread = threading.Thread(target=self.preScheduler)
        pre_scheduler_thread.daemon = True
        pre_scheduler_thread.start()

    def calendar(self):
        now = datetime.datetime.now()
        year = now.year
        for month in range(1, 13):
            with sqlite3.connect('images.db') as cond:
                cursord = cond.cursor()
                cursord.execute(f"""CREATE TABLE IF NOT EXISTS year{year}_month{month}(
                                id INTEGER PRIMARY KEY AUTOINCREMENT,
                                day INTEGER,
                                unixDay INTEGER)""")
                cursord.execute(f'SELECT day FROM year{year}_month{month} WHERE day=?', (10,))
                ali = cursord.fetchall()
            if not ali:
                my_calendar = calendar.monthcalendar(year, month)
                dates = []
                for i in my_calendar:
                    for q in i:
                        if q != 0:
                            if len(str(q)) == 1:
                                q = str(f"0{q}")
                                dates.append(q)
                            else:
                                dates.append(str(q))
                with sqlite3.connect('images.db') as cond:
                    cursord = cond.cursor()
                    for z in dates:
                        dtz = datetime.datetime.fromisoformat(f"{year}-{f'0{month}' if len(str(month)) == 1 else month}-{z} 00:00:00")
                        print(dtz)
                        dt = dtz.replace(tzinfo=ZoneInfo("Europe/Moscow"))
                        d = dt.timestamp()
                        cursord.execute(f"INSERT INTO year{year}_month{month} (day, unixDay) VALUES (?, ?)", (z, d))
                        cursord.execute(f"""CREATE TABLE IF NOT EXISTS  year{year}_month{month}_day{z} (
                                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                                    hour INTEGER,
                                    unixHour INTEGER,
                                    danbooruID INTEGER)""")
                        for b in range(0, 24):
                            cond.execute(f"INSERT INTO year{year}_month{month}_day{z} (hour, unixHour) VALUES (?, ?)", (b, d))
                            d += 3600

    def gen_markup_edit(self, danbooruID=None):
        if danbooruID is not None:
            self.dbID = danbooruID
        print(self.dbID)
        if self.dbID is None:
            self.teleBot.send_message(self.chat, "dbID не установлен")
            raise ValueError("dbID не установлен")
        markup = InlineKeyboardMarkup()
        markup.row_width = 4
        markup.add(InlineKeyboardButton("Январь", callback_data=f"month_1"),
                   InlineKeyboardButton("Февраль", callback_data=f"month_2"),
                   InlineKeyboardButton("Март", callback_data=f"month_3"),
                   InlineKeyboardButton("Апрель", callback_data=f"month_4"),
                   InlineKeyboardButton("Май", callback_data=f"month_5"),
                   InlineKeyboardButton("Июнь", callback_data=f"month_6"),
                   InlineKeyboardButton("Июль", callback_data=f"month_7"),
                   InlineKeyboardButton("Август", callback_data=f"month_8"),
                   InlineKeyboardButton("Сентябрь", callback_data=f"month_9"),
                   InlineKeyboardButton("Октябрь", callback_data=f"month_10"),
                   InlineKeyboardButton("Ноябрь", callback_data=f"month_11"),
                   InlineKeyboardButton("Декабрь", callback_data=f"month_12"),
                   InlineKeyboardButton("Назад", callback_data=f"month_back"))
        return markup

    def calendar_execute_month(self, month=None):
        if month is not None:
            self.monthly = month
        print(self.monthly)
        now = datetime.datetime.now()
        year = now.year
        with sqlite3.connect('images.db') as cord:
            cursorr = cord.cursor()
            cursorr.execute(f"SELECT day FROM year{year}_month{self.monthly}")
            x = cursorr.fetchall()
        markup = InlineKeyboardMarkup()
        markup.row_width = 7
        buttons = []
        for z in x:
            buttons.append(InlineKeyboardButton(f"{z[0]}", callback_data=f"day_{z[0]}"))
        markup.add(*buttons)
        bottom_button = InlineKeyboardButton(f"Назад", callback_data=f"day_back")
        markup.row(bottom_button)
        return markup

    def calendar_execute_day(self, day=None):
        if len(str(day)) == 1:
            day = "0" + str(day)
        if day is not None:
            self.day = day
        print(self.day)
        now = datetime.datetime.now()
        year = now.year
        with sqlite3.connect('images.db') as cord:
            cursorr = cord.cursor()
            cursorr.execute(f"SELECT hour, danbooruID FROM year{year}_month{self.monthly}_day{self.day}")
            buttons = []
            q = cursorr.fetchall()
        markup = InlineKeyboardMarkup()
        markup.row_width = 4
        for z in q:
            if z[1] == None:
                buttons.append(InlineKeyboardButton(f"{z[0]}", callback_data=f"hour_{z[0]}"))
            else:
                buttons.append(InlineKeyboardButton(f"X", callback_data=f"close"))
        markup.add(*buttons)
        bottom_button = InlineKeyboardButton(f"Назад", callback_data=f"hour_back")
        markup.row(bottom_button)
        return markup

    def tg_posting(self, hour, call_id, chat_id, msg_id):
        global isProcessing
        isProcessing = True
        with sqlite3.connect('images.db') as cord:
            cursorr = cord.cursor()
            cursorr.execute(f"SELECT unixHour FROM year{datetime.datetime.now().year}_month{self.monthly}_day{self.day} WHERE hour = ?", (hour,))
            unix = cursorr.fetchone()[0] + random.randint(0, 1950)
            cursorr.execute("INSERT INTO ScheduledQueue (DanbooruID, unix_time) VALUES (?, ?)", (self.dbID, unix))
            cursorr.execute(f"UPDATE year{datetime.datetime.now().year}_month{self.monthly}_day{self.day} SET danbooruID = ? WHERE hour = ?", (self.dbID, hour))
            self.teleBot.answer_callback_query(call_id, "Пост успешно отложен.")
            dt = datetime.datetime.fromtimestamp(unix, tz=ZoneInfo("Asia/Vladivostok"))
            formatted = dt.strftime("%d.%m.%Y %H:%M")
            teleClient.edit_message_reply_markup(chat_id, msg_id, reply_markup=bot.final(hour, formatted))
            isProcessing = False

    def final(self, hour, vdk_time):
        markup = InlineKeyboardMarkup()
        markup.add(InlineKeyboardButton(f"Пост отложен на {self.day}.{self.monthly}.{datetime.datetime.now().year} на {hour} часов.", callback_data = f"{self.dbID}"))
        markup.add(InlineKeyboardButton(f"По ВДК времени: {vdk_time}", callback_data = "noData"))
        return markup

    def delete_post(self, danbooru_id):
        with sqlite3.connect('images.db') as con:
            cursor = con.cursor()
            cursor.execute(f"DELETE FROM Images WHERE danbooruID = ? LIMIT 1", (danbooru_id,))

    def preScheduler(self):
        while True:
            with sqlite3.connect('images.db') as cord:
                cursor = cord.cursor()
                cursor.execute("""
                    SELECT DanbooruID, unix_time
                    FROM PrecheckQueue
                """)
                posts = cursor.fetchall()
            for post in posts:
                danbooru_id, unix_time = post
                if int(datetime.datetime.now(ZoneInfo("Europe/Moscow")).timestamp()) < unix_time:
                    continue
                self.danbooruSuperGrab(danbooru_id)
                with sqlite3.connect('images.db') as con:
                    cursor = con.cursor()
                    cursor.execute("""
                        DELETE FROM PrecheckQueue 
                        WHERE danbooruID = ?
                    """, (danbooru_id,))
                time.sleep(5)
            time.sleep(30)

    def scheduler(self):
        while True:
            with sqlite3.connect('images.db') as cord:
                cursor = cord.cursor()
                cursor.execute("SELECT DanbooruID, unix_time FROM ScheduledQueue")
                posts = cursor.fetchall()
                for post in posts:
                    danbooru_id, unix_time = post
                    if int(datetime.datetime.now(ZoneInfo("Europe/Moscow")).timestamp()) < unix_time:
                        continue
                    cursor.execute("SELECT post_text, file_url, source_url FROM Images WHERE DanbooruID = ?", (danbooru_id,))
                    super_post = cursor.fetchone()
                    try:
                        post_text, file_url, source_url = super_post
                        try:
                            self.teleBot.send_photo(self.channel, file_url, caption=f"{post_text} \n\n {source_url}")
                        except Exception as e:
                            self.teleBot.send_message(self.chat, f"Не удалось опубликовать отложенный пост в канал: {e}")
                    except Exception as e:
                        self.teleBot.send_message(self.chat, f"Критическая ошибка при обработке объекта базы данных: {e}")
                    cursor.execute("DELETE FROM Images WHERE danbooruID = ?", (danbooru_id,))
                    cursor.execute("DELETE FROM ScheduledQueue WHERE danbooruID = ?", (danbooru_id,))
            time.sleep(60)


bot = TeleBot(teleClient, danbooruClient, chat_id, channel_id)
bot.start()

@teleClient.callback_query_handler(func=lambda call: True, )
def callback_query(call):
    global isToday, isThisMonth, isProcessing
    if "publicate" in call.data:
        danbooruID = call.data.replace("publicate_", "")
        print(danbooruID)
        teleClient.edit_message_reply_markup(call.message.chat.id, call.message.id, reply_markup=bot.gen_markup_edit(danbooruID))
    elif "delete" in call.data:
        try:
            teleClient.delete_message(call.message.chat.id, call.message.id)
            delete_id = call.data.replace("delete_", "")
            bot.delete_post(delete_id)
            teleClient.answer_callback_query(call.id, "Сообщение удалено.")
        except Exception as e:
            teleClient.answer_callback_query(call.id, f"Не удалось удалить сообщение: {e}")
    elif "month" in call.data:
        month = call.data.replace("month_", "")
        if month == "back":
            teleClient.edit_message_reply_markup(call.message.chat.id, call.message.id, reply_markup=bot.gen_markup(isBack = True))
        else:
            isThisMonth = True if int(month) == datetime.datetime.now(ZoneInfo("Europe/Moscow")).month else False
            if int(month) < datetime.datetime.now(ZoneInfo("Europe/Moscow")).month:
                teleClient.answer_callback_query(call.id, "Невозможно выбрать прошедший месяц.")
            else:
                teleClient.edit_message_reply_markup(call.message.chat.id, call.message.id, reply_markup=bot.calendar_execute_month(month))
    elif "day" in call.data:
        day = call.data.replace("day_", "")
        if day == "back":
            teleClient.edit_message_reply_markup(call.message.chat.id, call.message.id, reply_markup=bot.gen_markup_edit())
        else:
            if int(day) < datetime.datetime.now(ZoneInfo("Europe/Moscow")).day and isThisMonth:
                teleClient.answer_callback_query(call.id, "Невозможно выбрать прошедший день.")
            else:
                isToday = True if int(day) == datetime.datetime.now(ZoneInfo("Europe/Moscow")).day else False
                teleClient.edit_message_reply_markup(call.message.chat.id, call.message.id, reply_markup=bot.calendar_execute_day(day))
    elif "hour" in call.data:
        hour = call.data.replace("hour_", "")
        if hour == "back":
            teleClient.edit_message_reply_markup(call.message.chat.id, call.message.id, reply_markup=bot.calendar_execute_month())
        else:
            if int(hour) <= datetime.datetime.now(ZoneInfo("Europe/Moscow")).hour and isToday:
                teleClient.answer_callback_query(call.id, "Невозможно выбрать прошедший час.")
            else:
                if not isProcessing:
                    bot.tg_posting(hour, call.id, call.message.chat.id, call.message.id)
                else:
                    teleClient.answer_callback_query(call.id, "Процесс публикации уже идёт.")
    elif "close" in call.data:
        teleClient.answer_callback_query(call.id, "На эту дату уже запланирован пост.")


@teleClient.message_handler(chat_types=["private"], func=lambda message: True)
def message_handler(message):
    if message.text == "restart1337":
        teleClient.send_message(chat_id, "Перезапуск...")
        os.system("pm2 restart 0")


teleClient.infinity_polling()