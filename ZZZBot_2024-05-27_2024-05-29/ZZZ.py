from vk_api import VkUpload
import time
import random
from pybooru import Danbooru
import requests
import vk_api
import os

VK_GROUP_ID = int(os.environ['VK_GROUP_ID'])
VK_ADMIN_ID = int(os.environ['VK_ADMIN_ID'])

print("Code has been started")

vk_session = vk_api.VkApi(token=os.environ['VK_TOKEN'])
print("Successfull VKApi initilization")

danbooruClient = Danbooru("danbooru", username=os.environ['DANBOORU_USERNAME'], api_key=os.environ['DANBOORU_API_KEY'])
print("Successfull pybooru pass")

lastId = 0
session = requests.Session()
upload = VkUpload(vk_session)
vk = vk_session.get_api()

def regularPars(lastId):
    time.sleep(600)
    danbooruPars(lastId)

def danbooruPars(lastId):
    print("Начал")
    post = danbooruClient.post_list(limit=1, random=True, tags="zenless_zone_zero")
    for _id in post:
        if _id['id'] == lastId:
            print("НиХУЯ СЕБЕ ОДИНАКОВЫЙ АЙДИ ОТКАТ!!!!")
            print(lastId)
            regularPars(lastId)
        else:
            lastId = _id['id']
            print(lastId)
    print("Getting a post")
    danbooruGrab(post, lastId)
 
def danbooruGrab(post, lastId):
    superMessage = ""
    print("Продолжаю")
    for _img in post:
        print(_img)
        tags = _img['tag_string'].split()
        superCharactersTags = _img['tag_string_character'].split()
        print(superCharactersTags)
        for check in tags:
            if check == "sex" or check == "nude" or check == "nipples" or check == "penis" or check == "pussy" or check == "futanari" or check == "cum": #если в тегах найденного арта есть хотя-бы один из тегов в этой проверке, то ищется новый арт (некий блеклист тегов)
                danbooruPars(lastId)
                return
        for superCheck in superCharactersTags:
            superMessage += "#" + superCheck.replace("_(zenless_zone_zero)", "") + " "
            superMessage = superMessage.replace("-", "")
        try:
            source = _img['file_url']
        except KeyError:
            danbooruPars(lastId)
        #if source[-3:] == "gif" or source[-3:] == "mp4":
            #print(source[-3:])
            #danbooruPars()
            #return
        print(superMessage)
        superMessageFinally = "#zenless_zone_zero #ZZZ " + superMessage
        print(superMessageFinally)
        print("Упаковываю")
        attachments = []
        image = session.get(source, stream=True)
        photo = upload.photo_wall(photos=image.raw)[0]
        attachments.append(f"photo{photo['owner_id']}_{photo['id']}")
        print("Упаковал")
        superImageSend(attachments, superMessageFinally, lastId)

def superImageSend(attachments, superMessageFinally, lastId):
    print("Отработал")
    print(lastId)
    vkpost = vk.wall.get(owner_id=-VK_GROUP_ID, filter = "postponed")
    vkpost = vk.wall.get(owner_id=-VK_GROUP_ID, filter = "postponed", offset = vkpost['count']-1)
    for i in vkpost['items']:
        c = i['date']
    vk.wall.post(owner_id=-VK_GROUP_ID, from_group=1,  random_id=random.randint(1,100000), attachment=','.join(attachments), publish_date=c + random.randint(3600, 4200), message=superMessageFinally)
    vk.messages.send(random_id=random.randint(1,100000), user_id=VK_ADMIN_ID, message="Дружище, там пост пошёл в отложку. (ZZZ) Проверьте его перед публикацией.")
    regularPars(lastId)

try:
    regularPars(lastId)
except KeyboardInterrupt:
    quit()
except:
    pass