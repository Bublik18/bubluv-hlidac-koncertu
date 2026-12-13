# -*- coding: utf-8 -*-
# © 2026 GigRadar / Bublův hlídač koncertů (Autor: Bubla)
"""
GigRadar – sběr budoucích koncertů.

Zdroje (bez API klíče):
  1. RSS českých hudebních magazínů (Spark, Headliner, Musicserver,
     iREPORT, Fakker!) – oznámení koncertů/turné, obrázek a odkaz
     na prodejce vstupenek z detailu článku.
  2. Program Sono Centra Brno (sono.cz/program/).
  3. Program Fora Karlín Praha (forumkarlin.cz/program/).
  4. Songkick – veřejné stránky měst (metro areas) pro CZ/SK/DE/PL/AT
     se strukturovanými daty MusicEvent (schema.org JSON-LD):
     kapela, žánry, sál, souřadnice, obrázek a odkaz na vstupenky.
     Ověřeno 12. 12. 2026: čitelné bez klíče a bez prohlížeče.
     Live Nation / Ticketmaster / Ticketportal / GoOut / Eventim
     se přímo číst nedají (stránky stavěné JavaScriptem, ochrana
     proti robotům, resp. timeout) – koncerty odtud se do aplikace
     dostanou přes magazíny a Songkick a odkazy na prodejce
     (Ticketmaster, Ticketportal, GoOut, Eventim…) se zachovávají.

Každý zdroj běží samostatně: když jeden selže (403/404/timeout),
ostatní jedou dál a běh jako celek nespadne.

Bandsintown se nepoužívá – jeho app_id vrací 403 a bez platného
klíče z něj žádná data nejsou.

Vypnutí ntfy při testech:  GIGRADAR_NTFY=0 python hlidac.py
"""

import json
import os
import re
import time
import unicodedata
import xml.etree.ElementTree as ET
from datetime import date, datetime
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

NTFY_TOPIC = "bubluv-hlidac-koncertu"
OUTPUT_FILE = os.environ.get("GIGRADAR_OUTPUT", "koncerty.json")
NTFY_ENABLED = os.environ.get("GIGRADAR_NTFY", "1") != "0"
TODAY = date.today()

CZ_HUDOBNI_WEBY = [
    {"name": "Spark Rock Magazine", "rss": "https://www.spark-rockmagazine.cz/rss",
     "web": "https://www.spark-rockmagazine.cz/novinky", "genre": "Metal"},
    {"name": "Headliner", "rss": "https://www.headliner.cz/rss",
     "web": "https://www.headliner.cz/novinky", "genre": "Rock"},
    {"name": "Musicserver.cz", "rss": "https://musicserver.cz/rss/",
     "web": "https://musicserver.cz/novinky/", "genre": "Pop"},
    {"name": "iREPORT.cz", "rss": "https://www.ireport.cz/feed",
     "web": "https://www.ireport.cz/clanky/novinky", "genre": "Rock"},
    {"name": "Fakker!", "rss": "https://fakker.cz/rss",
     "web": "https://fakker.cz/clanky", "genre": "Metal"},
]

BUDOUCI_KONCERT_SLOVA = [
    "vystoupí", "přijede", "přijedou", "zamíří", "míří", "dorazí", "vrátí se",
    "turné", "tour", "koncert v", "koncert ve", "koncerty v", "open air",
    "předprodej", "vstupenky v prodeji", "vstupenky budou", "zahrají v", "zahraje v",
    "představí v", "představí se v", "hlásí koncert", "oznamují koncert",
    "oznamuje koncert", "oznámili koncert", "oznámil koncert",
]

# Country / dechovka / lidovky / vážná hudba a proběhlé reportáže ven.
VYRADIT_SLOVA = [
    "smetanova síň", "rudolfinum", "filharmonie", "symfonický orchestr",
    "vážná hudba", "opera", "balet", "komorní koncert", "varhanní koncert",
    "country", "dechovka", "dechovk", "lidová hudba", "lidovky", "cimbál",
    # Kmeny, ať projdou i tvary jako "symfonickým orchestrem":
    "symfonick", "symphony", "symphonic", "orchestr", "filmové hudby", "film mrazík",
    "movies symphony", "swing", "big band", "jazz", "cello quartet",
    "taneční představení", "vědecká show", "při svíčkách",
    "ballet", "gospel", "silvesterkonzerte", "komorní recitál",
    "mozart", "beethoven", "dvořák", "janáček", "vivaldi", "čtvero ročních dob",
    "zrušeno", "zrušený koncert",
    "zemřel", "zemřela", "úmrtí", "recenze", "nový klip", "videoklip",
    "nový singl", "vydává album", "vydali album", "vydal album",
    "nová deska vyšla", "končí u", "opouští kapelu", "rozhovor",
    "fotoreport", "reportáž", "roztančili", "roztančil", "vyprodali",
    "vyprodal", "zazpívala", "zazpíval", "odehráli", "odehrál",
    "ovládli", "ovládl", "rozzářili", "přivezli", "přivezl",
    "vzpomínal", "přehrál", "slavili", "oslavili", "live:",
]

