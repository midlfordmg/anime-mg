from vk_api import VkUpload
from vk_api.longpoll import VkLongPoll, VkEventType
import time
import random
from pybooru import Danbooru
import requests
import vk_api
import threading
import os

VK_GROUP_ID = int(os.environ['VK_GROUP_ID'])
VK_ADMIN_ID = int(os.environ['VK_ADMIN_ID'])

class DanbooruVKPoster:
    def __init__(self, danbooruClient, session, vk, upload, longpoll):
        self.client = danbooruClient
        self.session = session
        self.vk = vk
        self.upload = upload
        self.last_id = 0
        self.longpoll = longpoll
        self.pars_thread()

    def start(self):
        try:
            self.vk.messages.send(random_id=random.randint(1,100000), user_id=VK_ADMIN_ID, message="Бот запущен.")
            while True:
                self.check_messages()
                time.sleep(1)
        except KeyboardInterrupt:
            quit()
        except Exception as e:
            print(f"An error occurred: {e}")

    def check_messages(self):
        for event in self.longpoll.check():
            if event.type == VkEventType.MESSAGE_NEW and event.to_me:
                if event.text.lower() == "сортировать":
                    self.sorted()
                if event.text.lower() == "рестарт":
                    os.system("pm2 restart 0")
                if event.text.lower() == "статус":
                     self.vk.messages.send(random_id=random.randint(1,100000), user_id=VK_ADMIN_ID, message="Работает.")

    def sorted(self):
        vkpost = self.vk.wall.get(owner_id=-VK_GROUP_ID, filter = "postponed")
        posts = self.vk.wall.get(owner_id=-VK_GROUP_ID, filter = "postponed", count = vkpost['count'])
        count = 0
        mark = False
        for q in posts['items']:
            if count == 0:
                unix_time_1 = q['date']
                if mark == True:
                    unix_delta = unix_time_1 - unix_time_2
                    if unix_delta > 5400:
                        self.vk.wall.edit(owner_id=-VK_GROUP_ID, post_id = posts['items'][-1]['id'], publish_date = unix_time_2 + random.randint(3500, 3700), message = posts['items'][-1]['text'], attachments = f"{posts['items'][-1]['attachments'][0]['type']}{posts['items'][-1]['attachments'][0]['photo']['owner_id']}_{posts['items'][-1]['attachments'][0]['photo']['id']}")
                        self.vk.messages.send(random_id=random.randint(1,100000), user_id=VK_ADMIN_ID, message="Processed... 20 seconds timeout")
                        time.sleep(20)
                        return self.sorted()
                    else:
                        mark = False
                        count += 1
                else:
                    count += 1
            elif count == 1:
                unix_time_2 = q['date']
                unix_delta = unix_time_2 - unix_time_1
                if unix_delta > 5400:
                    self.vk.wall.edit(owner_id=-VK_GROUP_ID, post_id = posts['items'][-1]['id'], publish_date = unix_time_1 + random.randint(3500, 3700), message = posts['items'][-1]['text'], attachments = f"{posts['items'][-1]['attachments'][0]['type']}{posts['items'][-1]['attachments'][0]['photo']['owner_id']}_{posts['items'][-1]['attachments'][0]['photo']['id']}")
                    self.vk.messages.send(random_id=random.randint(1,100000), user_id=VK_ADMIN_ID, message="Processed... 20 seconds timeout")
                    time.sleep(20)
                    return self.sorted()
                else:
                    mark = True
                    count = 0
        self.vk.messages.send(random_id=random.randint(1,100000), user_id=VK_ADMIN_ID, message="Все посты в отложке рассортированны.")


    def regularPars(self):
        while True:
            time.sleep(60)
            self.danbooruPars()

    def pars_thread(self):
        timer_thread = threading.Thread(target=self.regularPars)
        timer_thread.daemon = True
        timer_thread.start()

    def danbooruPars(self):
        print("Начал")
        post = self.client.post_list(limit=1, page=1, tags="honkai:_star_rail")
        for _id in post:
            if _id['id'] == self.last_id:
                print("OldPost return")
                return
            else:
                self.last_id = _id['id']
                print(self.last_id)
        print("Getting a post")
        self.danbooruGrab(post)
 
    def danbooruGrab(self, post):
        superMessage = ""
        print("Продолжаю")
        for _img in post:
            print(_img)
            tags = _img['tag_string'].split()
            for check in tags:
                if check == "sex" or check == "nude" or check == "nipples" or check == "penis" or check == "pussy" or check == "futanari" or check == "cum": #если в тегах найденного арта есть хотя-бы один из тегов в этой проверке, то ищется новый арт (некий блеклист тегов)
                    print("BlackList return")
                    return
            superCharactersTags = _img['tag_string_character'].split()
            print(superCharactersTags)
            for superCheck in superCharactersTags:
                superMessage += "#" + superCheck.replace("_(honkai:_star_rail)", "") + " "
                superMessage = superMessage.replace("-", "")
                superMessage = superMessage.replace("#firefly_(ar26710) ", "")
                superMessage = superMessage.replace("#march_7th_(hunt) ", "")
            try:
                source = _img['file_url']
            except KeyError:
                print("KeyError return")
                return
            print(superMessage)
            superMessageFinally = "#honkaistarrail " + superMessage
            print(superMessageFinally)
            print("Упаковываю")
            attachments = []
            image = self.session.get(source, stream=True)
            photo = self.upload.photo_wall(photos=image.raw)[0]
            attachments.append(f"photo{photo['owner_id']}_{photo['id']}")
            self.superImageSend(attachments, superMessageFinally)

    def superImageSend(self, attachments, superMessageFinally):
        print("Отработал")
        print(self.last_id)
        vkpost = self.vk.wall.get(owner_id=-VK_GROUP_ID, filter = "postponed")
        vkpost = self.vk.wall.get(owner_id=-VK_GROUP_ID, filter = "postponed", offset=vkpost['count'] - 1)
        for i in vkpost['items']:
            c = i['date']
        self.vk.wall.post(owner_id=-VK_GROUP_ID, from_group=1, attachment=','.join(attachments), publish_date=c + random.randint(3500, 3700), message=superMessageFinally)
        vkpost = self.vk.wall.get(owner_id=-VK_GROUP_ID, filter = "postponed")
        vkpost = self.vk.wall.get(owner_id=-VK_GROUP_ID, filter = "postponed", offset=vkpost['count'] - 1)
        for q in vkpost['items']:
            v = q['id']
        post_link = f"https://vk.com/wall-{VK_GROUP_ID}_{v}"
        self.vk.messages.send(random_id=random.randint(1,100000), user_id=VK_ADMIN_ID, message=f"Дружище, там пост {post_link} пошёл в отложку. Проверьте его перед публикацией.")
        return

vk_session = vk_api.VkApi(token=os.environ['VK_TOKEN'])
danbooruClient = Danbooru("danbooru", username=os.environ['DANBOORU_USERNAME'], api_key=os.environ['DANBOORU_API_KEY'])
session = requests.Session()
upload = VkUpload(vk_session)
vk = vk_session.get_api()
longpoll = VkLongPoll(vk_session)

bot = DanbooruVKPoster(danbooruClient, session, vk, upload, longpoll)
bot.start()

# # vkpost = vk.wall.get(owner_id=-VK_GROUP_ID, filter = "postponed")
# vkpost = vk.wall.get(owner_id=-VK_GROUP_ID, filter="postponed")
# # # print(vkpost['count'])
# vkpost = vk.wall.get(owner_id=-VK_GROUP_ID, filter="postponed", count = vkpost['count'])
# print(vkpost['items'][-1]['text'])
# vkpost = vk.wall.get(owner_id=-VK_GROUP_ID, filter="postponed", offset=vkpost['count'] - 1)

# # s = 0
# # for i in vkpost['items']:
# #     s += 1
# #     print(i['id'])
# # print(s)