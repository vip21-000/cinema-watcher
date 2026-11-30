import requests

headers = {
    "User-Agent": "cinema-watcher/0.1",
}

samples = {
    "avengers": "https://vkino.com.ua/ua/show/11220-mesniki-shodzhennya-doktora-duma-avengers-doomsday/ternopol",
    "fockers": "https://vkino.com.ua/ua/show/11411-znaiomstvo-z-fakerami-3/ternopol",
}
for name, link in samples.items():
    resp = requests.get(link, headers=headers, timeout=(3.1, 10))
    resp.raise_for_status()
    resp.encoding = "utf-8"
    print(resp, resp.url, len(resp.text))

    with open(f"samples/{name}.html", "w", encoding="utf-8") as f:
        f.write(resp.text)