TICKET_DOMAINS = [
    ("ticketmaster", "Ticketmaster.cz"),
    ("ticketportal", "Ticketportal.cz"),
    ("goout", "GoOut.net"),
    ("smsticket", "smsticket.cz"),
    ("ticketstream", "Ticketstream.cz"),
    ("livenation", "Live Nation"),
    ("pragokoncert", "Pragokoncert"),
    ("obscure", "Obscure Promotion"),
    ("ticketlive", "TicketLive"),
    ("eventim", "Eventim"),
    ("songkick", "Songkick"),
]

# --- Tři úrovně kapel -------------------------------------------------
# (a) Světové hvězdy a velké haly: koncert v některé z těchto hal,
#     nebo kapela ze seznamu známých světových jmen.
VELKE_HALY = [
    "o2 arena", "o2 universum", "forum karlín",
    "wiener stadthalle", "stadthalle wien", "sportovní hala fortuna",
    "fortuna arena", "ostravar aréna", "tipsport arena",
    "enteria arena", "velký sál, lucerna", "lucerna – velký sál",
    "letiště letňany", "letňany", "eden arena", "zimní stadion",
    "tao arena", "olympiahalle", "mercedes-benz arena",
    "uber arena", "lanxess arena", "festhalle", "barclays arena",
    "tauron arena", "atlas arena", "pge narodowy", "narodowy",
    "ondrej nepela", "zimný štadión", "incheba", "refinery gallery",
]
SVETOVE_HVEZDY = [
    "metallica", "iron maiden", "judas priest", "sabaton", "slipknot",
    "korn", "rammstein", "ac/dc", "guns n' roses", "nickelback",
    "five finger death punch", "manowar", "deep purple", "scorpions",
    "alice cooper", "ghost", "volbeat", "avenged sevenfold",
    "bring me the horizon", "linkin park", "muse", "coldplay",
    "ed sheeran", "imagine dragons", "depeche mode",
    "the rolling stones", "bruce springsteen", "bon jovi",
    "aerosmith", "kiss", "ozzy osbourne", "black sabbath",
    "mastodon", "meshuggah", "anthrax", "slayer", "megadeth",
    "pantera", "disturbed", "godsmack", "shinedown", "halestorm",
    "within temptation", "nightwish", "epica", "powerwolf",
    "hammerfall", "helloween", "blind guardian", "amon amarth",
    "arch enemy", "in flames", "kreator", "sodom", "accept",
    "europe", "whitesnake", "def leppard", "mötley crüe", "poison",
    "bryan adams", "sting", "elton john", "paul mccartney",
    "roger waters", "david gilmour", "eric clapton", "mark knopfler",
    "eminem", "snoop dogg", "50 cent", "jay-z", "kendrick lamar",
]
# (b) Pevný seznam oblíbených kapel (stejný jako výchozí v index.html).
# (c) Vlastní kapely uživatele žijí jen v prohlížeči (localStorage),
#     hlídač je nezná – úroveň "moje" přidává až aplikace.
OBLIBENE_KAPELY = ["Monkey Business", "Judas Priest", "Kabát"]


# Přibližné souřadnice středů hlavních měst (pro filtr okolí ~20 km).
# U koncertů ze Songkicka se používají přesné souřadnice sálu,
# u ostatních střed města – proto je okolí jen přibližné.
SOURADNICE_MEST = {
    "Praha": (50.0755, 14.4378), "Brno": (49.1951, 16.6068),
    "Ostrava": (49.8209, 18.2625), "Plzeň": (49.7384, 13.3736),
    "Olomouc": (49.5938, 17.2509), "Hradec Králové": (50.2092, 15.8328),
    "Pardubice": (50.0343, 15.7812), "Jihlava": (49.3984, 15.5912),
    "Zlín": (49.2265, 17.6706), "Vizovice": (49.2217, 17.8528),
    "Liberec": (50.7663, 15.0543),
    "Bratislava": (48.1486, 17.1077), "Košice": (48.7164, 21.2611),
    "Žilina": (49.2231, 18.7394), "Banská Bystrica": (48.7363, 19.1462),
    "Nitra": (48.3069, 18.0764), "Trnava": (48.3774, 17.5883),
    "Prešov": (49.0018, 21.2393), "Trenčín": (48.8945, 18.0444),
    "Berlín": (52.5200, 13.4050), "Mnichov": (48.1372, 11.5756),
    "Drážďany": (51.0504, 13.7373), "Lipsko": (51.3397, 12.3731),
    "Norimberk": (49.4521, 11.0767), "Hamburk": (53.5511, 9.9937),
    "Kolín nad Rýnem": (50.9375, 6.9603), "Frankfurt": (50.1109, 8.6821),
    "Varšava": (52.2297, 21.0122), "Krakov": (50.0647, 19.9450),
    "Vratislav": (51.1079, 17.0385), "Katovice": (50.2649, 19.0238),
    "Poznaň": (52.4064, 16.9252), "Lodž": (51.7592, 19.4560),
    "Gdaňsk": (54.3520, 18.6466), "Štětín": (53.4285, 14.5528),
    "Vídeň": (48.2082, 16.3738), "Linec": (48.3069, 14.2858),
    "Štýrský Hradec": (47.0707, 15.4395), "Salcburk": (47.8095, 13.0550),
    "Innsbruck": (47.2692, 11.4041), "Sankt Pölten": (48.2047, 15.6256),
    "Klagenfurt": (46.6247, 14.3053), "Bregenz": (47.5031, 9.7471),
}

