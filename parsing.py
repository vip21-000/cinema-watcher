from bs4 import BeautifulSoup

def has_sessions(html: str) -> bool:
    soup = BeautifulSoup(html, "html.parser")
    hrefs = (link.get("href", "") for link in soup.select("ul.schedule-list a[href]"))
    return any("showtime" in href and "zlata-ternopol" in href for href in hrefs)

def page_is_ok(html: str, keyword: str) -> bool:
    soup = BeautifulSoup(html, "html.parser")
    t = soup.select_one("strong.title")
    if t is None:
        return False

    title = t.get_text(strip=True)
    return keyword.lower() in title.lower()