# Songkick města (metro areas) – adresy ověřené 12. 12. 2026 přímo
# z vyhledávání na songkick.com, ne vymyšlené.
SONGKICK_MESTA = [
    ("Praha", "CZ", "https://www.songkick.com/metro-areas/28425-czech-republic-prague"),
    ("Brno", "CZ", "https://www.songkick.com/metro-areas/28407-czech-republic-brno"),
    ("Ostrava", "CZ", "https://www.songkick.com/metro-areas/28422-czech-republic-ostrava"),
    ("Bratislava", "SK", "https://www.songkick.com/metro-areas/32262-slovakia-bratislava"),
    ("Vídeň", "AT", "https://www.songkick.com/metro-areas/26771-austria-vienna"),
    ("Berlín", "DE", "https://www.songkick.com/metro-areas/28443-germany-berlin"),
    ("Mnichov", "DE", "https://www.songkick.com/metro-areas/28549-germany-munich"),
    ("Varšava", "PL", "https://www.songkick.com/metro-areas/31787-poland-warsaw"),
    ("Krakov", "PL", "https://www.songkick.com/metro-areas/34786-poland-krakow"),
]
SONGKICK_STRANEK = 3  # stránky na město (50 koncertů na stránku)

# Songkick žánry -> žánry aplikace. Co tu není (classical, country,
# folk_blues, jazz, electronic, comedy…), se do aplikace nedostane.
SONGKICK_ZANRY = [
    ("metal", "Metal"), ("hip_hop", "Hip hop"), ("rap", "Rap"),
    ("rock", "Rock"), ("indie_alternative", "Rock"), ("punk", "Rock"),
    ("hardcore", "Rock"), ("pop", "Pop"), ("funk_soul", "Pop"),
    ("r_and_b", "Pop"),
]
MESTA_EN_CZ = {
    "prague": "Praha", "vienna": "Vídeň", "wien": "Vídeň",
    "berlin": "Berlín", "munich": "Mnichov", "münchen": "Mnichov",
    "warsaw": "Varšava", "warszawa": "Varšava", "krakow": "Krakov",
    "kraków": "Krakov", "dresden": "Drážďany", "leipzig": "Lipsko",
    "nuremberg": "Norimberk", "hamburg": "Hamburk",
    "cologne": "Kolín nad Rýnem", "wroclaw": "Vratislav",
    "wrocław": "Vratislav", "katowice": "Katovice",
    "poznan": "Poznaň", "poznań": "Poznaň", "lodz": "Lodž",
    "łódź": "Lodž", "gdansk": "Gdaňsk", "gdańsk": "Gdaňsk",
    "szczecin": "Štětín", "linz": "Linec", "graz": "Štýrský Hradec",
    "salzburg": "Salcburk", "st. pölten": "Sankt Pölten",
}

KNOWN_VENUES = [
    ("sono", "Sono Centrum", "Brno", "CZ", "https://www.sono.cz/program/"),
    ("fléda", "Fléda", "Brno", "CZ", "https://www.fleda.cz/program/"),
    ("o2 universum", "O2 universum", "Praha", "CZ", "https://www.o2universum.cz/akce/"),
    ("o2 arena", "O2 arena", "Praha", "CZ", "https://www.o2arena.cz/akce/"),
    ("forum karlín", "Forum Karlín", "Praha", "CZ", "https://www.forumkarlin.cz/program/"),
    ("lucerna music bar", "Lucerna Music Bar", "Praha", "CZ", "https://musicbar.cz/cs/program/"),
    ("lucerna", "Lucerna", "Praha", "CZ", "https://www.lucerna.cz/"),
    ("roxy", "Roxy", "Praha", "CZ", "https://www.roxy.cz/program/"),
    ("letňany", "Letiště Letňany", "Praha", "CZ", "https://www.livenation.cz/event/allevents"),
    ("fortuna arena", "Fortuna Arena", "Praha", "CZ", "https://www.ticketportal.cz/"),
    ("ostravar", "Ostravar Aréna", "Ostrava", "CZ", "https://www.ostravar-arena.cz/akce/"),
    ("masters of rock", "Masters of Rock Café", "Zlín", "CZ",
     "https://www.mastersofrockcafe.cz/program/"),
    ("wiener stadthalle", "Wiener Stadthalle", "Vídeň", "AT", "https://www.stadthalle.com/"),
]

MESTA = [
    ("brno", "Brno", "CZ"), ("brně", "Brno", "CZ"),
    ("ostrava", "Ostrava", "CZ"), ("ostravě", "Ostrava", "CZ"),
    ("plzeň", "Plzeň", "CZ"), ("plzni", "Plzeň", "CZ"),
    ("olomouc", "Olomouc", "CZ"), ("olomouci", "Olomouc", "CZ"),
    ("zlín", "Zlín", "CZ"), ("zlíně", "Zlín", "CZ"),
    ("vizovice", "Vizovice", "CZ"),
    ("pardubice", "Pardubice", "CZ"), ("pardubicích", "Pardubice", "CZ"),
    ("hradec králové", "Hradec Králové", "CZ"),
    ("liberec", "Liberec", "CZ"), ("jihlava", "Jihlava", "CZ"),
    ("bratislava", "Bratislava", "SK"), ("bratislavě", "Bratislava", "SK"),
    ("košice", "Košice", "SK"), ("žilina", "Žilina", "SK"),
    ("vídeň", "Vídeň", "AT"), ("vídni", "Vídeň", "AT"), ("wien", "Vídeň", "AT"),
    ("varšava", "Varšava", "PL"), ("krakov", "Krakov", "PL"),
    ("vratislav", "Vratislav", "PL"), ("katovice", "Katovice", "PL"),
    ("berlín", "Berlín", "DE"), ("mnichov", "Mnichov", "DE"),
    ("drážďany", "Drážďany", "DE"), ("lipsko", "Lipsko", "DE"),
    ("praha", "Praha", "CZ"), ("praze", "Praha", "CZ"),
]

HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                   "AppleWebKit/537.36 (KHTML, like Gecko) "
                   "Chrome/128.0.0.0 Safari/537.36"),
    "Accept-Language": "cs-CZ,cs;q=0.9,en;q=0.8",
}

MESICE = {
    "ledna": 1, "února": 2, "března": 3, "dubna": 4, "května": 5,
    "června": 6, "července": 7, "srpna": 8, "září": 9, "října": 10,
    "listopadu": 11, "prosince": 12,
    "januára": 1, "februára": 2, "marca": 3, "apríla": 4, "mája": 5,
    "júna": 6, "júla": 7, "augusta": 8, "septembra": 9, "októbra": 10,
    "novembra": 11, "decembra": 12,
}


def bez_diakritiky(text: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFKD", text or "")
        if not unicodedata.combining(c)
    )


def slug(text: str, delka: int = 40) -> str:
    return re.sub(r"[^a-z0-9]+", "-", bez_diakritiky(text).lower()).strip("-")[:delka]


def je_vyrazeny(text: str) -> bool:
    lower = (text or "").lower()
    return any(w in lower for w in VYRADIT_SLOVA)


def je_budouci_koncert(title: str, desc: str) -> bool:
    full_low = f"{(title or '').lower()} {(desc or '').lower()}"
    if je_vyrazeny(full_low):
        return False
    ma_akci = any(w in full_low for w in BUDOUCI_KONCERT_SLOVA)
    ma_misto = any(k in full_low for k, *_ in KNOWN_VENUES) or any(
        k in full_low for k, *_ in MESTA
    ) or "vstupenky" in full_low or "předprodej" in full_low
    return ma_akci and ma_misto


def parsuj_datum(text: str) -> str:
    """Nejbližší budoucí datum z textu, jinak '' (nikdy nedosazuj dnešek)."""
    kandidati = []
    for d, m, r in re.findall(r"(\d{1,2})\.\s*(\d{1,2})\.\s*(202\d)", text or ""):
        try:
            kandidati.append(date(int(r), int(m), int(d)))
        except ValueError:
            pass
    for r, m, d in re.findall(r"(202\d)-(\d{2})-(\d{2})", text or ""):
        try:
            kandidati.append(date(int(r), int(m), int(d)))
        except ValueError:
            pass
    mesice_re = "|".join(MESICE)
    for d, mes, r in re.findall(
            rf"(\d{{1,2}})\.\s*({mesice_re})\s+(202\d)", (text or "").lower()):
        try:
            kandidati.append(date(int(r), MESICE[mes], int(d)))
        except ValueError:
            pass
    budouci = sorted(d for d in kandidati if d >= TODAY)
    return budouci[0].isoformat() if budouci else ""


def cisti_kapelu(title: str) -> str:
    """Z titulku článku vytáhni jméno kapely/interpreta, ne celý nadpis."""
    t = re.sub(r"\s+", " ", (title or "")).strip()
    # Odstraň datum a čas na začátku/konci
    t = re.sub(r"^\d{1,2}\.\s*\d{1,2}\.\s*202\d\s*[-–—|:]\s*", "", t)
    t = re.sub(r"\s*[-–—|]\s*\d{1,2}\.\s*\d{1,2}\.\s*202\d.*$", "", t)
    # Uřízni za slovesy oznámení: "X vystoupí v Praze" -> "X"
    vzory = [
        r"\s+(?:vystoupí|přijede|přijedou|zamíří|míří|dorazí|zahraje|zahrají|"
        r"oznamuje|oznamují|oznámil|oznámili|hlásí|představí|vrátí se|vyráží|vyrážejí|rozpálí|rozpálí|odehrají|odehraje|přiveze|přivezou)\b.*$",
        r"\s+(?:se vrací|se vrátí|oznamuje turné|hlásí turné)\b.*$",
        r":\s+(?:koncert|turné|tour|live|vystoupí|přijede).*$",
        r"\s+[-–—]\s+(?:koncert|turné|tour|live)\b.*$",
        r"\s+v\s+(?:Praze|Brně|Ostravě|Plzni|Olomouci|Bratislavě|Vídni)\b.*$",
    ]
    for vzor in vzory:
        nove = re.sub(vzor, "", t, flags=re.IGNORECASE).strip(" -–—|:,")
        if len(nove) >= 2:
            t = nove
    return t[:80].strip(" -–—|:,")


def urci_misto(text: str):
    lower = (text or "").lower()
    for klic, sal, mesto, stat, url in KNOWN_VENUES:
        if klic in lower:
            return sal, mesto, stat, url
    for klic, mesto, stat in MESTA:
        if klic in lower:
            return "", mesto, stat, ""
    return "", "Praha", "CZ", ""


def odhadni_zanr(text: str, vychozi: str = "Rock") -> str:
    lower = (text or "").lower()
    if any(k in lower for k in ["metal", "thrash", "death metal", "black metal",
                                 "heavy", "metalcore", "hardcore", "mastodon",
                                 "iron maiden", "judas priest", "metallica",
                                 "sabaton", "slayer", "slipknot", "korn",
                                 "manowar", "anthrax", "meshuggah", "cannibal"]):
        return "Metal"
    if "hip hop" in lower or "hip-hop" in lower:
        return "Hip hop"
    if any(k in lower for k in ["rapper", " rap ", "rapová", "rapový"]):
        return "Rap"
    if any(k in lower for k in ["pop", "funk", "monkey business",
                                 "ewa farna", "kryštof", "tata bojs"]):
        return "Pop"
    return vychozi if vychozi in ("Rock", "Metal", "Pop", "Rap", "Hip hop") else "Rock"


FESTIVAL_VZOR = re.compile(
    r"\b(festival|open[ -]?air|fest)\b", re.IGNORECASE)


def je_festival(band: str, title: str, venue: str) -> bool:
    return bool(FESTIVAL_VZOR.search(f"{band} {title} {venue}"))


def urci_uroven(band: str, venue: str) -> str:
    """'star' = světová hvězda / velká hala, 'favorite' = pevný seznam
    oblíbených, 'other' = ostatní. Vlastní kapely přidává aplikace."""
    b = (band or "").lower()
    v = (venue or "").lower()
    if any(h in v for h in VELKE_HALY) or any(h in b for h in SVETOVE_HVEZDY):
        return "star"
    if any(b == o.lower() or o.lower() in b for o in OBLIBENE_KAPELY):
        return "favorite"
    return "other"


def dopln_pole(akce: dict) -> dict:
    """Festival, úroveň kapely a souřadnice pro každou akci."""
    akce["isFestival"] = je_festival(
        akce.get("band", ""), akce.get("title", ""), akce.get("venue", ""))
    akce["tier"] = urci_uroven(akce.get("band", ""), akce.get("venue", ""))
    akce["isBigStar"] = akce["tier"] == "star"
    if not akce.get("lat") or not akce.get("lon"):
        lat, lon = SOURADNICE_MEST.get(akce.get("city", ""), (None, None))
        akce["lat"], akce["lon"] = lat, lon
    return akce


def nacti_predchozi():
    """(dict id->koncert, existoval_soubor)"""
    if not os.path.exists(OUTPUT_FILE):
        return {}, False
    try:
        with open(OUTPUT_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return {i["id"]: i for i in data.get("concerts", []) if i.get("id")}, True
    except Exception:
        return {}, True


def obohat_z_detailu(article_url, fallback_poster, venue_url):
    poster = fallback_poster or ""
    ticket_url, seller = "", ""
    datum_z_clanku = ""
    if article_url and article_url.startswith("http"):
        try:
            r = requests.get(article_url, headers=HEADERS, timeout=12)
            if r.status_code == 200:
                soup = BeautifulSoup(r.text, "html.parser")
                if not poster or "placeholder" in poster.lower() or "blank" in poster.lower():
                    og = (soup.find("meta", property="og:image")
                          or soup.find("meta", attrs={"name": "twitter:image"}))
                    if og and og.get("content"):
                        poster = urljoin(article_url, og["content"].strip())
                    else:
                        img = soup.select_one(
                            "article img, .article-content img, "
                            ".entry-content img, .post-thumbnail img")
                        if img:
                            src = img.get("data-src") or img.get("src") or ""
                            if src:
                                poster = urljoin(article_url, src.strip())
                for a in soup.find_all("a", href=True):
                    href = a["href"].strip()
                    for dom, label in TICKET_DOMAINS:
                        if dom in href.lower() and href.startswith("http"):
                            ticket_url, seller = href, label
                            break
                    if ticket_url:
                        break
        except Exception:
            pass
    if not ticket_url and venue_url:
        ticket_url, seller = venue_url, "Program sálu"
    return poster, ticket_url, seller, datum_z_clanku


def zaznam(band, title, venue, city, country, datum, genre,
           source, article_url, ticket_url, seller, poster,
           lat=None, lon=None):
    return {
        "id": f"{slug(source, 12)}-{slug(band)}-{datum or 'bez-data'}",
        "band": band,
        "title": title,
        "venue": venue,
        "city": city,
        "country": country,
        "date": datum,
        "genre": genre,
        "sourceName": source,
        "articleUrl": article_url,
        "seller": seller,
        "ticketUrl": ticket_url,
        "url": ticket_url or article_url,
        "poster": poster,
        "lat": lat,
        "lon": lon,
    }


def zkontroluj_rss(zdroj):
    resp = requests.get(zdroj["rss"], headers=HEADERS, timeout=15)
    resp.raise_for_status()
    root = ET.fromstring(resp.content)
    vysledky = []
    for item in root.findall(".//item")[:35]:
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        desc_raw = item.findtext("description") or ""
        desc = BeautifulSoup(desc_raw, "html.parser").get_text(" ", strip=True)
        if not title or not je_budouci_koncert(title, desc):
            continue
        raw_poster = ""
        enc = item.find("enclosure")
        if enc is not None and enc.get("url"):
            raw_poster = enc.get("url")
        if not raw_poster:
            img = BeautifulSoup(desc_raw, "html.parser").find("img")
            if img:
                raw_poster = img.get("data-src") or img.get("src") or ""
        plny = f"{title} {desc}"
        sal, mesto, stat, sal_url = urci_misto(plny)
        datum = parsuj_datum(plny)
        poster, ticket_url, seller, datum_cl = obohat_z_detailu(link, raw_poster, sal_url)
        vysledky.append(zaznam(
            cisti_kapelu(title), title[:160], sal or zdroj["name"], mesto, stat,
            datum, odhadni_zanr(plny, zdroj["genre"]), zdroj["name"],
            link or zdroj["web"], ticket_url, seller, poster))
    return vysledky


def zkontroluj_web_clanky(zdroj):
    resp = requests.get(zdroj["web"], headers=HEADERS, timeout=15)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")
    vysledky, videno = [], set()
    for a in soup.select("article a, h2 a, h3 a, .article a, .news-item a")[:45]:
        title = a.get_text(" ", strip=True)
        href = urljoin(zdroj["web"], (a.get("href") or "").strip())
        if len(title) < 12 or href in videno or not je_budouci_koncert(title, ""):
            continue
        videno.add(href)
        sal, mesto, stat, sal_url = urci_misto(title)
        poster, ticket_url, seller, datum_cl = obohat_z_detailu(href, "", sal_url)
        vysledky.append(zaznam(
            cisti_kapelu(title), title[:160], sal or zdroj["name"], mesto, stat,
            parsuj_datum(title), odhadni_zanr(title, zdroj["genre"]),
            zdroj["name"], href, ticket_url, seller, poster))
    return vysledky


def zkontroluj_magaziny():
    vsechny = []
    for zdroj in CZ_HUDOBNI_WEBY:
        try:
            nalezeno = zkontroluj_rss(zdroj)
            print(f"[{zdroj['name']} - RSS]: {len(nalezeno)} budoucích koncertů.")
        except Exception as e_rss:
            print(f"[{zdroj['name']} - RSS selhalo]: {e_rss} -> zkouším web...")
            try:
                nalezeno = zkontroluj_web_clanky(zdroj)
                print(f"[{zdroj['name']} - WEB]: {len(nalezeno)} budoucích koncertů.")
            except Exception as e_web:
                print(f"[{zdroj['name']} - WEB selhalo]: {e_web}")
                nalezeno = []
        vsechny.extend(nalezeno)
        time.sleep(0.25)
    return vsechny


def zkontroluj_sono():
    """Sono Centrum Brno – sono.cz/program/ (stará sonocentrum.cz je 404)."""
    url = "https://www.sono.cz/program/"
    resp = requests.get(url, headers=HEADERS, timeout=20)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")
    vysledky = []
    for item in soup.select(".event-item"):
        h2 = item.find("h2")
        band = h2.get_text(" ", strip=True) if h2 else ""
        date_el = item.select_one(".date")
        datum = parsuj_datum(date_el.get_text(" ", strip=True) if date_el else "")
        if not band or not datum or je_vyrazeny(band):
            continue  # jen budoucí, bez data sem nepatří
        link_el = item.select_one("a.link") or item.find("a", href=True)
        ticket_el = item.select_one("a.ticket")
        article = urljoin(url, link_el["href"]) if link_el else url
        ticket = urljoin(url, ticket_el["href"]) if ticket_el else article
        img = item.find("img")
        poster = urljoin(url, img["src"]) if img and img.get("src") else ""
        vysledky.append(zaznam(
            cisti_kapelu(band), band[:160], "Sono Centrum", "Brno", "CZ",
            datum, odhadni_zanr(band, "Rock"), "Sono Centrum",
            article, ticket, "Sono Centrum", poster))
    print(f"[Sono Centrum]: {len(vysledky)} budoucích koncertů.")
    return vysledky


def zkontroluj_forum_karlin():
    """Forum Karlín Praha – forumkarlin.cz/program/."""
    url = "https://www.forumkarlin.cz/program/"
    resp = requests.get(url, headers=HEADERS, timeout=20)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")
    vysledky = []
    for item in soup.select(".event"):
        h3 = item.find("h3")
        band = h3.get_text(" ", strip=True) if h3 else ""
        date_el = item.select_one(".date")
        datum = parsuj_datum(date_el.get_text(" ", strip=True) if date_el else "")
        if not band or not datum or je_vyrazeny(band):
            continue
        # Summit/konference/gaming nejsou koncerty
        if any(k in band.lower() for k in
               ["summit", "konference", "gaming", "heroes of", "legends of"]):
            continue
        link_el = item.find("a", href=True)
        article = urljoin(url, link_el["href"]) if link_el else url
        img = item.find("img")
        poster = ""
        if img and img.get("src") and "noimage" not in img["src"]:
            poster = urljoin(url, img["src"])
        vysledky.append(zaznam(
            cisti_kapelu(band), band[:160], "Forum Karlín", "Praha", "CZ",
            datum, odhadni_zanr(band, "Rock"), "Forum Karlín",
            article, article, "Forum Karlín", poster))
    print(f"[Forum Karlín]: {len(vysledky)} budoucích koncertů.")
    return vysledky


def _songkick_zanr(zanry):
    for klic, zanr in SONGKICK_ZANRY:
        if klic in zanry:
            return zanr
    return ""


def zkontroluj_songkick_mesto(mesto, stat, url):
    vysledky = []
    for stranka in range(1, SONGKICK_STRANEK + 1):
        adresa = url if stranka == 1 else f"{url}?page={stranka}"
        resp = requests.get(adresa, headers=HEADERS, timeout=20)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")
        nalezeno_na_strance = 0
        for script in soup.find_all("script", type="application/ld+json"):
            try:
                data = json.loads(script.string or "")
            except Exception:
                continue
            for ev in data if isinstance(data, list) else [data]:
                if not isinstance(ev, dict) or ev.get("@type") != "MusicEvent":
                    continue
                nalezeno_na_strance += 1
                datum = (ev.get("startDate") or "")[:10]
                if not datum or datum < TODAY.isoformat():
                    continue
                if "cancel" in (ev.get("eventStatus") or "").lower():
                    continue
                misto = ev.get("location") or {}
                sal = (misto.get("name") or "").strip()
                adresa_mista = misto.get("address") or {}
                lokalita = (adresa_mista.get("addressLocality") or "").strip()
                mesto_akce = MESTA_EN_CZ.get(lokalita.lower(), lokalita) or mesto
                geo = misto.get("geo") or {}
                interpreti = ev.get("performer") or []
                if isinstance(interpreti, dict):
                    interpreti = [interpreti]
                nazev = (ev.get("name") or "").strip()
                kapela = ""
                zanry = []
                if interpreti:
                    kapela = (interpreti[0].get("name") or "").strip()
                    for a in interpreti:
                        zanry.extend(a.get("genre") or [])
                if not kapela:
                    kapela = nazev.split(" @ ")[0].strip()
                if not kapela or je_vyrazeny(f"{kapela} {sal}"):
                    continue
                zanr = _songkick_zanr(zanry)
                festival = je_festival(kapela, nazev, sal)
                if not zanr and (zanry or not festival):
                    # klasika/country/jazz/elektronika ven; festival
                    # bez uvedených žánrů (line-up se teprve plní) nech
                    continue
                odkaz = (ev.get("url") or "").split("?")[0]
                vysledky.append(zaznam(
                    kapela[:80], nazev[:160] or kapela, sal or mesto_akce,
                    mesto_akce, stat, datum, zanr or "Rock", "Songkick",
                    odkaz, odkaz, "Songkick", ev.get("image") or "",
                    geo.get("latitude"), geo.get("longitude")))
        if nalezeno_na_strance == 0:
            break
        time.sleep(0.3)
    print(f"[Songkick {mesto}]: {len(vysledky)} koncertů "
          f"(rock/metal/pop/rap/hip hop + festivaly).")
    return vysledky


def zkontroluj_songkick():
    vsechny = []
    for mesto, stat, url in SONGKICK_MESTA:
        try:
            vsechny.extend(zkontroluj_songkick_mesto(mesto, stat, url))
        except Exception as e:
            print(f"[Songkick {mesto} selhalo]: {e} (ostatní města jedou dál)")
    return vsechny


ZDROJE = [
    ("Hudební magazíny", zkontroluj_magaziny),
    ("Sono Centrum", zkontroluj_sono),
    ("Forum Karlín", zkontroluj_forum_karlin),
    ("Songkick", zkontroluj_songkick),
]


def odesli_ntfy(nove):
    if not nove or not NTFY_ENABLED:
        if nove and not NTFY_ENABLED:
            print("[ntfy vypnuto přes GIGRADAR_NTFY=0]")
        return
    nadpis = f"GigRadar: {len(nove)} nových koncertů"
    zprava = "\n".join(
        f"• {a['band']} – {a['venue']} ({a['city']}) {a['date']}".rstrip()
        for a in nove[:6])
    if len(nove) > 6:
        zprava += f"\n... a dalších {len(nove) - 6} v aplikaci."
    try:
        requests.post(
            f"https://ntfy.sh/{NTFY_TOPIC}",
            data=zprava.encode("utf-8"),
            headers={"Title": nadpis.encode("utf-8"), "Priority": "high",
                     "Tags": "guitar,loudspeaker"},
            timeout=10)
        print("Push notifikace přes ntfy odeslána.")
    except Exception as e:
        print(f"[Chyba ntfy]: {e}")


def main():
    print("=== START SBĚRU BUDOUCÍCH KONCERTŮ ===")
    stare, mel_predchozi = nacti_predchozi()

    nalezene = []
    for nazev, funkce in ZDROJE:
        try:
            nalezene.extend(funkce())
        except Exception as e:
            print(f"[{nazev} selhalo]: {e} (ostatní zdroje jedou dál)")

    # Deduplikace: stejná kapela + datum + město = jeden záznam,
    # přednost má ten s odkazem na prodejce a obrázkem.
    unikatni = {}
    for akce in nalezene:
        if akce["date"] and akce["date"] < TODAY.isoformat():
            continue  # jen budoucí
        jadro = re.split(r"\s*\*\s*|\s+feat\.?\s+|\s+ft\.?\s+",
                         akce["band"], flags=re.IGNORECASE)[0]
        klic = (slug(jadro), akce["date"], slug(akce["city"]))
        puvodni = unikatni.get(klic)
        if puvodni is None:
            unikatni[klic] = akce
        else:
            def skore(a):
                # Přednost: přímý odkaz na prodejce/sál před Songkickem,
                # pak obrázek.
                body = 2 * bool(a.get("poster"))
                if a.get("seller") not in ("", "Program sálu", "Songkick"):
                    body += 3
                elif a.get("seller") == "Songkick":
                    body += 1
                return body
            if skore(akce) > skore(puvodni):
                unikatni[klic] = akce

    for akce in unikatni.values():
        dopln_pole(akce)

    nove = []
    for akce in unikatni.values():
        # Nové = nebylo v předchozím souboru. Při úplně prvním běhu
        # (žádný předchozí soubor) neoznačuj vše jako nové a neposílej push.
        akce["isNew"] = bool(mel_predchozi and akce["id"] not in stare)
        # addedAt: kdy se koncert poprvé objevil (pro záložku Novinky).
        if akce["id"] in stare:
            # Už tu byl: datum přidání zachovej (prázdné = neznámé,
            # třeba z hromadného importu – nepřestampovávat na dnešek).
            akce["addedAt"] = (stare[akce["id"]] or {}).get("addedAt") or ""
        else:
            akce["addedAt"] = TODAY.isoformat() if mel_predchozi else ""
        if akce["isNew"]:
            nove.append(akce)

    if len(nove) > 80:
        # Hromadný import (např. první běh po přidání nového zdroje):
        # stovky "nových" najednou nejsou novinky, jen první načtení.
        # Neoznačuj je červeně a neposílej push; opravdové novinky
        # přijdou v dalších bězích.
        print(f"[Hromadný import: {len(nove)} koncertů najednou – "
              "neoznačuji jako nové, push neposílám.]")
        for akce in nove:
            akce["isNew"] = False
            if akce["id"] not in stare:
                akce["addedAt"] = ""
        nove = []

    # Vzestupně podle data, koncerty bez data na konec.
    serazene = sorted(unikatni.values(),
                      key=lambda x: (x["date"] or "9999-12-31", x["band"].lower()))
    vystup = {
        "updatedAt": datetime.now().strftime("%d.%m.%Y %H:%M"),
        "newCount": len(nove),
        "concerts": serazene,
    }
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(vystup, f, ensure_ascii=False, indent=2)

    print(f"=== HOTOVO: {len(serazene)} unikátních akcí, nových: {len(nove)} ===")
    odesli_ntfy(nove)


if __name__ == "__main__":
    main()
