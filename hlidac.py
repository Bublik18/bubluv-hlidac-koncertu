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
  5. Ticketportal – tiskové zprávy (oznámení koncertů a předprodejů,
     ticketportal.cz/Articles/9). Tohle je jeden z nejčerstvějších
     zdrojů: oznámení se tam objeví při spuštění prodeje.
  6. Live Nation CZ/PL (homepage) + DE/AT („What's new“ – oznámení
     a právě spuštěné prodeje, stránky umělců s termíny).
  7. Volitelně přes API klíč v GitHub Secrets (bez klíče vypnuto):
     Ticketmaster Discovery API (TICKETMASTER_API_KEY, klíč zdarma
     pro vývojáře, umí i data předprodejů) a Bandsintown
     (BANDSINTOWN_APP_ID, app_id jen po schválení Bandsintownem).
  8. Ticketmaster web CZ/PL/AT (kategorie Hudba, JSON-LD v HTML,
     bez klíče) a GoOut feeder (veřejný JSON podle lokality,
     bez klíče) – celé výpisy prodejců, ověřeno 13. 12. 2026.
     Ticketportal úplný výpis staví JavaScriptem bez veřejného
     API (kryjí ho tiskové zprávy a zdroj O2), Eventim se
     z této sítě nenačetl (timeout/ochrana proti robotům).

Režimy (GIGRADAR_MODE): "full" = všechny zdroje (ráno v 7:00 a ručně),
"fast" = jen čerstvé/levné zdroje (magazíny, Ticketportal,
Live Nation, O2 bez detailů, API) každé 2 hodiny přes den.
Songkick se v fast režimu přeskočí – jeho výpis je řazený podle
data koncertu, ne podle oznámení, a hluboký sběr je drahý;
staré Songkick koncerty podrží pojistka proti výpadku.

Každý zdroj běží samostatně: když jeden selže (403/404/timeout),
ostatní jedou dál a běh jako celek nespadne.

Bandsintown bez schváleného app_id vrací 403 (ověřeno 13. 12. 2026:
bez app_id 401, s vymyšleným 403, web blokuje Cloudflare).
Legální cesta je jen požádat Bandsintown o vlastní app_id.

Vypnutí ntfy při testech:  GIGRADAR_NTFY=0 python hlidac.py
"""

import json
import os
import re
import time
import unicodedata
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta
from urllib.parse import quote, urljoin

import requests
from bs4 import BeautifulSoup

NTFY_TOPIC = "bubluv-hlidac-koncertu"
OUTPUT_FILE = os.environ.get("GIGRADAR_OUTPUT", "koncerty.json")
NTFY_ENABLED = os.environ.get("GIGRADAR_NTFY", "1") != "0"
REZIM = os.environ.get("GIGRADAR_MODE", "full").lower()
TICKETMASTER_API_KEY = os.environ.get("TICKETMASTER_API_KEY", "")
BANDSINTOWN_APP_ID = os.environ.get("BANDSINTOWN_APP_ID", "")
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
    "ballet", "balet", "louskáček", "labutí jezero", "gospel",
    "silvesterkonzerte", "silvestrovská", "goldies party",
    "talkshow", "talk show", "komorní recitál",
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
# (a) Světové hvězdy: buď koncert ve velké hale nad ~5000 míst
#     (O2 arena/universum, stadiony, velké open-air; Forum Karlín
#     ~3000 a Sono Centrum se jako velká hala NEPOČÍTAJÍ), NEBO
#     kapela z kurátorského seznamu světových jmen níže – ta se
#     označí bez ohledu na sál (Mastodon v Sonu je světová kapela,
#     i když Sono velká hala není). Seznam je rozšiřitelný:
#     stačí připsat jméno malými písmeny.
VELKE_HALY = [
    # CZ – arény, stadiony, letiště a velké open-air areály
    "o2 arena", "o2 universum", "t arena", "t-arena",
    "sportovní hala fortuna", "fortuna arena", "eden arena",
    "stadion eden", "sinobo stadium", "epet arena",
    "letiště letňany", "letňany", "letiště milovice",
    "milovice airfield", "letiště hradec králové", "park 360",
    "festivalpark hradec", "vypich", "strahov",
    "velký strahovský stadion", "letná", "letenská pláň",
    "ostravar aréna", "tipsport arena", "enteria arena",
    "zimní stadion", "winning group arena", "drfg arena",
    "budvar arena", "home credit arena", "malšovická aréna",
    "doosan arena", "andruv stadion", "mestsky stadion ostrava",
    "vitkovice arena", "za luzankami",
    # Pragokoncert festivaly (velké open-air areály)
    "rock castle", "zamecky park moravsky krumlov",
    "amfiteatr lochotin", "areal likerky", "masters of rock festival",
    "metalfest festival",
    # Další velké české festivaly (programy čteme přímo, 16. 12. 2026)
    "pevnost josefov", "brutal assault", "basinfirefest",
    "spalene porici", "rock for people", "mighty sounds",
    "letiste tabor", "capuv dvur", "colours of ostrava",
    "dolni vitkovice", "autokemp brodsky", "czech death fest",
    "ostrava v plamenech",
    # Zahraniční festivaly (programy čteme přímo, 19. 12. 2026)
    "pannonia fields", "nova rock", "nurburgring", "nürburgring",
    "rock am ring", "zeppelinfeld", "rock im park",
    "wacken open air", "mystic festival", "letnica gdansk",
    "pol'and'rock", "czaplinek-broczyno", "czaplinek broczyno",
    # SK
    "ondrej nepela", "zimný štadión", "tipos aréna",
    "steel arena", "gopass arena", "tehelné pole",
    "narodny futbalovy stadion", "letisko trenčín",
    "trencin airport", "kosicka futbalova arena",
    # AT
    "wiener stadthalle", "stadthalle wien", "ernst-happel",
    "donauinsel", "danube island", "krieau", "trabrennbahn",
    "schwarzlsee", "schwarzl freizeitzentrum",
    "messe congress graz", "merkur arena graz", "stadthalle graz",
    "olympiaworld innsbruck", "tipsarena linz",
    "flugfeld civitas nova", "arena nova wiener neustadt",
    # PL
    "tauron arena", "atlas arena", "pge narodowy", "narodowy",
    "stadion slaski", "ergo arena", "lotnisko bemowo",
    "bemowo airfield", "prezero arena gliwice", "arena gliwice",
    "hala stulecia", "tarczynski arena", "stadion wroclaw",
    "stadion wojska polskiego", "polsat plus arena gdansk",
    "stadion gdansk", "energa gdansk", "stadion poznan",
    "enea stadion", "lotnisko gdynia kosakowo",
    "lotnisko rakowice",
    # DE
    "tao arena", "olympiahalle", "mercedes-benz arena",
    "uber arena", "lanxess arena", "festhalle", "barclays arena",
    "allianz arena", "olympiastadion", "waldbühne",
    "zitadelle", "veltins arena", "veltins-arena", "veltins", "signal iduna park",
    "volksparkstadion", "quarterback immobilien arena",
    "arena leipzig", "hanns-martin-schleyer", "schleyerhalle",
    "olympiapark munchen", "konigsplatz munchen", "sap garden",
    "psd bank dome", "mitsubishi electric halle", "zag arena",
    "deutsche bank park", "commerzbank arena", "mhparena",
    "rheinenergie stadion", "rudolf-harbig-stadion",
    "red bull arena leipzig", "max-schmeling-halle",
    "velodrom berlin", "parkbuhne wuhlheide", "wuhlheide",
    # Doplněno 19. 12. 2026: velká hala/stadion/open-air ve městech ve volbách CZ/SK/AT/PL/DE (vč. přejmenovaných arén).
    "pva expo", "mustang arena", "ostrava arena", "stadion bazaly",
    "cpp arena", "horacka arena", "horacka multifunkcni arena", "logspeed cz arena",
    "logspeed arena", "incheba expo arena", "stadion pasienky", "stare letisko vajnory",
    "letisko vajnory", "tiposbet arena", "amfiteater kosice", "amfiteater nitra",
    "amfiteater pala bielika", "amfiteater banska bystrica", "futbal tatran arena", "stadion ladislava pavlovica",
    "nike arena", "stadion pod dubnom", "stadion pod zoborom", "stadion snp",
    "stadion antona malatinskeho", "zimny stadion pavla demitru", "stadion na sihoti", "marx halle",
    "metastadt", "stadion graz-liebenau", "graz-liebenau", "freiluftarena b",
    "raiffeisen arena linz", "donaulande", "donaupark linz", "peter-behrens-platz",
    "red bull arena", "salzburgarena", "tivoli stadion", "olympiahalle innsbruck",
    "worthersee stadion", "28 black arena", "karnten-halle", "karnten halle",
    "vaz st polten", "vaz st. polten", "platz der wiener symphoniker", "seebuhne",
    "letnia scena progresji", "sluzewiec", "tor wyscigow konnych", "hala arena poznan",
    "arena poznan", "hala 5 mtp", "pawilon 5 mtp", "hala olivia",
    "opera lesna", "enea arena", "netto arena", "spodek",
    "miedzynarodowe centrum kongresowe", "mck katowice", "flughafen tempelhof", "tempelhof",
    "alsterdorfer sporthalle", "zenith", "tanzbrunnen open air", "filmnachte am elbufer",
    "messe dresden", "rinne dresden", "frankenhalle", "psd bank nurnberg arena",
    "arena nurnberger versicherung", "max-morlock-stadion", "zeppelinfeld", "stadionpark nurnberg",
    # obecné označení velké sportovní haly
    "sportovní hala",
]
# Široké seznamy známých světových a domácích interpretů slouží
# jen k poznání známé kapely (střední sály, texty festivalů), aby
# koncerty z GigRadaru nezmizely. Samy o sobě už nedávají odznak
# světové ani domácí hvězdy – ten mají jen úzké seznamy
# SVETOVE_HVEZDY a DOMACI_HVEZDY níže (asi 10 nejlepších jmen
# z každé kategorie/žánru, zpřísněno 18. 12. 2026).
ZNAME_SVETOVE_KAPELY = [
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
    "bryan adams", "sting", "elton john", "paul mccartney", "beth hart",
    "roger waters", "david gilmour", "eric clapton", "mark knopfler",
    "eminem", "snoop dogg", "50 cent", "ecco2k", "2hollis",
        "cashanova bulhar", "ca$hanova bulhar", "renne dang",
        "refew", "sobel", "nimo", "ego", "jay-z", "kendrick lamar",
    "napalm death", "dragonforce", "paradise lost", "tarja",
    "kamelot", "igorrr", "u.d.o.", "accept", "gojira", "behemoth",
    "cradle of filth", "children of bodom", "eluveitie", "alestorm",
    "battle beast", "beast in black", "cannibal corpse", "deicide",
    "kataklysm", "ministry", "die krupps", "suzi quatro", "kaleo",
    "anthrax", "kerry king", "sacred reich", "lamb of god",
    "machine head", "trivium", "killswitch engage", "opeth",
    "katatonia", "amorphis", "soilwork", "dark tranquillity",
    "ensiferum", "finntroll", "korpiklaani", "wardruna", "heilung",
    "sabaton", "powerwolf", "avantasia", "edguy", "stratovarius",
    "sonata arctica", "rhapsody", "blind guardian", "demons & wizards",
    "testament", "exodus", "overkill", "death angel", "sepultura",
    "soulfly", "cavalera", "fear factory", "static-x", "mudvayne",
    "limp bizkit", "deftones", "system of a down", "rage against",
    "tool", "a perfect circle", "queens of the stone age",
    "foo fighters", "pearl jam", "red hot chili peppers",
    "green day", "the offspring", "blink-182", "sum 41", "rise against",
    "within temptation", "evanescence", "lacuna coil", "delain",
    "leprous", "haken", "dream theater", "porcupine tree",
    "steven wilson", "devin townsend", "between the buried",
    "dead daisies", "deathstars",
    # Z Jeanových YouTube Music Recap playlistů 2026 a 2024
    # (odkazy poslal 19. 12. 2026) – jeho oblíbení interpreti,
    # aby prošli i v menších sálech.
    "havok", "dirkschneider & the old gang", "mohini dey",
    "greg howe", "simon phillips", "neal morse band",
    "the pineapple thief", "kk's priest",
    "dope", "foreigner",
    "billy morrison", "saxon", "airbourne", "slash",
    "metal allegiance", "steve rothery", "steve hackett",
    "sully erna", "gothminister",
    "pretty maids", "bleed from within", "steve stevens",
    "shakra", "powerman 5000", "the jacksons",
    "twenty one pilots", "ray wilson", "lene lovich", "yes",
    "thundermother", "alter bridge", "wishbone ash",
    "the tea party", "john petrucci",
    "peter gabriel",
    # Z Jeanových playlistů YouTube Music (Google Takeout
    # 19. 12. 2026) – chybějící známí interpreti, aby jejich
    # koncerty prošly i v menších sálech. Vynechaní jsou
    # zemřelí/historičtí interpreti, orchestry a sbory.
    # 19. 12. 2026 pročistěno podle Jeanova přání: v seznamu
    # z playlistů zůstávají jen živí interpreti, kteří opravdu
    # ještě koncertují (i v jiné sestavě); rozpadlé kapely,
    # zemřelí a ti, co už nehrají (Led Zeppelin, Rainbow,
    # Motörhead, The Beatles apod.), jsou pryč, aby seznam
    # nebyl zbytečně nafouklý. Rush zůstává – v letech
    # 2026–2027 znovu koncertuje (turné Fifty Something).
    "pendragon",     "rush", "rob zombie",     "kool & the gang", "avatar", "stevie wonder",     "marco sfogli", "in this moment",
    "diamond head", "zz top",     "alan parsons", "the alan parsons project", "styx",
    "steve vai", "queensryche",     "michael romeo", "marillion", "lynyrd skynyrd", "iron savior",
    "ill nino", "greta van fleet",     "firewind", "earth wind & fire", "dynazty",     "diana ross", "coal chamber", "candlemass",     "black label society", "axel rudi pell", "alien weaponry",
    "yngwie malmsteen", "wolfmother", "tyketto",
    "tygers of pan tang", "twisted sister",     "the who", "the raven age", "the pointer sisters",
    "the mars volta", "the human league",
    "the b-52's", "ted nugent", "tears for fears",     "tal wilkenfeld", "symphony x", "stevie nicks",
    "steve miller band", "steve harris", "stabbing westward",
    "sister sledge", "simply red", "seether",
    "rod stewart",     "rick astley",     "radiohead", "rabbit junk", "quiet riot",
    "puddle of mudd", "pop evil", "pet shop boys", "pendulum",
    "paul gilbert", "ottawan", "otep", "one desire", "new order",
    "nevermore", "neal morse", "nanowar of steel", "mystic prophecy",
    "monster magnet", "megaherz", "masterplan", "manimal", "msg", "lordi",
    "long distance calling", "lizzy borden", "liv sin",
    "lion's share", "level 42",
    "lenny kravitz", "kings of leon", "king diamond", "jorn",
    "johnny hates jazz", "joe satriani", "joe bonamassa", "joan jett",
    "herman frank", "hatebreed", "h.e.a.t", "grand magus",
    "gloria gaynor", "gemini syndrome", "gotthard",
    "freedom call", "frankie valli",     "eclipse", "eagles", "doobie brothers", "dazz band",
    "days of jupiter", "cyndi lauper", "clawfinger",
    "clutch", "brainstorm",     "blaze bayley", "billy ocean", "billy idol", "armored saint", "anvil",
    "amaranthe", "axxis", "3teeth", "10cc", "journey",
    # Kapely, které v ČR hrály ve větších halách, na letištích,
    # stadionech a velkých festivalech za posledních deset let
    # (2016–2026) a v seznamu chyběly (19. 12. 2026). Jen živí
    # interpreti, kteří opravdu koncertují; malé kluby ne.
    "skillet", "p.o.d.", "body count", "poppy", "knocked", "loose",
    "a day to remember", "marilyn manson", "apocalyptica", "dimmu borgir",
    "steel panther", "running wild", "doro", "the hu", "ice nine kills",
    "slaughter to prevail", "mayhem", "obituary", "insomnium",
    "lord of the lost", "savatage", "satyricon", "primus", "periphery",
    "carpenter brut", "perturbator", "electric wizard", "therion",
    "enslaved", "cult of luna", "alcest", "animals as leaders",
    "floor jansen", "marko hietala", "the gathering", "beyond the black",
    "visions of atlantis", "pain", "sirenia", "xandria", "equilibrium",
    "brothers of metal", "kissin' dynamite", "rage", "crematory", "evergrey",
    "septicflesh", "marduk", "municipal waste", "soen", "orphaned land",
    "warkings", "nervosa", "van canto", "the prodigy",
    "manic street preachers", "franz ferdinand", "the hives", "biffy clyro",
    "weezer", "wolf alice", "idles", "yungblud", "the darkness",
    "fontaines d.c.", "sex pistols", "all time low", "tame impala",
    "the cure", "florence + the machine", "rag'n'bone man", "the killers",
    "snow patrol", "skunk anansie", "the libertines", "my chemical romance",
    "nick cave", "nick cave & the bad seeds", "hollywood vampires",
    "uriah heep", "the pretty reckless", "one ok rock", "bob dylan",
    "the sisters of mercy", "avril lavigne", "halsey", "jamiroquai", "lp",
    "grace jones", "aurora", "rosalía", "lewis capaldi", "onerepublic",
    "niall horan", "sam smith", "zara larsson", "the chainsmokers", "lorde",
    "teddy swims", "moby", "the weeknd", "ariana grande", "tate mcrae",
    "jonas brothers", "katy perry", "louis tomlinson", "pitbull", "maluma",
    "conan gray", "the pussycat dolls", "melanie martinez", "gwen stefani",
    "ne-yo", "akon", "duran duran", "justin bieber", "ricky martin", "raye",
    "tom odell", "charlie puth", "gorillaz", "die antwoord", "kneecap",
    "sean paul", "shaggy", "tyler, the creator", "don toliver", "yung lean",
]
# Známé české a slovenské kapely a interpreti (široký seznam jen
# pro poznání známé kapely, ne pro odznak domácí hvězdy).
ZNAME_DOMACI_KAPELY = [
    "kabát", "kabat", "kryštof", "krystof", "lucie", "chinaski",
    "mirai", "ewa farna", "divokej bill", "tři sestry", "tri sestry",
    "olympic", "wohnout", "horkýže slíže", "horkyze slize",
    "imt smile", "no name", "harlej", "škwor", "skwor", "jelen",
    "david koller", "tata bojs", "vesna", "dalibor janda",
    "richard müller", "richard muller", "dan bárta", "dan barta",
    "jarek nohavica", "ben cristovao", "mňága", "mnaga",
    "michal prokop", "monkey business", "arakain", "citron",
    "doga", "alkehol", "turbo", "kreyson", "pražský výběr",
    "prazsky vyber", "vladimír mišík", "vladimir misik",
    "tomáš klus", "tomas klus", "xindl x", "pokáč", "pokac",
    "marek ztracený", "marek ztraceny", "viktor sheen", "calin", "rytmus",
    "majk spirit", "peter nagy", "pavol habera", "elán", "elan",
    "desmod", "inekafe", "polemic", "miro žbirka", "miro zbirka",
    "jana kirschner", "meky žbirka", "meky zbirka",
    "katarína knechtová", "katarina knechtova",
    "lucie bílá", "lucie bila", "helena vondráčková",
    "helena vondrackova", "marie rottrová", "marie rottrova",
    "michal david", "anna k", "lenka dusilová", "lenka dusilova",
    "slza", "o5 a radeček", "o5 a radecek", "lake malawi",
    "paulie garand", "marpo", "yzomandias", "nik tendo",
    "vladimir 518", "prago union", "skyline", "rybičky 48",
    "rybicky 48", "vypsaná fixa", "vypsana fixa", "ine kafe",
    "gladiator", "hex", "team", "roman holý", "roman holy",
    "j.a.r.",
    # Z Jeanových playlistů YouTube Music (Google Takeout
    # 19. 12. 2026) – chybějící čeští/slovenští interpreti.
    "zrní", "zrni", "wanastowi vjecy", "progres 2", "flamengo",
    "katapult", "krucipüsk", "krucipusk", "daniel landa",     "václav neckář", "vaclav neckar", "ivan mládek", "ivan mladek",
    "jiří suchý", "jiri suchy", "ilona csáková", "ilona csakova",
    "jaromír nohavica",
    "jaromir nohavica", "totální nasazení", "totalni nasazeni",
    "the tap tap", "stanislav hložek", "stanislav hlozek", "ready kirken",
    "pavel callta", "olga lounová", "olga lounova", "modus",
    "monika absolonová", "monika absolonova", "krausberry",
    "karel kahovec", "framus five", "fleret", "cocotte minute", "buty",
    "aneta langerová", "aneta langerova", "aleš brichta", "ales brichta",
    "gaia mesiah", "walda gang", "deda mladek illegal band",     "jiří štědroň", "jiri stedron", "hana ulrychová", "hana ulrychova",
    # Kapely, které v ČR hrály ve větších halách, na letištích,
    # stadionech a velkých festivalech za posledních deset let
    # (2016–2026) a v seznamu chyběly (19. 12. 2026). Jen živí
    # interpreti, kteří opravdu koncertují; malé kluby ne.
    "argema", "martina pártlová", "marika gombitová", "leoš mareš",
    "mikolas josef", "adam mišík", "sofian medjmedj", "pam rabbit",
    "barbora poláková", "tereza kerndlová", "petr kolář", "lunetic",
    "emma smetana", "jordan haj", "kontrafakt", "kapitán demo", "sara rikas",
    "redzed", "ektor",
    # Kytaroví mágové a světové hvězdy mimo žánr (Jean
    # 28. 12. 2026): chyběli, sólový koncert by prošel jen
    # ve velkém sále. Beth Hart už v seznamu je (27. 12.).
    "guthrie govan", "nuno bettencourt", "extreme",
    "zakk wylde", "marty friedman", "andy timmons",
    "eric johnson", "steve morse", "dixie dregs",
    # Electric Light Orchestra a Genesis (Jean 28. 12. 2026)
    # v seznamu nebyly, automaticky by neprošly.
    "electric light orchestra", "jeff lynne's elo",
    "jeff lynne", "genesis",
]
# (a2) Odznaky hvězd – jen opravdu největší jména, asi 10
#      nejlepších z každé kategorie/žánru (18. 12. 2026).
#      Světová hvězda: Robbie Williams sem patří, menší jména
#      z širokého seznamu výše už odznak nedostanou.
#      Domácí hvězda: jen 15 českých jmen celkem, šetřit
#      s označením, většinu neoznačovat vůbec. Škwor ano,
#      Jarek Nohavica ano, slovenští Desmod ne.
#      U jmen s diakritikou je i varianta bez ní, protože se
#      porovnává s názvem malými písmeny.
SVETOVE_HVEZDY = [
    # rock (10)
    "ac/dc", "the rolling stones", "rolling stones",
    "guns n' roses", "queen", "u2", "bruce springsteen",
    "bon jovi", "aerosmith", "foo fighters",
    "red hot chili peppers",
    # metal (10)
    "metallica", "iron maiden", "rammstein", "black sabbath",
    "judas priest", "slipknot", "ozzy osbourne", "pantera",
    "korn", "sabaton",
    # Udo je megahvězda (Jean 18. 12. 2026) – po zpřísnění
    # seznamů zůstal jen v širokém seznamu známých kapel,
    # takže odznak ztratil. Patří sem natrvalo.
    "u.d.o.", "udo dirkschneider", "udo",
    # pop (10)
    "taylor swift", "ed sheeran", "coldplay", "beyoncé",
    "beyonce", "adele", "bruno mars", "dua lipa",
    "billie eilish", "lady gaga", "robbie williams",
    "tom jones",
    # Jennifer Lopez je světová hvězda (Jean 18. 12. 2026) –
    # po zpřísnění seznamů zůstala jen v žánrovém seznamu
    # Pop, takže mega označení ztratila. Patří sem natrvalo.
    "jennifer lopez",
    # Rod Stewart je megahvězda (Jean 19. 12. 2026).
    "rod stewart",
    # Beth Hart je světová hvězda (Jean 27. 12. 2026),
    # koncert 2. 3. 2027 v Kongresovém centru Praha.
    "beth hart",
    # rap / hip hop (10)
    "eminem", "jay-z", "kendrick lamar", "drake",
    "kanye west", "snoop dogg", "50 cent", "travis scott",
    "post malone", "nicki minaj",
]
DOMACI_HVEZDY = [
    # Jen 15 českých hvězd celkem (18. 12. 2026): šetřit
    # s označením, většinu interpretů neoznačovat vůbec.
    "kabát", "kabat", "škwor", "skwor", "lucie", "kryštof",
    "krystof", "chinaski", "olympic", "ewa farna", "mirai",
    "jarek nohavica", "lucie bílá", "lucie bila",
    "helena vondráčková", "helena vondrackova",
    "marek ztracený", "marek ztraceny", "monkey business",
    "viktor sheen", "calin",
]
# (a3) Mega hvězdy: jen úplně největší jména, zhruba první
#      patnáctka v každém žánru. Jejich koncerty se v aplikaci
#      ukazují ze VŠECH zemí, i když je zakliknutá jiná země
#      (odznak „🔥 Mega koncert“), aby Jeanovi žádný mega
#      koncert neutekl. Běžné světové kapely (Mastodon apod.)
#      tuhle výjimku nemají. Seznam je rozšiřitelný: stačí
#      připsat jméno malými písmeny.
MEGA_HVEZDY = [
    # rock (~15)
    "ac/dc", "the rolling stones", "rolling stones",
    "guns n' roses", "aerosmith", "bon jovi", "foo fighters",
    "red hot chili peppers", "green day", "muse", "u2",
    "bruce springsteen", "paul mccartney", "elton john",
    "queen", "depeche mode",
    # metal (~15)
    "metallica", "iron maiden", "rammstein", "slipknot",
    "black sabbath", "ozzy osbourne", "judas priest", "megadeth",
    "pantera", "korn", "system of a down", "ghost", "sabaton",
    "nightwish", "avenged sevenfold", "five finger death punch",
    # Udo je megahvězda (Jean 18. 12. 2026), vždy mega.
    "u.d.o.", "udo dirkschneider", "udo",
    # pop (~15)
    "taylor swift", "ed sheeran", "coldplay", "beyoncé", "beyonce",
    "adele", "bruno mars", "dua lipa", "billie eilish",
    "harry styles", "lady gaga", "madonna", "pink",
    "imagine dragons", "maroon 5", "robbie williams",
    "tom jones",
    # Jennifer Lopez je megahvězda (Jean 18. 12. 2026), vždy mega.
    "jennifer lopez",
    # Rod Stewart je megahvězda (Jean 19. 12. 2026), vždy mega.
    "rod stewart",
    # rap / hip hop (~15)
    "eminem", "jay-z", "kendrick lamar", "drake", "kanye west",
    "snoop dogg", "50 cent", "travis scott", "post malone",
    "nicki minaj", "cardi b", "lil wayne", "wu-tang clan",
    "cypress hill", "macklemore",
]
# (b) Pevný seznam oblíbených kapel (stejný jako výchozí v index.html).
# (c) Vlastní kapely uživatele žijí jen v prohlížeči (localStorage),
#     hlídač je nezná – úroveň "moje" přidává až aplikace.
OBLIBENE_KAPELY = ["Monkey Business", "Judas Priest", "Kabát"]

# --- Zúžení na rozumný počet (střední přísnost, 13. 12. 2026) ---
# Jean: 1100 koncertů je katastrofa, nikdo to nebude kontrolovat.
# Malé klubové koncerty kapel, které nikdo nezná, nechce
# (Kabinet Múz úplně ven, z Flédy jen opravdu dobrá kapela).
# Pravidla filtru projde_filtrem():
#   * Vždy projde: mega, domácí hvězda, světová kapela, oblíbená
#     kapela a koncert ve velké hale 5000+.
#   * Střední sál (cca 1000-5000): jen známá kapela ze seznamů
#     níže (cca 30-50 jmen na zemi, plus světová jména podle
#     žánru; seznamy známých kapel a hvězd / MEGA_HVEZDY
#     se počítají taky).
#   * Malý klub (pod cca 1000) a neznámý sál: ven, ledaže jde
#     o mega/domácí/světovou/oblíbenou kapelu. Známá kapela
#     z oznámení bez uvedeného sálu projde (čerstvá novinka).
# Seznamy jsou rozšiřitelné: stačí připsat jméno malými písmeny,
# diakritika se při porovnání ignoruje.
STREDNI_SALY = [
    # CZ
    "sono centrum", "sono music club", "forum karlin", "roxy",
    "lucerna great hall", "lucerna - velky sal", "velky sal lucerny",
    "sasazu", "hala vodova", "vodova", "bobycentrum",
    "mestanska beseda", "amfiteatr", "stvanice", "ledarny branik",
    "zlute lazne", "vystaviste holesovice", "hala rondo",
    "palac akropolis", "meetfactory",
    # SK
    "majestic music club", "refinery gallery", "peugeot arena",
    "koncertne studio", "incheba", "expo arena", "amfiteater",
    "rates arena", "event house", "hadzanarska hala", "multihala",
    "novea trznica", "nova trznica", "randal club", "pink whale",
    # DE
    "muffathalle", "columbiahalle", "tonhalle",
    "uber eats music hall", "circus krone", "palladium koln",
    "e-werk", "haus auensee", "kulturbrauerei",
    # PL
    "progresja", "stodola", "palladium", "ice congress",
    "cos torwar", "torwar", "hala orbita", "orbita",
    # AT
    "arena wien", "gasometer", "halle f",
    "raiffeisen halle", "szene wien", "posthof", "wuk",
    # Doplněno 19. 12. 2026: větší kluby a sály ve všech městech ve volbách CZ/SK/AT/PL/DE, i když nejsou největší halou města.
    "archa", "archa+", "kongresove centrum praha",
    "prague congress centre", "congress centre prague", "futurum",
    "cargo gallery", "storm club", "lucerna", "lucerna music bar",
    "kasarna karlin", "hala kralovka", "kralovka", "krizikovy pavilony",
    "a-park", "ledarny", "hybernia", "malostranska beseda",
    "rock cafe", "obcanska plovarna", "strelecky ostrov", "fleda",
    "semilasso", "melodka", "bobyhall", "spilberk",
    "hrad spilberk", "bvv", "veletrhy brno", "musilka",
    "metro music bar", "prvni patro", "selepka", "kc babylon",
    "janackovo divadlo", "mahenovo divadlo", "nadvorí stare radnice", "velodrom brno",
    "gong", "aula gong", "multifunkcni aula gong", "barrak",
    "akord", "dk akord", "dum kultury poklad", "dk poklad",
    "dum kultury mesta ostravy", "trojhali", "slezskoostravsky hrad", "klub fabric",
    "dock ostrava", "depo2015", "depo 2015", "parkhotel",
    "serikovka", "hala tj lokomotiva", "papirna plzen", "buena vista club",
    "s-klub", "sklub", "vystaviste flora", "korunni pevnostka",
    "slovansky dum", "moravske divadlo", "bounty rock cafe", "letni kino olomouc",
    "aldis", "kongresove centrum aldis", "kd strelnice", "strelnice hradec",
    "club la fabrique", "kulturni prostor mood", "mood hradec", "ideon",
    "hronovicka", "zluty pes", "abc klub", "complex music club",
    "vychodoceske divadlo", "zamek pardubice", "dko", "dko jihlava",
    "delnicky dum", "diod", "horacke divadlo", "v klub",
    "nova cvernovka", "atelier babylon", "stars auditorium", "gopass arena",
    "collosseum", "tabacka", "kasarne kulturpark", "kulturpark",
    "dom umenia", "kunsthalle kosice", "hala umenia", "cierny orol",
    "kino scala", "zahradne kino", "m arena", "tatran handball arena",
    "ice arena presov", "smer klub 77", "smer music bar", "dom umenia fatra",
    "stanica zilina", "hidepark", "pko nitra", "estradna hala",
    "amfiteater agrokomplex", "agrokomplex", "aula szu", "sportova hala dukla",
    "ministry of fun", "dom kultury trnava", "mestska sportova hala", "mestsky amfiteater",
    "piano club", "posadkovy klub", "dom armady", "tiposbet arena nitra", "zimny stadion presov", "zimny stadion trnava", "planet.tt",
    "arena wien open air", "halle e", "halle b",
    "globe wien", "arena wien grosse halle", "flex", "flex wien",
    "simm city", "helmut list halle", "seifenfabrik", "schlossbergbühne",
    "schlossbergbuehne", "orpheum graz", "stefaniensaal", "congress graz",
    "dom im berg", "p.p.c.", "postgarage", "merkur eisstadion",
    "brucknerhaus", "tabakfabrik", "losehalle",
    "szene salzburg", "argekultur", "rockhouse", "dogana",
    "congress innsbruck", "hafen innsbruck", "music hall innsbruck", "haus der musik innsbruck",
    "heidi horten-arena", "heidi horten arena", "sportpark-halle klagenfurt", "worthersee-halle",
    "messearena", "konzerthaus klagenfurt", "vzk klagenfurt", "vaz klagenfurt",
    "warehouse st polten", "warehouse st. polten", "festspielhaus st polten", "festspielhaus bregenz",
    "werkstattbühne", "conrad sohm", "voodoo club", "proxima",
    "hybrydy", "klub studio", "hype park", "klub kwadrat",
    "kwadrat", "centrum koncertowe a2", "zaklete rewiry", "firlej",
    "klub wytwornia", "wytwornia", "scenografia", "sala ziemi",
    "klub b17", "b17", "tama", "klub tama",
    "b90", "stary manez", "parlament", "teatr letni", "kino kosmos",
    "kosmos szczecin", "dk slowianin", "slowianin", "nospr",
    "klub p23", "p23", "krolestwo", "ice krakow",
    "centrum kongresowe ice", "so36", "lido", "saalchen",
    "sälchen", "columbia theater", "heimathafen neukolln", "metropol",
    "festsaal kreuzberg", "kesselhaus", "astra kulturhaus", "huxleys neue welt",
    "admiralspalast", "tempodrom", "verti music hall", "knust",
    "mojo club", "gruenspan", "uebel & gefahrlich", "markthalle hamburg",
    "fabrik", "grosse freiheit 36", "docks", "theater am grossmarkt",
    "mehr theater", "georg elser halle", "inselpark arena", "stadtpark open air",
    "ampere", "backstage munchen", "backstage werk", "kleine olympiahalle",
    "tollwood", "gebaude 9", "luxor", "club bahnhof ehrenfeld",
    "burgerhaus stollwerck", "kulturkirche koln", "essigfabrik", "gloria",
    "die kantine", "live music hall", "carlswerk victoria", "theater am tanzbrunnen",
    "das bett", "gibson club", "batschkapp", "zoom frankfurt",
    "alte oper frankfurt", "jahrhunderthalle", "conne island", "taubchenthal",
    "werk 2", "haus leipzig", "felsenkeller leipzig", "parkbuhne leipzig",
    "beatpol", "tante ju", "stromwerk", "reithalle strasse e",
    "kulturpalast dresden", "alter schlachthof", "junge garde", "freilichtbuhne grosser garten",
    "der hirsch", "serenadenhof", "z-bau", "lowensaal",
    "meistersingerhalle", "kia metropol arena",
]
# Známé kapely a interpreti navíc ke světovým/domácím/mega
# seznamům, zhruba 30-50 na zemi a světová jména podle žánru.
ZNAME_KAPELY = {
    "CZ": [
        "michal hruza", "kamil strihavka", "hentai corporation",
        "insania", "xiii. stoleti", "sto zvirat", "visaci zamek",
        "mig 21", "stein27", "psh", "smack one", "vltava",
        "johnny machel", "atmo music", "sergei barracuda",
        "pil c", "sima", "ego", "gleb", "fvck_kvlt", "mucha",
        "kaczi", "rozalie", "adela", "adonxs", "annabelle",
        "sodoma gomora", "rest", "katastrofa", "ironkap",
        "tublatanka", "vidiek", "sui vesan", "korben dallas",
        "billy barman", "para", "medial banana", "druzina",
        "cermaque", "kittchen", "zoufalci", "jitka zelenkova",
        "petr spaleny", "ricchi e poveri",
        "kurtizany z 25. avenue", "the agony", "houba",
        "helenine oci", "heľenine oči",
    ],
    "SK": [
        "billy barman", "korben dallas", "medial banana", "gleb",
        "pil c", "sima", "ego", "separ", "momo", "strapo",
        "sendreiovci", "laci strike", "tina", "dara rolins",
        "celeste buckingham", "adam durica", "zuzana smatanova",
        "maria cavojova", "katarzia", "fallgrapp", "blanch",
        "tolstoys", "walter schnitzelsson", "malalata",
        "fragile", "robo opatovsky", "kandracovci",
        "thomas anders", "enrique iglesias", "modern talking",
    ],
    "DE": [
        "sido", "apache 207", "bonez mc", "raf camora",
        "capital bra", "bushido", "farid bang", "kollegah",
        "kontra k", "nimo", "veysel", "trettmann", "ufo361",
        "shirin david", "lea", "michael schulte", "wincent weiss",
        "mark forster", "silbermond", "die arzte", "die toten hosen",
        "lindemann", "tokio hotel", "revolverheld", "kraftklub",
        "annenmaykantereit", "giant rooks", "unheilig", "eisbrecher",
        "oomph", "in extremo", "saltatio mortis", "feuerschwanz",
        "destruction", "tankard", "gamma ray", "bonnie tyler",
        "killerpilze", "callejon", "madeline juno", "cascada",
        "manfred mann", "anne clark", "solar fake", "h-blockx",
        "wanda", "bilderbuch", "die fantastischen vier",
        "xavier naidoo",
    ],
    "PL": [
        "maryla rodowicz", "lydka grubasa", "sbb", "dzem",
        "lady pank", "perfect", "budka suflera", "kult",
        "happysad", "myslovitz", "wilki", "bajm", "sanah",
        "dawid podsiadlo", "taco hemingway", "quebonafide", "mata",
        "bedoes", "white 2115", "bambi", "vader", "riverside",
        "t-love", "ira", "combi", "ene j", "kwiat jabloni",
        "daria zawialow", "mrozu", "podsiadlo", "zalewski",
        "krzysztof zalewski", "organek", "the dumplings",
        "brodka", "ralph kaminski", "kuba badach", "grzegorz hyzy",
        "sylwia grzeszczak", "ewa bem", "anna jurksztowicz",
        "marcin patrzałek", "marcin patrzalek",
    ],
    "AT": [
        "wanda", "bilderbuch", "folkshilfe", "seiler und speer",
        "hubert von goisern", "rainhard fendrich",
        "christina sturmer", "andreas gabalier",
        "melissa naschenweng", "pizzera", "eav", "opus", "falco",
        "dragony", "serenity", "bi-2", "souly", "raf camora",
        "bonez mc", "capital bra", "yung hurn", "makko",
        "pashanim", "luciano", "badchieff", "reezy",
        "bipolar femini", "mavi phoenix", "sharktank",
        "cari cari", "my ugly clementine", "leylah",
    ],
    # Světová jména podle žánru (cca 20 na žánr navíc).
    "svet": [
        # rock (~25)
        "editors", "nothing but thieves", "royal blood",
        "two door cinema club", "cage the elephant", "bad religion",
        "the cult", "tokio hotel", "take that", "kansas",
        "bruce dickinson", "michael schenker", "smokie",
        "public image ltd", "the mission", "archive", "morcheeba",
        "bonobo", "passenger", "the rasmus", "palaye royale",
        "the warning", "mgk", "machine gun kelly", "purple disco machine",
        # metal (~25)
        "bullet for my valentine", "black veil brides",
        "hollywood undead", "carcass", "decapitated", "moonspell",
        "suicide silence", "as i lay dying", "bury tomorrow",
        "whitechapel", "come back kid", "the black dahlia murder",
        "grave digger", "caliban", "imminence", "underoath",
        "sleeping with sirens", "papa roach", "three days grace",
        "breaking benjamin", "electric callboy", "babymetal",
        "jinjer", "spiritbox", "sleep token", "bad omens",
        "falling in reverse", "architects", "parkway drive",
        "gloryhammer", "primal fear", "orden ogan", "bloodbound",
        "ad infinitum", "eleine", "crypta", "skynd",
        # Potvrzené kapely z programů českých festivalů (16. 12. 2026)
        "mercyful fate", "emperor", "heaven shall burn", "hypocrisy",
        "biohazard", "agnostic front", "belphegor", "benediction",
        "devildriver", "dismember", "nile", "rotting christ",
        "batushka", "cryptopsy", "metal church", "sanctuary",
        "massacre", "textures", "wind rose", "hamatom", "hämatom",
        "krisiun", "asphyx", "blood red throne", "jungle rot",
        "fleshcrawl", "demonical", "lorna shore",
        "motionless in white", "beartooth", "i prevail",
        "fit for a king", "nekrogoblikon", "skindred", "converge",
        "faith no more", "iggy pop", "billy talent",
        "enter shikari", "simple plan", "bastille",
        "dropkick murphys", "the interrupters", "dubioza kolektiv",
        "the adicts", "madball", "h2o", "feine sahne fischfilet",
        "the exploited", "terror", "any given day",
        "smash into pieces", "massive attack", "ellie goulding",
        "5 seconds of summer", "david kushner", "myles smith",
        "melanie c", "thirty seconds to mars", "roxette",
        "chase atlantic", "loreena mckennitt",
        # pop (~20)
        "mika", "santana", "abba", "whitney houston", "sade",
        "kylie minogue", "shakira", "jennifer lopez",
        "backstreet boys", "westlife", "michael buble",
        "andrea bocelli", "il divo", "david garrett",
        "lindsey stirling", "hauser", "lizzy mcalpine",
        "noga erez", "loreen", "imany", "leon bridges",
        # rap / hip hop (~20)
        "isaiah rashad", "westside gunn", "night lovell", "ecco2k",
        "2hollis", "dominic fike", "delinquent habits",
        "cypress hill", "wu-tang", "public enemy", "ice cube",
        "nas", "busta rhymes", "method man", "run the jewels",
        "denzel curry", "lil uzi vert", "playboi carti",
        "young thug", "future", "21 savage", "asap rocky",
        "a$ap rocky",
    ],
}


# Přibližné souřadnice středů hlavních měst (pro filtr okolí ~20 km).
# U koncertů ze Songkicka se používají přesné souřadnice sálu,
# u ostatních střed města – proto je okolí jen přibližné.
SOURADNICE_MEST = {
    "Praha": (50.0755, 14.4378), "Brno": (49.1951, 16.6068),
    "Ostrava": (49.8209, 18.2625), "Plzeň": (49.7384, 13.3736),
    "Olomouc": (49.5938, 17.2509), "Hradec Králové": (50.2092, 15.8328),
    "Pardubice": (50.0343, 15.7812), "Jihlava": (49.3984, 15.5912),
    "Zlín": (49.2265, 17.6706), "Vizovice": (49.2217, 17.8528),
    "Moravský Krumlov": (49.0488, 16.3066),
    "Jaroměř": (50.3503, 15.9218), "Spálené Poříčí": (49.6057, 13.6097),
    "Tábor": (49.4144, 14.6578), "Červený Kostelec": (50.4775, 16.0939),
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
SONGKICK_STRANEK = 10  # stránky na město (50 koncertů na stránku);
# Praha je hustá: 3 stránky sahaly jen do března 2027 a Sabaton
# 2. 5. 2027 v O2 areně byl až na 5. stránce – proto 10, prázdná
# stránka sběr města ukončí dřív.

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
    "lódz": "Lodž", "gliwice": "Gliwice", "frankfurt": "Frankfurt",
    "innsbruck": "Innsbruck", "bregenz": "Bregenz",
    "klagenfurt": "Klagenfurt", "baden": "Baden",
    "brünn": "Brno", "prag": "Praha", "pressburg": "Bratislava",
}

# Kanonické názvy měst, jak mají být v datech (český tvar).
# Kromě měst se souřadnicemi i menší místa, kde se koncerty
# opravdu konají – jinak by se do filtru města nedostala.
ZNAMA_MESTA = set(SOURADNICE_MEST) | {
    "Prostějov", "Velké Meziříčí", "Sudoměřice", "Slavkov u Brna",
    "České Budějovice", "Ústí nad Labem", "Karlovy Vary",
    "Moravský Krumlov",
    "Gliwice", "Baden",
}
_MESTA_PODLE_MALEHO = {m.lower(): m for m in ZNAMA_MESTA}

# Balast, který zdroje (hlavně Live Nation) lepí za název města
# v textu detailu akce: „Prague Doors: 7:00 PM Show: 8:00 PM“,
# „Kraków Tickets Line-Up Disabled access“ apod. Všechno od
# prvního takového slova dál do pole city nepatří.
_BALAST_ZA_MESTEM = re.compile(
    r"\s*[-–—|/]?\s*\b(?:doors|show|tickets?|line-?up|disabled\s+access|"
    r"support|starts?|beginn|einlass|vstupenky|začátek)\b.*$",
    re.IGNORECASE)


def normalizuj_mesto(city):
    """Čistý kanonický název města z libovolného zdroje.

    Odřízne balast za městem (Doors/Show/Tickets/…), časy a
    sjednotí cizí varianty (Prague -> Praha, Kraków -> Krakov,
    Lódz -> Lodž). Neznámé, ale čisté město nechá být."""
    mesto = re.sub(r"\s+", " ", (city or "")).strip(" ,;-–—|/")
    if not mesto:
        return ""
    mesto = _BALAST_ZA_MESTEM.sub("", mesto).strip(" ,;-–—|/")
    # „Praha, Česká republika“ / „Prague, Czech Republic“
    mesto = mesto.split(",")[0].strip()
    # Samotný čas na konci: „Brno 19:00“, „Brno 7:30 PM“
    mesto = re.sub(r"\s+\d{1,2}[:.]\d{2}\s*(?:AM|PM)?$", "",
                   mesto, flags=re.IGNORECASE).strip(" ,;-–—|/")
    klic = mesto.lower()
    if klic in MESTA_EN_CZ:
        return MESTA_EN_CZ[klic]
    if klic in _MESTA_PODLE_MALEHO:
        return _MESTA_PODLE_MALEHO[klic]
    return mesto

KNOWN_VENUES = [
    ("t-arena", "T ARENA", "Brno", "CZ", "https://www.t-arena.cz/cs/program/hudba"),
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
    ("rock castle", "Zámecký park Moravský Krumlov (Rock Castle festival)",
     "Moravský Krumlov", "CZ", "https://www.rockcastle.cz/cs/e-shop"),
    ("moravský krumlov", "Zámecký park Moravský Krumlov (Rock Castle festival)",
     "Moravský Krumlov", "CZ", "https://www.rockcastle.cz/cs/e-shop"),
    ("metalfest", "Amfiteátr Lochotín Plzeň (Metalfest festival)",
     "Plzeň", "CZ", "https://www.metalfest.cz/cs/e-shop"),
    ("amfiteátr lochotín", "Amfiteátr Lochotín Plzeň (Metalfest festival)",
     "Plzeň", "CZ", "https://www.metalfest.cz/cs/e-shop"),
    ("ostrava v plamenech", "Dolní Vítkovice Ostrava (Ostrava v plamenech festival)",
     "Ostrava", "CZ", "https://www.mastersofrock.cz/cs/e-shop"),
    ("brutal assault", "Pevnost Josefov Jaroměř (Brutal Assault festival)",
     "Jaroměř", "CZ", "https://brutalassault.cz/cs/tickets"),
    ("pevnost josefov", "Pevnost Josefov Jaroměř (Brutal Assault festival)",
     "Jaroměř", "CZ", "https://brutalassault.cz/cs/tickets"),
    ("basinfire", "Spálené Poříčí (Basinfirefest festival)",
     "Spálené Poříčí", "CZ", "https://basin.cz/cs/tickets"),
    ("rock for people", "Park 360 Hradec Králové (Rock for People festival)",
     "Hradec Králové", "CZ", "https://rockforpeople.cz/tickets/"),
    ("mighty sounds", "Letiště Tábor – Čápův Dvůr (Mighty Sounds festival)",
     "Tábor", "CZ", "https://tickets.mightysounds.cz"),
    ("colours of ostrava", "Dolní Vítkovice Ostrava (Colours of Ostrava festival)",
     "Ostrava", "CZ", "https://www.colours.cz/vstupenky/"),
    ("dolní vítkovice", "Dolní Vítkovice Ostrava (Colours of Ostrava festival)",
     "Ostrava", "CZ", "https://www.colours.cz/vstupenky/"),
    ("czech death fest", "Autokemp Brodský Červený Kostelec (Czech Death Fest festival)",
     "Červený Kostelec", "CZ", "https://mgcdf.cz/en/tickets"),
    ("brodský", "Autokemp Brodský Červený Kostelec (Czech Death Fest festival)",
     "Červený Kostelec", "CZ", "https://mgcdf.cz/en/tickets"),
    ("masters of rock", "Masters of Rock Café", "Zlín", "CZ",
     "https://www.mastersofrockcafe.cz/program/"),
    ("wiener stadthalle", "Wiener Stadthalle", "Vídeň", "AT", "https://www.stadthalle.com/"),
    # Velké open-air areály, stadiony a letiště (14. 12. 2026):
    # koncerty odtud přicházejí přes prodejce/Songkick, známé
    # místo z oznámení správně určí město, zemi a odkaz.
    ("milovice", "Letiště Milovice", "Milovice", "CZ", "https://www.ticketportal.cz/"),
    ("park 360", "Park 360", "Hradec Králové", "CZ", "https://park360.cz/"),
    ("letiště hradec", "Park 360", "Hradec Králové", "CZ", "https://park360.cz/"),
    ("letiste hradec", "Park 360", "Hradec Králové", "CZ", "https://park360.cz/"),
    ("vypich", "Vypich", "Praha", "CZ", "https://www.livenation.cz/event/allevents"),
    ("strahov", "Strahov", "Praha", "CZ", "https://www.ticketportal.cz/"),
    ("eden", "Fortuna Arena", "Praha", "CZ", "https://www.ticketportal.cz/"),
    ("tehelné pole", "Tehelné pole", "Bratislava", "SK", "https://www.ticketportal.sk/"),
    ("tehelne pole", "Tehelné pole", "Bratislava", "SK", "https://www.ticketportal.sk/"),
    ("letisko trenčín", "Letisko Trenčín", "Trenčín", "SK", "https://www.ticketportal.sk/"),
    ("letisko trencin", "Letisko Trenčín", "Trenčín", "SK", "https://www.ticketportal.sk/"),
    ("tipos aréna", "TIPOS Aréna", "Bratislava", "SK", "https://www.ticketportal.sk/"),
    ("tipos arena", "TIPOS Aréna", "Bratislava", "SK", "https://www.ticketportal.sk/"),
    ("ondreja nepelu", "TIPOS Aréna", "Bratislava", "SK", "https://www.ticketportal.sk/"),
    ("ernst-happel", "Ernst-Happel-Stadion", "Vídeň", "AT", "https://www.oeticket.com/"),
    ("donauinsel", "Donauinsel", "Vídeň", "AT", "https://www.oeticket.com/"),
    ("krieau", "Krieau", "Vídeň", "AT", "https://www.oeticket.com/"),
    ("schwarzlsee", "Schwarzlsee", "Štýrský Hradec", "AT", "https://www.oeticket.com/"),
    ("pge narodowy", "PGE Narodowy", "Varšava", "PL", "https://www.ticketmaster.pl/"),
    ("stadion śląski", "Stadion Śląski", "Chorzów", "PL", "https://www.ticketmaster.pl/"),
    ("stadion slaski", "Stadion Śląski", "Chorzów", "PL", "https://www.ticketmaster.pl/"),
    ("tauron arena", "Tauron Arena", "Krakov", "PL", "https://www.ticketmaster.pl/"),
    ("atlas arena", "Atlas Arena", "Lodž", "PL", "https://www.ticketmaster.pl/"),
    ("ergo arena", "Ergo Arena", "Gdaňsk", "PL", "https://www.ticketmaster.pl/"),
    ("lotnisko bemowo", "Lotnisko Bemowo", "Varšava", "PL", "https://www.ticketmaster.pl/"),
    ("bemowo", "Lotnisko Bemowo", "Varšava", "PL", "https://www.ticketmaster.pl/"),
    ("olympiastadion berlin", "Olympiastadion", "Berlín", "DE", "https://www.ticketmaster.de/"),
    ("waldbühne", "Waldbühne", "Berlín", "DE", "https://www.ticketmaster.de/"),
    ("waldbuehne", "Waldbühne", "Berlín", "DE", "https://www.ticketmaster.de/"),
    ("uber arena", "Uber Arena", "Berlín", "DE", "https://www.ticketmaster.de/"),
    ("veltins", "Veltins Arena", "Gelsenkirchen", "DE", "https://www.ticketmaster.de/"),
    ("signal iduna", "Signal Iduna Park", "Dortmund", "DE", "https://www.ticketmaster.de/"),
    ("volksparkstadion", "Volksparkstadion", "Hamburk", "DE", "https://www.ticketmaster.de/"),
    ("barclays arena", "Barclays Arena", "Hamburk", "DE", "https://www.ticketmaster.de/"),
    ("lanxess", "Lanxess Arena", "Kolín nad Rýnem", "DE", "https://www.ticketmaster.de/"),
    ("festhalle", "Festhalle", "Frankfurt", "DE", "https://www.ticketmaster.de/"),
    ("schleyer", "Hanns-Martin-Schleyer-Halle", "Stuttgart", "DE", "https://www.ticketmaster.de/"),
    ("arena leipzig", "Arena Lipsko", "Lipsko", "DE", "https://www.ticketmaster.de/"),
    ("olympiapark", "Olympiapark", "Mnichov", "DE", "https://www.ticketmaster.de/"),
    ("allianz arena", "Allianz Arena", "Mnichov", "DE", "https://www.ticketmaster.de/"),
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
                   "Chrome/131.0.0.0 Safari/537.36"),
    "Accept": ("text/html,application/xhtml+xml,application/xml;q=0.9,"
               "image/avif,image/webp,*/*;q=0.8"),
    "Accept-Language": "cs-CZ,cs;q=0.9,en-US;q=0.8,en;q=0.7",
    "Upgrade-Insecure-Requests": "1",
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Site": "none",
    "Sec-Fetch-User": "?1",
    "sec-ch-ua": '"Google Chrome";v="131", "Chromium";v="131", "Not_A Brand";v="24"',
    "sec-ch-ua-mobile": "?0",
    "sec-ch-ua-platform": '"Windows"',
}

_SESSION = requests.Session()
_SESSION.headers.update(HEADERS)


def stahni(url, timeout=20, pokusu=3):
    """GET s opakováním. Songkick aj. z datacentrových IP (GitHub
    Actions) občas vrací 403/429/503 – jeden pokus nestačí. Při
    trvalé blokaci vyhodí výjimku a main() zachová stará data zdroje."""
    posledni = None
    for pokus in range(pokusu):
        try:
            resp = _SESSION.get(url, timeout=timeout)
            if resp.status_code in (403, 429, 500, 502, 503) and pokus < pokusu - 1:
                print(f"  [stahni {resp.status_code}] {url} – opakuji...")
                time.sleep(2 * (pokus + 1))
                continue
            resp.raise_for_status()
            return resp
        except requests.RequestException as e:
            posledni = e
            if pokus < pokusu - 1:
                time.sleep(2 * (pokus + 1))
    raise posledni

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
        r"\s+(?:se vrací|se vracejí|se vrátí|oznamuje turné|hlásí turné|míří|oslaví|vstoupí)\b.*$",
        r"\s+(?:PŘIDÁVÁ|přidává|přidávají|v roce 202\d|zavítají|zavítá|přijedou|přijede)\b.*$",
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


# Známí interpreti podle žánru. Jen když kapelu poznáme, nebo popis
# obsahuje jasné žánrové slovo, žánr přidělíme. Jinak vracíme ""
# (žánr neuveden) – takový koncert se do filtru Rock/Metal/Pop/…
# vůbec nedostane. Dřív se hádal výchozí "Rock", takže ve filtru
# Rock+Metal byla i Jitka Čvančarová s vánočním galavečerem.
ZNAMI_INTERPRETI = {
    "Metal": [
        "mastodon", "kamelot", "tarja", "paradise lost", "igorrr",
        "u.d.o.", "accept", "hammerfall", "helloween", "blind guardian",
        "iron maiden", "judas priest", "metallica", "sabaton", "slayer",
        "slipknot", "korn", "manowar", "anthrax", "meshuggah", "megadeth",
        "pantera", "disturbed", "godsmack", "shinedown", "halestorm",
        "within temptation", "nightwish", "epica", "powerwolf",
        "amon amarth", "arch enemy", "in flames", "kreator", "sodom",
        "dragonforce", "napalm death", "cannibal corpse", "gojira",
        "lamb of god", "machine head", "trivium", "killswitch engage",
        "five finger death punch", "avenged sevenfold", "ghost",
        "volbeat", "rammstein", "amon", "behemoth", "cradle of filth",
        "children of bodom", "dark tranquility", "dark tranquillity",
        "eluveitie", "ensiferum", "finntroll", "korpiklaani", "alestorm",
        "sabaton", "powerwolf", "battle beast", "beast in black",
        "gloryhammer", "primal fear", "orden ogan", "bloodbound",
        "ad infinitum", "eleine", "crypta",
        "mercyful fate", "emperor", "heaven shall burn", "hypocrisy",
        "biohazard", "agnostic front", "belphegor", "benediction",
        "devildriver", "dismember", "nile", "rotting christ",
        "batushka", "cryptopsy", "metal church", "sanctuary",
        "massacre", "textures", "wind rose", "hämatom", "krisiun",
        "asphyx", "blood red throne", "jungle rot", "fleshcrawl",
        "demonical", "lorna shore", "motionless in white",
        "beartooth", "i prevail", "fit for a king", "nekrogoblikon",
        "terror", "any given day", "madball", "h2o",
        "evanescence", "parkway drive", "architects",
        "sleeping with sirens", "static-x",
        "deloraine", "eihwar", "törr", "debustrol", "arakain",
        "dymytry", "traktor", "alkehol", "tsa", "imminence",
        "black veil brides", "hollywood undead", "whitechapel",
        "electric callboy", "carcass", "the halo effect",
        "omnium gatherum", "sonata arctica", "dream theater",
        "till lindemann", "trha", "trhä", "avatar", "karnivool",
        "august burns red", "sylosis", "ministry", "die krupps",
        "in this moment", "diamond head",         "queensryche", "iron savior", "ill nino", "firewind",
        "dynazty", "coal chamber", "candlemass",         "black label society", "axel rudi pell", "alien weaponry",
        "yngwie malmsteen", "tygers of pan tang",
        "twisted sister", "the raven age", "symphony x",
        "stabbing westward", "quiet riot", "pop evil",
        "otep", "nevermore", "nanowar of steel", "mystic prophecy",
        "monster magnet", "megaherz", "masterplan", "manimal",
        "michael schenker", "msg", "lordi", "lizzy borden", "liv sin",
        "lion's share", "king diamond", "jorn", "herman frank",
        "hatebreed", "grand magus", "gemini syndrome", "freedom call",
        "eclipse", "days of jupiter",
        "clawfinger", "clutch", "brainstorm",
        "blaze bayley", "armored saint", "anvil",
        "amaranthe", "axxis", "3teeth", "rob zombie",
        "steve harris", "krucipüsk", "krucipusk",
        "cocotte minute", "gaia mesiah",
        "skillet", "p.o.d.", "body count", "poppy", "knocked", "loose",
        "a day to remember", "marilyn manson", "apocalyptica",
        "dimmu borgir", "steel panther", "running wild", "doro", "the hu",
        "ice nine kills", "slaughter to prevail", "mayhem", "obituary",
        "insomnium", "lord of the lost", "savatage", "satyricon", "primus",
        "periphery", "carpenter brut", "perturbator", "electric wizard",
        "therion", "enslaved", "cult of luna", "alcest",
        "animals as leaders", "floor jansen", "marko hietala",
        "the gathering", "beyond the black", "visions of atlantis", "pain",
        "sirenia", "xandria", "equilibrium", "brothers of metal",
        "kissin' dynamite", "rage", "crematory", "evergrey", "septicflesh",
        "marduk", "municipal waste", "soen", "orphaned land", "warkings",
        "nervosa", "van canto",
    ],
    "Rock": [
        "kabát", "škwor", "tři sestry", "divokej bill", "mňága",
        "michal prokop", "david koller", "lucie", "chinaski", "olympic",
        "wohnout", "horkýže slíže", "no name", "progres 2", "flamengo",
        "dire straits", "deep purple", "purpendicular", "pink floyd",
        "queen", "the animals", "creedence", "ac/dc", "guns n' roses",
        "nickelback", "scorpions", "alice cooper", "europe", "whitesnake",
        "def leppard", "bon jovi", "aerosmith", "kiss", "ozzy",
        "black sabbath", "led zeppelin", "the rolling stones",
        "bruce springsteen", "bryan adams", "eric clapton", "sting",
        "muse", "coldplay", "imagine dragons", "depeche mode",
        "linkin park", "bring me the horizon", "fall out boy",
        "jelen", "vypsaná fixa", "mandrage", "rybičky 48", "harlej",
        "zakázaný ovoce", "iná", "ine kafe", "inekafe", "polemic", "desmod",
        "gladiátor", "tublatanka", "elán", "vidiek",
        "purpendicular", "ian paice", "strange kind of women",
        "dire strats", "the machine performs pink floyd",
        "nothing but thieves", "dave hause", "editors",
        "the rasmus", "palaye royale", "mother's cake",
        "grade 2", "voyage 35", "kaleo", "thirty seconds to mars",
        "greta van fleet", "roger waters", "rod stewart",
        "kula shaker", "reef", "reytons", "the reytons",
        "placebo", "public image ltd", "smokie", "suzi quatro",
        "wishbone ash", "thundermother",
        "alt-j", "colour haze", "eagle-eye cherry", "joker out",
        "tornado lue", "tornádo lue", "prazsky vyber",
        "pražský výběr",
        "faith no more", "iggy pop", "billy talent", "enter shikari",
        "simple plan", "bastille", "dropkick murphys",
        "the interrupters", "dubioza kolektiv", "the adicts",
        "feine sahne fischfilet", "the exploited", "smash into pieces",
        "skindred", "converge", "kurtizány z 25. avenue", "the agony",
        "houba", "blink-182", "dead daisies",
        "pendragon", "rush",         "marco sfogli", "zz top", "alan parsons", "styx",
        "steve vai", "michael romeo", "marillion", "lynyrd skynyrd",
        "wolfmother",
        "tyketto", "the who", "the mars volta",
        "ted nugent", "tal wilkenfeld",
        "stevie nicks", "steve miller band",         "seether",         "radiohead", "rabbit junk", "puddle of mudd",
        "paul gilbert", "one desire", "neal morse",
        "long distance calling",         "lenny kravitz", "kings of leon", "joan jett",         "h.e.a.t", "gotthard", "eagles", "doobie brothers", "journey",
        "billy idol", "joe satriani", "joe bonamassa", "beth hart",
        "guthrie govan", "nuno bettencourt", "extreme",
        "zakk wylde", "marty friedman", "andy timmons",
        "eric johnson", "steve morse", "dixie dregs",
        "electric light orchestra", "jeff lynne's elo",
        "jeff lynne", "genesis",
        "zrní", "wanastowi vjecy",
        "daniel landa", "framus five", "fleret",
        "buty", "krausberry", "walda gang", "ready kirken", "katapult",
        "aleš brichta", "totální nasazení",
        "the prodigy", "manic street preachers", "franz ferdinand",
        "the hives", "biffy clyro", "weezer", "wolf alice", "idles",
        "yungblud", "the darkness", "fontaines d.c.", "sex pistols",
        "all time low", "tame impala", "the cure", "florence + the machine",
        "rag'n'bone man", "the killers", "snow patrol", "skunk anansie",
        "the libertines", "my chemical romance", "nick cave",
        "nick cave & the bad seeds", "hollywood vampires", "uriah heep",
        "the pretty reckless", "one ok rock", "bob dylan",
        "the sisters of mercy", "argema",
    ],
    "Pop": [
        "monkey business", "ewa farna", "kryštof", "tata bojs", "mirai",
        "imt smile", "richard müller", "dan bárta", "ben cristovao",
        "vojtech dyk", "vojtěch dyk", "abba", "whitney houston", "sade",
        "adele", "ed sheeran", "bruno mars", "mika", "santana",
        "jitka zelenková", "petr spálený", "jitka čvančarová",
        "janek ledecký", "lucie bílá", "karel gott", "helena vondráčková",
        "michal david", "dara rolins", "tina", "celeste buckingham",
        "vesna", "rozálie", "bratři ebenové", "václav noid bárta",
        "žbirka", "zbirka", "dalibor janda", "jarek nohavica",
        "drupi", "adela", "adéla", "loboda", "james blunt",
        "peter nagy", "anna k", "richard krajco", "richard krajčo",
        "tom jones", "eros ramazzotti", "ronan keating",
        "jean-michel jarre", "purple disco machine", "lea",
        "xavier naidoo", "chase atlantic", "loreena mckennitt",
        "noga erez", "slayyyter", "habera", "sebastian",
        "tereza maskova", "tereza mašková", "adam durica",
        "adam Ďurica", "o5 a radec", "thomas anders",
        "andreas gabalier", "k-pop", "kpop", "enrique iglesias",
        "ricchi e poveri", "marie rottrova", "marie rottrová",
        "jitka zelenkova", "jitka zelenková", "petr spalený",
        "petr spaleny", "jiri korn", "jiří korn", "kandracovci",
        "kandráčovci", "bonobo", "hex girlfriend",
        "o5 a radecek", "o5 a radeček",
        "massive attack", "ellie goulding", "5 seconds of summer",
        "david kushner", "myles smith", "melanie c", "mig 21",
        "robbie williams", "fragile", "robo opatovský",
        "robo opatovsky", "kandráčovci", "kandracovci",
        "kool & the gang",
        "stevie wonder",         "earth wind & fire", "diana ross",         "the pointer sisters", "the human league",         "the b-52's", "tears for fears",
        "sister sledge", "simply red", "rod stewart",         "rick astley", "pet shop boys",
        "ottawan", "new order", "johnny hates jazz",         "gloria gaynor", "frankie valli", "dazz band",
        "cyndi lauper", "billy ocean", "10cc", "pendulum",
        "level 42", "václav neckář", "ivan mládek", "jiří suchý",
        "ilona csáková", "jaromír nohavica",
        "stanislav hložek", "pavel callta", "olga lounová",         "modus", "monika absolonová", "aneta langerová", "petr spálený",
        "jiří štědroň", "hana ulrychová", "the tap tap",
        "avril lavigne", "halsey", "jamiroquai", "lp", "grace jones",
        "aurora", "rosalía", "lewis capaldi", "onerepublic", "niall horan",
        "sam smith", "zara larsson", "the chainsmokers", "lorde",
        "teddy swims", "moby", "the weeknd", "ariana grande", "tate mcrae",
        "jonas brothers", "katy perry", "louis tomlinson", "pitbull",
        "maluma", "conan gray", "the pussycat dolls", "melanie martinez",
        "gwen stefani", "ne-yo", "akon", "duran duran", "justin bieber",
        "ricky martin", "raye", "tom odell", "charlie puth", "gorillaz",
        "martina pártlová", "marika gombitová", "leoš mareš",
        "mikolas josef", "adam mišík", "sofian medjmedj", "pam rabbit",
        "barbora poláková", "tereza kerndlová", "petr kolář", "lunetic",
        "emma smetana", "jordan haj",
    ],
    "Rap": [
        "viktor sheen", "majk spirit", "rytmus", "separ",
        "yzo empire", "calin", "stev", "sergei barracuda", "labello",
        "eminem", "snoop dogg", "50 cent", "ecco2k", "2hollis",
        "hanova bulhar", "renne dang", "refew", "sobel", "nimo",
        "die antwoord", "kneecap", "sean paul", "shaggy",
        "tyler, the creator", "don toliver", "yung lean", "kontrafakt",
        "kapitán demo", "sara rikas", "redzed", "ektor",
    ],
    "Hip hop": [
        "psh", "prago union", "naše věc", "champion sound",
        "kendrick lamar", "jay-z", "chase and status",
    ],
}


_ZANR_REGEX = {}


def _zanr_regex(zanr):
    if zanr not in _ZANR_REGEX:
        norm = sorted({_normalizuj_text(j)
                       for j in ZNAMI_INTERPRETI[zanr] if j},
                      key=len, reverse=True)
        _ZANR_REGEX[zanr] = re.compile(
            r"(?<![a-z0-9])(?:"
            + "|".join(re.escape(j) for j in norm)
            + r")(?![a-z0-9])")
    return _ZANR_REGEX[zanr]


def odhadni_zanr(text: str, vychozi: str = "", popis: str = "") -> str:
    """Žánr jen z jasného důkazu: známý interpret v názvu, nebo
    žánrové slovo v názvu/popisu. Bez důkazu "" (neuhadovat Rock).
    `vychozi` se použije jen pro ryze metalové magazíny.
    Známá jména se v popisu nehledají – popis zmiňuje kdekoho
    (třeba "Lucie" v textu o někom jiném) a žánr by byl špatně."""
    lower = (text or "").lower()
    # Porovnávej bez diakritiky: „ADAM ĎURICA“ i „Pražský výběr“
    # se jinak v seznamu bez diakritiky nenajdou.
    norm = _normalizuj_text(text)
    if je_jiri_korn(text):
        return "Pop"  # Jiří Korn není metaloví Korn
    for zanr in ("Metal", "Rock", "Pop", "Rap", "Hip hop"):
        if _zanr_regex(zanr).search(norm):
            return zanr
    lower = f"{lower} {(popis or '').lower()}"
    if any(k in lower for k in [
            "metal", "thrash", "death metal", "black metal", "metalcore",
            "deathcore", "grindcore", "doom", "sludge", "hardcore punk",
            "heavy metal", "power metal", "symphonic metal",
            "symfonického metalu", "metalová kapela", "metalové kapely",
            "metalových kapel"]):
        return "Metal"
    if any(k in lower for k in [
            "rocková kapela", "rockové kapely", "rockových kapel",
            "rockový koncert", "hard rock", "punk rock", "punková",
            "alternativní rock", "indie rock", "rock'n'roll",
            "rock and roll", "rocková legenda", "rockové legendy"]):
        return "Rock"
    if "hip hop" in lower or "hip-hop" in lower:
        return "Hip hop"
    if any(k in lower for k in ["rapper", "rapová", "rapový", "rapové"]):
        return "Rap"
    if any(k in lower for k in [
            "popová", "popový", "popové", "popstar", "popová hvězda",
            "funk", "soul", "r&b", "muzikál", "galavečer", "šanson"]):
        return "Pop"
    return vychozi if vychozi in ("Metal",) else ""

FESTIVAL_VZOR = re.compile(
    r"\b(festival|open[ -]?air|fest)\b", re.IGNORECASE)


def je_festival(band: str, title: str, venue: str) -> bool:
    return bool(FESTIVAL_VZOR.search(f"{band} {title} {venue}"))


# Oficiální program festivalu pro tlačítko „Program festivalu"
# na kartě (Jean 19. 12. 2026: jen u festivalů). Adresy ověřeny
# 19. 12. 2026; Mighty Sounds má program podle ročníku.
FESTIVAL_PROGRAMY = [
    ("brutal assault", "https://brutalassault.cz/cs/line-up"),
    ("rock for people", "https://rockforpeople.cz/lineup/"),
    ("basinfirefest", "https://basin.cz/cs/line-up"),
    ("mighty sounds", "https://www.mightysounds.cz/rocnik/{rok}"),
    ("colours of ostrava", "https://www.colours.cz/ucinkujici/"),
    ("czech death fest", "https://mgcdf.cz/en/bands"),
    ("rock castle", "https://www.rockcastle.cz/cs/program"),
    ("masters of rock", "https://www.mastersofrock.cz/cs/program"),
    ("ostrava v plamenech", "https://ostravavplamenech.cz/"),
    ("metalfest", "https://www.metalfest.cz/cs/program"),
    ("nova rock", "https://www.novarock.at/en/lineup/"),
    ("rock am ring", "https://www.rock-am-ring.com/en/line-up"),
    ("rock im park", "https://www.rock-im-park.com/en/line-up"),
    ("wacken", "https://www.wacken.com/en/line-ups/bands/"),
    ("mystic festival", "https://www.mysticfestival.pl/en/artists"),
    ("pol'and'rock", "https://en.polandrockfestival.pl/"),
    ("pohoda", "https://www.pohodafestival.sk/en/artists/music"),
]


# Oficiální loga festivalů (Jean 19. 12. 2026: u festivalů
# jen celé oficiální logo, případně rok, ne plakát ani
# oříznutý nápis). Hlídač dosazuje jen název loga
# (festival-*.png/svg), samotná loga jsou vložená jako
# data URI přímo v index.html, aby nepotřebovala
# samostatné binární soubory na GitHubu.
FESTIVAL_LOGA = [
    ("brutal assault", "festival-brutal-assault.png"),
    ("rock for people", "festival-rock-for-people.svg"),
    ("basinfirefest", "festival-basinfirefest.png"),
    ("mighty sounds", "festival-mighty-sounds.png"),
    ("colours of ostrava", "festival-colours-of-ostrava.png"),
    ("czech death fest", "festival-czech-death-fest.png"),
    ("rock castle", "festival-rock-castle.svg"),
    ("masters of rock", "festival-masters-of-rock.png"),
    ("ostrava v plamenech", "festival-ostrava-v-plamenech.png"),
    ("metalfest", "festival-metalfest.png"),
    ("nova rock", "festival-nova-rock.png"),
    ("rock am ring", "festival-rock-am-ring.png"),
    ("rock im park", "festival-rock-im-park.png"),
    ("wacken", "festival-wacken.png"),
    ("mystic festival", "festival-mystic-festival.png"),
    ("pol'and'rock", "festival-polandrock.png"),
    ("pohoda", "festival-pohoda.svg"),
]


def festival_logo(akce: dict) -> str:
    """Soubor oficiálního loga festivalu, jinak prázdný řetězec.
    Nejdřív rozhoduje pole festival, teprve potom místo/název,
    aby se např. Colours a Ostrava v plamenech (obě Dolní
    Vítkovice) nepopletly."""
    for pole in ("festival", "venue", "title"):
        text = _normalizuj_text(akce.get(pole, ""))
        if "winter masters" in text:
            return ""
        for klic, soubor in FESTIVAL_LOGA:
            if _normalizuj_text(klic) in text:
                return soubor
    return ""


def festival_program_url(akce: dict) -> str:
    """Odkaz na program festivalu, jinak prázdný řetězec."""
    text = _normalizuj_text(
        f"{akce.get('festival', '')} {akce.get('venue', '')} "
        f"{akce.get('title', '')}")
    for klic, url in FESTIVAL_PROGRAMY:
        if _normalizuj_text(klic) in text:
            rok = (akce.get("date") or "")[:4] or str(TODAY.year)
            return url.format(rok=rok)
    return ""


def urci_uroven(band: str, venue: str) -> str:
    """'star' = světová hvězda / velká hala, 'favorite' = pevný seznam
    oblíbených, 'other' = ostatní. Vlastní kapely přidává aplikace."""
    b = (band or "").lower()
    if je_velka_hala(venue):
        return "star"
    # Tribute/revival kapely nejsou světové hvězdy, i když nesou
    # jméno slavné kapely v názvu.
    if any(m in b for m in ("tribute", "revival", "duo jatekok")):
        return "other"
    pismeno = r"[a-záčďéěíňóřšťúůýž0-9]"
    # Jiří Korn není metalová kapela Korn – shoda příjmení
    # z něj světovou hvězdu nedělá.
    jiri_korn = je_jiri_korn(b)
    if any(re.search(rf"(?<!{pismeno}){re.escape(h)}(?!{pismeno})", b)
           for h in SVETOVE_HVEZDY
           if not (jiri_korn and h == "korn")):
        return "star"
    if any(b == o.lower() or o.lower() in b for o in OBLIBENE_KAPELY):
        return "favorite"
    return "other"


def je_domaci_hvezda(band: str) -> bool:
    """Jen 15 českých hvězd ze seznamu DOMACI_HVEZDY. Tribute/revival označení nedostanou, stejně
    jako u světových hvězd. Jméno se hledá jako celé slovo /
    fráze, aby krátká jména (Hex, Team, Doga) nechytala cizí
    názvy, ve kterých jsou jen jako část slova."""
    b = (band or "").lower()
    if any(m in b for m in ("tribute", "revival", "duo jatekok")):
        return False
    pismeno = r"[a-záčďéěíňóřšťúůýž0-9]"
    return any(
        re.search(rf"(?<!{pismeno}){re.escape(jmeno)}(?!{pismeno})", b)
        for jmeno in DOMACI_HVEZDY)


def je_mega(band: str) -> bool:
    """Mega hvězda ze seznamu MEGA_HVEZDY (první patnáctka
    v žánru). Tribute/revival/relived označení nedostanou.
    Jméno se hledá jako celé slovo / fráze, aby krátká jména
    (Muse, Pink, Ghost, Korn) nechytala cizí názvy."""
    b = (band or "").lower()
    if any(m in b for m in ("tribute", "revival", "relived",
                            "one vision of", "duo jatekok",
                            "symfonicznie", "symphonic tribute",
                            "a date with")):
        return False
    # Jednoslovná mega jména jen jako celé jméno / začátek názvu,
    # jinak "Adele Charvet" nebo "Nouvelle Vague: A Date with
    # Depeche Mode" dostanou mega odznak neprávem.
    for jmeno in ("adele", "ghost", "muse", "queen", "u2", "drake"):
        if re.search(rf"\b{re.escape(jmeno)}\b", b):
            return b.strip() == jmeno or b.strip().startswith(
                (jmeno + ":", jmeno + " -", jmeno + " +",
                 jmeno + " live", jmeno + " tour"))
    # „Pink“ jen jako celé jméno (P!NK), jinak by chytalo
    # např. The Australian Pink Floyd Show.
    if b.strip() in ("pink", "p!nk"):
        return True
    pismeno = r"[a-záčďéěíňóřšťúůýž0-9]"
    # Jiří Korn není metalová kapela Korn – shoda příjmení
    # z něj mega koncert nedělá.
    jiri_korn = je_jiri_korn(b)
    return any(
        re.search(rf"(?<!{pismeno}){re.escape(jmeno)}(?!{pismeno})", b)
        for jmeno in MEGA_HVEZDY
        if jmeno != "pink" and not (jiri_korn and jmeno == "korn"))


def _normalizuj_text(text: str) -> str:
    text = (text or "").lower()
    for puvodni, nahrada in (("ł", "l"), ("ø", "o"), ("đ", "d"),
                             ("ß", "ss"), ("æ", "ae"), ("œ", "oe")):
        text = text.replace(puvodni, nahrada)
    return bez_diakritiky(text)


def je_jiri_korn(text: str) -> bool:
    """Jiří Korn (i zápisy Jíří/Jiri a obrácené pořadí)
    není metalová kapela Korn. Rozhodují celá slova jména,
    takže samotné „Korn“ ani „KORNCEPT“ nestačí."""
    slova = set(re.findall(r"[a-z0-9]+", _normalizuj_text(text)))
    return "jiri" in slova and "korn" in slova


def je_znama_kapela(band: str) -> bool:
    """Známá kapela/interpet ze seznamů (světové, domácí, mega,
    známí interpreti podle žánru a ZNAME_KAPELY podle zemí).
    Tribute/revival známá kapela není, i když nese slavné jméno."""
    b = _normalizuj_text(band)
    if any(m in b for m in ("tribute", "revival", "relived",
                            "one vision of", "duo jatekok",
                            "symfonicznie")):
        return False
    if _auto_znama_z_cache(band):
        return True
    return bool(_znama_regex().search(b))


_ZNAMA_REGEX = None


def _znama_regex():
    """Jeden předkompilovaný regex ze všech seznamů známých
    kapel (jinak by se seznam ~600 jmen skládal pro každý
    koncert znovu a sběr by se výrazně zpomalil)."""
    global _ZNAMA_REGEX
    if _ZNAMA_REGEX is None:
        # ZNAMI_INTERPRETI (žánrový seznam) se sem schválně
        # nepočítá – je široký a střední sály by zase zaplnil
        # stovkami koncertů. Známá kapela pro střední sál je
        # jen kurátorský seznam ZNAME_KAPELY + světové/domácí/mega.
        jmena = (list(ZNAME_SVETOVE_KAPELY)
                 + list(ZNAME_DOMACI_KAPELY)
                 + list(SVETOVE_HVEZDY) + list(DOMACI_HVEZDY)
                 + list(MEGA_HVEZDY)
                 + [j for seznam in ZNAME_KAPELY.values()
                    for j in seznam]
                 + list(OBLIBENE_KAPELY))
        norm = sorted({_normalizuj_text(j) for j in jmena if j},
                      key=len, reverse=True)
        pismeno = r"[a-z0-9]"
        _ZNAMA_REGEX = re.compile(
            rf"(?<!{pismeno})(?:"
            + "|".join(re.escape(j) for j in norm)
            + rf")(?!{pismeno})")
    return _ZNAMA_REGEX


# --- Automatické doplňování známých jmen (v108, 28. 12. 2026) ---
# Jméno mimo ruční seznamy, jehož koncert by jinak neprošel
# (střední sál / malý klub), se ověří na Wikipedii a Wikidatech:
# přesná shoda článku, aspoň 20 jazykových verzí (nebo 25
# sitelinků), žánr ne převážně jazz, žádný tribute název a druhý
# signál (Spotify ID, nebo aspoň 5 000 zobrazení článku měsíčně).
# Výsledek se ukládá do znami_auto.json, takže se jméno ověřuje
# jen jednou; ruční seznamy mají přednost a automatika nic
# neubírá (české kapely dál řeší ruční seznam a velikost haly).
# Když Wikipedia neodpoví, nic se nepřidá a chování je jako dřív.
# Vypnutí: GIGRADAR_AUTO=0.
_AUTO_SOUBOR = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "znami_auto.json")
_AUTO_CACHE = None
_AUTO_SIT_SELHALA = set()
_AUTO_POCET = 0
_AUTO_LIMIT = 30
_AUTO_UA = {"User-Agent": "GigRadar/1.0 (Bubluv hlidac koncertu)"}
_AUTO_JAZZ = ("jazz", "bebop", "hard bop", "post-bop",
              "modal jazz", "smooth jazz", "jazz-funk",
              "jazz fusion", "swing")


def _auto_jadro(band: str) -> str:
    return re.split(r"\s+feat\.?\s+|\s+ft\.?\s+|\s*[:–-]\s+",
                    (band or "").strip(), flags=re.IGNORECASE)[0].strip()


def _auto_cache():
    global _AUTO_CACHE
    if _AUTO_CACHE is None:
        _AUTO_CACHE = {}
        # Cache se nese i v koncerty.json (klíč znamiAuto), protože
        # ten workflow ukládá do repa; znami_auto.json je viditelná
        # kopie, kterou lze ručně upravit/škrtat.
        for cesta, klic in ((OUTPUT_FILE, "znamiAuto"),
                            (_AUTO_SOUBOR, "jmena")):
            try:
                with open(cesta, encoding="utf-8") as f:
                    _AUTO_CACHE.update(json.load(f).get(klic, {}))
            except Exception:
                pass
    return _AUTO_CACHE


def _auto_uloz():
    try:
        with open(_AUTO_SOUBOR, "w", encoding="utf-8") as f:
            json.dump({"jmena": _auto_cache()}, f,
                      ensure_ascii=False, indent=1, sort_keys=True)
    except Exception:
        pass


def _auto_znama_z_cache(band: str) -> bool:
    zaznam = _auto_cache().get(_normalizuj_text(_auto_jadro(band)))
    return bool(zaznam and zaznam.get("znamy"))


def _auto_kandidati(zaklad: str):
    nalezene = []
    for titul in (zaklad, zaklad + " (band)",
                  zaklad + " (musician)", zaklad + " (singer)"):
        time.sleep(0.3)
        r = requests.get(
            "https://en.wikipedia.org/w/api.php",
            params={"action": "query", "format": "json",
                    "titles": titul, "prop": "langlinks|pageprops",
                    "lllimit": "500", "redirects": "1"},
            headers=_AUTO_UA, timeout=10)
        r.raise_for_status()
        for s in r.json()["query"]["pages"].values():
            if "missing" in s:
                continue
            nazev = _normalizuj_text(
                re.sub(r"\s*\([^)]*\)\s*$", "", s["title"]))
            if nazev == _normalizuj_text(zaklad) and \
                    s["title"] not in [n["title"] for n in nalezene]:
                nalezene.append(s)
    return nalezene


def _auto_posud(clanek):
    jazyku = len(clanek.get("langlinks", [])) + 1
    qid = clanek.get("pageprops", {}).get("wikibase_item")
    if not qid:
        return False, "bez wikidat"
    time.sleep(0.3)
    r = requests.get(
        "https://www.wikidata.org/w/api.php",
        params={"action": "wbgetentities", "format": "json",
                "ids": qid, "props": "claims|sitelinks"},
        headers=_AUTO_UA, timeout=10)
    r.raise_for_status()
    ent = r.json()["entities"][qid]
    claims = ent.get("claims", {})
    sitelinku = len(ent.get("sitelinks", {}))
    if jazyku < 20 and sitelinku < 25:
        return False, f"malo jazyku {jazyku}/{sitelinku}"
    zanr_id = [c["mainsnak"]["datavalue"]["value"]["id"]
               for c in claims.get("P136", [])
               if c["mainsnak"].get("datavalue")]
    if not zanr_id:
        return False, "bez zanru (neni hudebnik?)"
    time.sleep(0.3)
    r = requests.get(
        "https://www.wikidata.org/w/api.php",
        params={"action": "wbgetentities", "format": "json",
                "ids": "|".join(zanr_id), "props": "labels",
                "languages": "en"},
        headers=_AUTO_UA, timeout=10)
    r.raise_for_status()
    zanry = [e.get("labels", {}).get("en", {}).get("value", "")
             for e in r.json()["entities"].values()]
    jazz = sum(1 for z in zanry
               if any(j in z.lower() for j in _AUTO_JAZZ))
    if jazz * 2 >= len(zanry):
        return False, f"prevazne jazz {zanry}"
    if "P1902" in claims:
        return True, f"ok jazyku={jazyku} zanry={zanry} spotify"
    dnes = date.today()
    konec = dnes.replace(day=1) - timedelta(days=1)
    zacatek = konec.replace(day=1)
    titul = clanek["title"].replace(" ", "_")
    time.sleep(0.3)
    r = requests.get(
        "https://wikimedia.org/api/rest_v1/metrics/pageviews/"
        f"per-article/en.wikipedia/all-access/user/{titul}"
        f"/monthly/{zacatek:%Y%m%d}00/{konec:%Y%m%d}00",
        headers=_AUTO_UA, timeout=10)
    if r.status_code != 200:
        return False, "bez druheho signalu"
    views = sum(i["views"] for i in r.json().get("items", []))
    if views >= 5000:
        return True, f"ok jazyku={jazyku} views={views} zanry={zanry}"
    return False, f"malo views {views}"


def _auto_over(band: str) -> bool:
    """Ověří neznámé jméno a výsledek uloží do cache.
    True jen pro světovou hvězdu podle pravidel výše."""
    global _AUTO_POCET
    if os.environ.get("GIGRADAR_AUTO") == "0":
        return False
    jadro = _auto_jadro(band)
    klic = _normalizuj_text(jadro)
    if len(jadro) < 3 or klic in _AUTO_SIT_SELHALA:
        return False
    if any(m in klic for m in ("tribute", "revival", "relived",
                               "one vision of")):
        return False
    zaznam = _auto_cache().get(klic)
    if zaznam is not None:
        return bool(zaznam.get("znamy"))
    if _AUTO_POCET >= _AUTO_LIMIT:
        return False
    _AUTO_POCET += 1
    try:
        kandidati = _auto_kandidati(jadro)
        if not kandidati:
            znamy, duvod = False, "clanek nenalezen"
        else:
            znamy, duvod = False, ""
            duvody = []
            for clanek in kandidati:
                znamy, duvod = _auto_posud(clanek)
                if znamy:
                    duvod = f"{clanek['title']}: {duvod}"
                    break
                duvody.append(f"{clanek['title']}: {duvod}")
            else:
                duvod = "; ".join(duvody)
    except Exception:
        # Síť/Wikipedia neodpověděla: nic se nepřidá ani
        # neuloží, zkusí se to příští běh.
        _AUTO_SIT_SELHALA.add(klic)
        return False
    _auto_cache()[klic] = {
        "jmeno": jadro, "znamy": znamy, "duvod": duvod,
        "datum": date.today().isoformat()}
    _auto_uloz()
    return znamy


def _sal_obsahuje(venue: str, saly) -> bool:
    v = _normalizuj_text(venue)
    pismeno = r"[a-z0-9]"
    return any(
        re.search(rf"(?<!{pismeno}){re.escape(_normalizuj_text(sal))}"
                  rf"(?!{pismeno})", v)
        for sal in saly)


def je_velka_hala(venue: str) -> bool:
    # Wiener Stadthalle: Halle D je hlavní velká hala,
    # menší Halle B/E/F jsou střední sály, i když nesou
    # jméno Stadthalle (opraveno 19. 12. 2026).
    v_norm = _normalizuj_text(venue)
    if re.search(r"(?<![a-z])halle [bef](?![a-z])", v_norm):
        return False
    # Kleine Olympiahalle München je střední sál (~3600),
    # ne velká Olympiahalle.
    if "kleine olympiahalle" in v_norm:
        return False
    # TIPOSBET Aréna Nitra je střední (~3600), velká je
    # TIPOSBET ARENA Košice. Zimné štadióny Prešov a Trnava
    # jsou střední, i když obecné „zimný štadión“ je velká hala.
    if "tiposbet" in v_norm and "nitra" in v_norm:
        return False
    if "zimny stadion" in v_norm and any(
            m in v_norm for m in ("presov", "trnava")):
        return False
    # Klub 007 Strahov je malý klub na Strahově, ne velký
    # strahovský stadion – odznak světové hvězdy / velké haly
    # tam nepatří (Jean, 18. 12. 2026).
    if "007" in _normalizuj_text(venue):
        return False
    return _sal_obsahuje(venue, VELKE_HALY)


def je_stredni_sal(venue: str) -> bool:
    return _sal_obsahuje(venue, STREDNI_SALY)


def projde_filtrem(akce: dict) -> bool:
    """Střední přísnost (viz komentář u STREDNI_SALY): vždy
    mega/domácí/světová/oblíbená kapela a velká hala 5000+;
    střední sál jen pro známou kapelu; malý klub ven, ledaže
    jde o mega/domácí/světovou/oblíbenou kapelu. Známá kapela
    z oznámení bez uvedeného sálu projde."""
    band = akce.get("band", "")
    venue = akce.get("venue", "")
    if je_mega(band) or je_domaci_hvezda(band):
        return True
    if urci_uroven(band, venue) in ("star", "favorite"):
        return True
    if je_velka_hala(venue):
        return True
    if je_znama_kapela(band) and (je_stredni_sal(venue)
                                  or not (venue or "").strip()):
        return True
    # Automatika (v108): světová hvězda mimo ruční seznamy
    # projde i ve středním sále a malém klubu.
    if _auto_over(band):
        return True
    return False



# Obrázky, které se v GigRadaru nesmí ukázat. GoOut i Songkick
# u Manowar nabízejí starou fotku s Karlem Loganem, který už
# dávno není členem kapely a byl obviněn z pedofilie – taková
# fotka koncert propagovat nemá. Staré obrázky proto zůstávají
# blokované a Manowar místo nich dostane současnou fotku kapely
# (2025, Joey DeMaio, Eric Adams a Michael Angelo Batio –
# Karl Logan na ní není, ověřeno vizuálně 17. 12. 2026).
BLOKOVANE_PLAKATY = (
    "962905",  # GoOut: goout.net/i/096/962905-383.jpg (Karl Logan)
    "images.sk-static.com/images/media/profile_images/artists/539429",
)
# Kapely s náhradním plakátem místo obrázku ze zdroje
# (slug názvu -> náhradní obrázek, prázdný řetězec = žádný plakát).
PLAKAT_OVERRIDE = {
    "manowar": "https://cdn-p.smehost.net/sites/7f9737f2506941499994d771a29ad47a/wp-content/uploads/2025/10/Manowar-2025-600x600.jpg",
    # Ticketmaster u Bruna Marse dodává místo fotky plán
    # sedadel stadionu (Jean 18. 12. 2026). Náhradou je
    # plakát The Romantic Tour s Brunem Marsem; obrázek
    # ověřen vizuálně i s cizím refererem (200, JPEG).
    "bruno-mars": "https://thumb.wikimedia.org/wikipedia/en/thumb/0/01/Bruno_Mars_%E2%80%93_The_Romantic_Tour.jpg/500px-Bruno_Mars_%E2%80%93_The_Romantic_Tour.jpg",
}
def uprav_poster(band, poster):
    """Zablokuj nevhodný plakát / použij náhradu pro kapelu."""
    jadro = re.split(r"\s*\*\s*|\s+feat\.?\s+|\s+ft\.?\s+|\s*[:–-]\s+",
                     band or "", flags=re.IGNORECASE)[0]
    klic = slug(jadro)
    if klic in PLAKAT_OVERRIDE:
        return PLAKAT_OVERRIDE[klic]
    if poster and any(b in poster for b in BLOKOVANE_PLAKATY):
        return ""
    return poster or ""


def dopln_pole(akce: dict) -> dict:
    """Festival, úroveň kapely a souřadnice pro každou akci."""
    akce["isFestival"] = bool(akce.get("festival")) or je_festival(
        akce.get("band", ""), akce.get("title", ""), akce.get("venue", ""))
    akce["festivalProgramUrl"] = (
        festival_program_url(akce) if akce["isFestival"] else "")
    akce["tier"] = urci_uroven(akce.get("band", ""), akce.get("venue", ""))
    akce["isBigStar"] = akce["tier"] == "star"
    akce["isDomesticStar"] = je_domaci_hvezda(akce.get("band", ""))
    akce["isMega"] = je_mega(akce.get("band", ""))
    if je_jiri_korn(akce.get("band", "")):
        # I starý zachovaný záznam musí přijít o mega/star
        # označení po shodě příjmení s kapelou Korn.
        akce["isMega"] = False
        akce["isBigStar"] = False
        akce["tier"] = "other"
        akce["genre"] = "Pop"
    akce["city"] = normalizuj_mesto(akce.get("city", ""))
    if not akce.get("genre"):
        # Některé zdroje žánr nedodají (Songkick mimo mapování,
        # Ticketmaster web). Doplň jen známého interpreta,
        # u neznámých zůstane žánr neuveden – nehádat.
        akce["genre"] = odhadni_zanr(
            f"{akce.get('band', '')} {akce.get('title', '')}")
    akce["poster"] = uprav_poster(akce.get("band", ""),
                                   akce.get("poster", ""))
    # U festivalu vždy celé oficiální logo místo plakátu
    # ze zdroje (Jean 19. 12. 2026).
    logo = festival_logo(akce)
    if logo:
        akce["poster"] = logo
    akce["cancelled"] = bool(akce.get("cancelled") or
                             akce.get("status") == "cancelled")
    akce["postponed"] = bool(not akce["cancelled"] and
                             (akce.get("postponed") or
                              akce.get("status") == "postponed"))
    akce["status"] = ("cancelled" if akce["cancelled"] else
                      "postponed" if akce["postponed"] else "")
    akce["newDate"] = akce.get("newDate") or ""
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


def poster_z_detailu(url):
    """Plakát z og:image detailu akce (Ticketportal apod.).
    Když detail nejde přečíst (Ticketmaster vrací 401), vrátí ''."""
    if not url or not url.startswith("http"):
        return ""
    try:
        r = requests.get(url, headers=HEADERS, timeout=12)
        if r.status_code != 200:
            return ""
        soup = BeautifulSoup(r.text, "html.parser")
        og = (soup.find("meta", property="og:image")
              or soup.find("meta", attrs={"name": "twitter:image"}))
        if og and og.get("content"):
            return urljoin(url, og["content"].strip())
    except Exception:
        pass
    return ""


def _tokeny_nazvu(text):
    obecna = {"tour", "live", "concert", "koncert", "let", "roku",
              "roky", "anniversary", "vyroci", "the", "a", "an",
              "and", "feat", "ft", "support", "host", "hoste",
              "spolecne", "spolocne"}
    return {t for t in slug(text).split("-")
            if t and t not in obecna and not re.fullmatch(r"202\d", t)}


def podobny_nazev(a, b):
    """Podobný název akce pro deduplikaci: stejná kapela pod
    delším/jiným názvem turné, např. „Kryštof 35 let společně“
    vs „KRYŠTOF 35 SPOLEČNĚ“ (stejné datum i sál)."""
    ta, tb = _tokeny_nazvu(a), _tokeny_nazvu(b)
    if len(ta) < 2 or len(tb) < 2:
        return False
    spolecne = ta & tb
    if len(spolecne) < 2:
        return False
    return (ta <= tb or tb <= ta
            or len(spolecne) / len(ta | tb) >= 0.6)


def zaznam(band, title, venue, city, country, datum, genre,
           source, article_url, ticket_url, seller, poster,
           lat=None, lon=None, announced_at="", presale_start="",
           sale_start="", cancelled=False, postponed=False,
           new_date="", festival="", festival_program=""):
    return {
        "id": f"{slug(source, 12)}-{slug(band)}-{datum or 'bez-data'}",
        "band": band,
        "title": title,
        "venue": venue,
        "city": normalizuj_mesto(city),
        "country": country,
        "date": datum,
        "genre": genre,
        "sourceName": source,
        "articleUrl": article_url,
        "seller": seller,
        "ticketUrl": ticket_url,
        "url": ticket_url or article_url,
        "poster": uprav_poster(band, poster),
        "lat": lat,
        "lon": lon,
        # announcedAt: kdy zdroj koncert oznámil (když to víme),
        # presaleStart/saleStart: začátek předprodeje / prodeje.
        "announcedAt": announced_at,
        "presaleStart": presale_start,
        "saleStart": sale_start,
        # Zrušený/přesunutý koncert se nemaže, jen označí
        # (Jean 16. 12. 2026: přeškrtnutý + nápis ZRUŠENO).
        "cancelled": bool(cancelled),
        "postponed": bool(postponed),
        "status": ("cancelled" if cancelled else
                   "postponed" if postponed else ""),
        "newDate": new_date or "",
        # Název festivalu, když kapela hraje na festivalu –
        # karta pak vždy ukáže odznak 🎪 Festival (Jean 16. 12. 2026).
        "festival": festival or "",
        "isFestival": bool(festival),
        # Program celého festivalu pro tlačítko na kartě.
        "festivalProgramUrl": festival_program or "",
    }


def zkontroluj_rss(zdroj):
    resp = stahni(zdroj["rss"], timeout=15)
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
    resp = stahni(zdroj["web"], timeout=15)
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


def popis_z_detailu(url):
    """Text detailu akce (pro určení žánru), při chybě prázdný."""
    try:
        resp = stahni(url, timeout=15, pokusu=2)
        soup = BeautifulSoup(resp.text, "html.parser")
        main = soup.select_one("main") or soup
        return main.get_text(" ", strip=True)[:4000]
    except Exception:
        return ""


def zkontroluj_sono():
    """Sono Centrum Brno – sono.cz/program/ (stará sonocentrum.cz je 404)."""
    url = "https://www.sono.cz/program/"
    resp = stahni(url, timeout=20)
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
            datum, odhadni_zanr(band, popis=popis_z_detailu(article)),
            "Sono Centrum",
            article, ticket, "Sono Centrum", poster))
    print(f"[Sono Centrum]: {len(vysledky)} budoucích koncertů.")
    return vysledky


def zkontroluj_forum_karlin():
    """Forum Karlín Praha – forumkarlin.cz/program/."""
    url = "https://www.forumkarlin.cz/program/"
    resp = stahni(url, timeout=20)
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
            datum, odhadni_zanr(band, popis=popis_z_detailu(article)),
            "Forum Karlín",
            article, article, "Forum Karlín", poster))
    print(f"[Forum Karlín]: {len(vysledky)} budoucích koncertů.")
    return vysledky


def zkontroluj_t_arena():
    """T ARENA Brno – t-arena.cz/cs/program/hudba.

    Nová brněnská aréna na Výstavišti, kapacita až 12 500 na stání,
    takže je v seznamu velkých hal (VELKE_HALY) a její koncerty
    dostanou označení světové hvězdy / velké haly. Program jde
    číst přímo z webu: karty akcí s datem, názvem a obrázkem,
    detail má popis a odkaz na prodejce.
    """
    url = "https://www.t-arena.cz/cs/program/hudba"
    resp = stahni(url, timeout=20)
    soup = BeautifulSoup(resp.text, "html.parser")
    vysledky, videno = [], set()
    for a in soup.find_all("a", href=True):
        href = urljoin(url, a["href"].strip())
        if "/cs/program/" not in href or href in videno:
            continue
        casti = [c.strip() for c in a.stripped_strings if c.strip()]
        # Karta akce: ["#Hudba", "8. 1. 2027 19:00", "NÁZEV", "Detail akce"]
        datum = ""
        band = ""
        for i, cast in enumerate(casti):
            datum = parsuj_datum(cast)
            if datum and i + 1 < len(casti):
                band = casti[i + 1]
                break
        if not datum or not band or band.lower() == "detail akce":
            continue
        videno.add(href)
        # Vážná hudba, muzikály a country sem nepatří (stejná
        # pravidla jako jinde), i když jsou v kategorii Hudba.
        if je_vyrazeny(band) or any(k in band.lower() for k in [
                "philharmonic", "mamma mia", "děti ráje",
                "stodola michala", "carreras", "domingo",
                "lord of the rings", "muzikál"]):
            continue
        img = a.find("img")
        poster = ""
        if img and (img.get("src") or img.get("data-src")):
            poster = urljoin(url, img.get("src") or img.get("data-src"))
        vysledky.append(zaznam(
            cisti_kapelu(band), band[:160], "T ARENA", "Brno", "CZ",
            datum, odhadni_zanr(band, popis=popis_z_detailu(href)),
            "T ARENA",
            href, href, "T ARENA", poster))
    print(f"[T ARENA]: {len(vysledky)} budoucích koncertů.")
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
        try:
            resp = stahni(adresa, timeout=20)
        except Exception as e:
            # Částečný výpadek: co už z města máme, si necháme;
            # chybějící zbytek podrží pojistka v main().
            print(f"  [Songkick {mesto} stránka {stranka} selhala]: {e}")
            break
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
                zruseno_tm = "cancel" in \
                    (ev.get("eventStatus") or "").lower()
                presunuto_tm = "postpon" in \
                    (ev.get("eventStatus") or "").lower()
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


LIVENATION_ZEME = [("PL", "https://www.livenation.pl/en"),
                   ("CZ", "https://www.livenation.cz/en")]
MESICE_EN = {m: i + 1 for i, m in enumerate(
    ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
     "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"])}


def zkontroluj_livenation():
    """Záložní zdroj velkých koncertů PL/CZ: karty na homepage
    Live Nation + detail (datum, sál, město v textu stránky).
    Když Songkick z GitHubu blokuje, tohle drží aspoň velké hvězdy.
    DE/AT homepage karty v HTML nemá (JS), SK doména neexistuje –
    pro ně zůstává Songkick + zachování starých dat."""
    vysledky = []
    for stat, home in LIVENATION_ZEME:
        try:
            resp = stahni(home, timeout=20)
        except Exception as e:
            print(f"[Live Nation {stat} selhalo]: {e}")
            continue
        soup = BeautifulSoup(resp.text, "html.parser")
        odkazy = []
        for a in soup.find_all("a", href=True):
            href = urljoin(home, a["href"])
            if "-tickets-edp" in href and href not in odkazy:
                odkazy.append(href)
        for odkaz in odkazy[:20]:
            try:
                detail = stahni(odkaz, timeout=15, pokusu=2)
            except Exception:
                continue
            text = BeautifulSoup(detail.text, "html.parser").get_text(
                " ", strip=True)
            m = re.search(
                r"(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun), (\d{1,2}) "
                r"(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) (202\d) "
                r"([^,]{2,60}), ([^,]{2,40}) Tickets", text)
            if not m:
                continue
            datum = (f"{m.group(3)}-{MESICE_EN[m.group(2)]:02d}-"
                     f"{int(m.group(1)):02d}")
            if datum < TODAY.isoformat():
                continue
            sal, mesto = m.group(4).strip(), m.group(5).strip()
            mesto = MESTA_EN_CZ.get(mesto.lower(), mesto)
            titulek = text.split(" Tickets – ")[0]
            kapela = re.split(r" - |, ", titulek)[0].strip()
            if not kapela or je_vyrazeny(f"{kapela} {sal}"):
                continue
            img = BeautifulSoup(detail.text, "html.parser").find(
                "meta", property="og:image")
            vysledky.append(zaznam(
                kapela[:80], titulek[:160], sal, mesto, stat, datum,
                odhadni_zanr(f"{kapela} {titulek}"), "Live Nation",
                odkaz, odkaz, "Live Nation",
                img.get("content", "") if img else ""))
            time.sleep(0.2)
        print(f"[Live Nation {stat}]: "
              f"{sum(1 for v in vysledky if v['country'] == stat)} koncertů.")
    return vysledky


# --- O2 arena + O2 universum Praha -----------------------------------
# Program na o2arena.cz/events/ je čitelný bez JS (ověřeno
# 13. 12. 2026): karty .event_preview s datem, názvem, perexem
# a obrázkem, zvlášť sekce O2 arena a O2 universum. Detail akce
# má přímý odkaz „Koupit vstupenku“ na Ticketportal/Ticketmaster.
# Bez tohohle zdroje chyběl např. Sabaton 2. 5. 2027 v O2 areně
# (na Live Nation CZ nebyl a Songkick Praha ho měl až na 5. stránce).
O2_VYRADIT = [
    "hc sparta", "oktagon", "fmx gladiator", "prohlídkové okruhy",
    "florbal", "global champions", "štětán kozub", "štěpán kozub",
    "šlágr", "český mejdan", "radio kiss", "festival chutí",
    "gastro fest", "comic-con", "tiki taka", "circus", "cirkus",
    "jeff dunham", "ledňáček", "nova festival", "in concert",
    "harry potter", "lord of the rings", "legenda korra",
    "legend of korra", "hans zimmer", "thomas bergersen",
    "peter bence", "souboj klavírů", "4 tenoři", "il volo",
    "andrea bocelli", "andré rieu", "gregorian", "carmen",
    "nedvědi", "sám doma", "damichi", "dyk sou vánoce",
    "simona –", "simona -", "poletíme", "monika slaví",
]


def zkontroluj_o2():
    resp = stahni("https://www.o2arena.cz/events/", timeout=25)
    soup = BeautifulSoup(resp.text, "html.parser")
    vysledky = []
    sal = None
    for el in soup.find_all(["h2", "div"]):
        if el.name == "h2":
            nadpis = el.get_text(" ", strip=True).lower()
            if "program o 2 arena" in nadpis or "program o2 arena" in nadpis:
                sal = "O2 arena"
            elif "universum" in nadpis:
                sal = "O2 universum"
            elif sal and "novinky" in nadpis:
                sal = None
            continue
        if not sal or "event_preview" not in (el.get("class") or []):
            continue
        odkaz_el = el.select_one("h3 a")
        cas_el = el.select_one(".time")
        if not odkaz_el or not cas_el:
            continue
        titulek = odkaz_el.get_text(" ", strip=True)
        odkaz = urljoin("https://www.o2arena.cz/events/",
                        odkaz_el.get("href", ""))
        perex_el = el.select_one(".perex")
        perex = perex_el.get_text(" ", strip=True) if perex_el else ""
        # Vyřazení jen podle titulku, ne perexu: perex Sabatonu
        # zmiňuje The Legendary Orchestra a slovo „orchestr“ by
        # koncert vyřadilo jako vážnou hudbu.
        if je_vyrazeny(titulek) or any(
                w in titulek.lower() for w in O2_VYRADIT):
            continue
        poster = ""
        oko = el.select_one(".eye_catcher")
        if oko:
            m = re.search(r"url\(([^)]+)\)", oko.get("style", ""))
            if m:
                poster = m.group(1).strip("'\"")
        # Více termínů v jedné kartě (např. 14.5.2027 20:00 15.5.2027)
        data = []
        for d, mes, r in re.findall(r"(\d{1,2})\.(\d{1,2})\.(202\d)",
                                    cas_el.get_text(" ", strip=True)):
            try:
                datum = date(int(r), int(mes), int(d)).isoformat()
            except ValueError:
                continue
            if datum >= TODAY.isoformat() and datum not in data:
                data.append(datum)
        if not data:
            continue
        kapela = re.split(r"\s+[-–—]\s+|:\s+", titulek)[0].strip()
        kapela = re.sub(r"\s+202\d.*$", "", kapela).strip()
        if not kapela:
            continue
        # Přímý odkaz na prodejce z detailu akce, když jde stáhnout.
        ticket_url, seller = odkaz, "O2 arena"
        if REZIM == "fast":
            # Rychlý režim: detail každé akce nestahuj (58 requestů),
            # odkaz na program stačí, přímý prodejce doplní full běh.
            for datum in data:
                vysledky.append(zaznam(
                    kapela[:80], titulek[:160], sal, "Praha", "CZ", datum,
                    odhadni_zanr(f"{kapela} {titulek}", popis=perex),
                    "O2 arena", odkaz, ticket_url, seller, poster))
            continue
        try:
            detail = stahni(odkaz, timeout=12, pokusu=1)
            dsoup = BeautifulSoup(detail.text, "html.parser")
            for a in dsoup.find_all("a", href=True):
                href = a["href"].strip()
                if "koupit vstupenku" in a.get_text(" ", strip=True).lower():
                    for dom, label in TICKET_DOMAINS:
                        if dom in href.lower():
                            ticket_url, seller = href, label
                            break
                    if seller != "O2 arena":
                        break
        except Exception:
            pass
        for datum in data:
            vysledky.append(zaznam(
                kapela[:80], titulek[:160], sal, "Praha", "CZ", datum,
                odhadni_zanr(f"{kapela} {titulek}", popis=perex),
                "O2 arena", odkaz, ticket_url, seller, poster))
        time.sleep(0.15)
    print(f"[O2 arena + universum]: {len(vysledky)} koncertů.")
    return vysledky


# --- Ticketportal: tiskové zprávy (čerstvá oznámení) -----------------
# ticketportal.cz/Articles/9 je čitelný bez JS (ověřeno 13. 12. 2026):
# každá zpráva má nadpis, datum vydání, text a odkaz na akci.
# Právě tady se oznámení objeví při spuštění předprodeje/prodeje,
# takže je to pro čerstvost cennější než výpis podle data koncertu.
TICKETPORTAL_VYRADIT = O2_VYRADIT + [
    "oktagon", "veřejné prohlášení", "prohlášení k", "slavia",
    "permanentek", "nova festival", "cirkus", "cirque",
]


def _datum_koncertu_z_oznameni(text, vydano):
    """Datum koncertu z textu oznámení. Nejbližší budoucí datum by
    často bylo datum předprodeje (za pár dní), ne koncertu – proto
    ber nejbližší datum aspoň 21 dní po vydání zprávy; když takové
    není, nejbližší budoucí."""
    kandidati = []
    for d, m, r in re.findall(r"(\d{1,2})\.\s*(\d{1,2})\.\s*(202\d)", text or ""):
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
    budouci = sorted({d for d in kandidati if d >= TODAY})
    if not budouci:
        return ""
    if vydano:
        daleko = [d for d in budouci if (d - vydano).days >= 21]
        if daleko:
            return daleko[0].isoformat()
    return budouci[0].isoformat()


def zkontroluj_ticketportal():
    resp = stahni("https://www.ticketportal.cz/Articles/9?count=30",
                  timeout=20)
    soup = BeautifulSoup(resp.text, "html.parser")
    vysledky = []
    for telo in soup.select(".timeline-body"):
        nadpis_el = telo.find("h1")
        if not nadpis_el:
            continue
        titulek = nadpis_el.get_text(" ", strip=True)
        text = telo.get_text(" ", strip=True)
        m = re.search(r"(\d{1,2})\.(\d{1,2})\.(202\d),\s*\d{1,2}:\d{2}", text)
        vydano = None
        if m:
            try:
                vydano = date(int(m.group(3)), int(m.group(2)),
                              int(m.group(1)))
            except ValueError:
                vydano = None
        # Jen čerstvé zprávy; staré oznámení už novinka není.
        if vydano and (TODAY - vydano).days > 365:
            continue
        # "hostem The Legendary Orchestra" u Sabatonu nesmí vyřadit
        # metalový koncert jako vážnou hudbu.
        titulek_bez_hostu = re.sub(r"hostem.*$", "", titulek,
                                   flags=re.IGNORECASE)
        if je_vyrazeny(titulek_bez_hostu) or any(
                w in titulek.lower() for w in TICKETPORTAL_VYRADIT):
            continue
        odkaz_akce = ""
        odkaz_clanku = ""
        for a in telo.find_all("a", href=True):
            href = urljoin("https://www.ticketportal.cz/", a["href"])
            if "/event/" in href and not odkaz_akce:
                odkaz_akce = href
            if re.search(r"/Article/\d+", href):
                odkaz_clanku = href
        if not odkaz_akce and not je_budouci_koncert(titulek, text):
            continue
        datum = _datum_koncertu_z_oznameni(text, vydano)
        if not datum:
            continue
        # Sál přednostně z nadpisu (v textu se zmiňují i jiné sály
        # z turné a urci_misto by vybralo špatný).
        sal, mesto, stat = "", "Praha", "CZ"
        tit_low = titulek.lower()
        if "o2 univers" in tit_low:
            sal = "O2 universum"
        elif "o2 aren" in tit_low or "o2 arena" in tit_low:
            sal = "O2 arena"
        else:
            sal, mesto, stat, _url = urci_misto(titulek)
            if not sal:
                sal2, mesto2, stat2, _u2 = urci_misto(text)
                # Z textu ber jen velký sál, ne zmínku o jiném městě.
                if sal2 in ("O2 arena", "O2 universum", "T ARENA"):
                    sal, mesto, stat = sal2, mesto2, stat2
        kapela = cisti_kapelu(titulek)
        if not kapela:
            continue
        img = telo.find("img")
        poster = ""
        if img:
            poster = img.get("data-src") or img.get("src") or ""
            poster = urljoin("https://www.ticketportal.cz/", poster)
        if not poster and odkaz_akce:
            poster = poster_z_detailu(odkaz_akce)
        vysledky.append(zaznam(
            kapela[:80], titulek[:160], sal or "Ticketportal", mesto,
            stat, datum, odhadni_zanr(f"{kapela} {titulek}", popis=text),
            "Ticketportal", odkaz_clanku or odkaz_akce,
            odkaz_akce or odkaz_clanku, "Ticketportal.cz", poster,
            announced_at=vydano.isoformat() if vydano else ""))
    print(f"[Ticketportal tiskové zprávy]: {len(vysledky)} oznámení.")
    return vysledky


# --- Ticketportal SK: homepage + články, detaily akcí -------------
# Ověřeno 16. 12. 2026: ticketportal.sk čte bez JS (200), detaily
# akcí mají termíny (itemprop startDate), sál, město i og:image.
# Predpredaj.sk a Ticketmaster.sk z této sítě nešly načíst
# (proxy/remote closed), Live Nation SK doména neexistuje a
# GoOut feeder zná pro SK jen Bratislavu (9 akcí, po filtru 2).
# Proto se čtou odkazy na akce z homepage a článků a detail se
# stahuje jen pro známá jména / festivaly, ať běh netrvá dlouho.
SK_MESTA = [
    "Banská Bystrica", "Bratislava", "Košice", "Žilina", "Nitra",
    "Trnava", "Prešov", "Trenčín", "Martin", "Poprad", "Zvolen",
    "Detva", "Vinné", "Východná", "Piešťany", "Prievidza",
    "Nové Zámky", "Michalovce", "Spišská Nová Ves", "Komárno",
    "Levice", "Bardejov", "Liptovský Mikuláš", "Lučenec",
    "Ružomberok", "Partizánske", "Šaľa", "Dunajská Streda",
    "Pezinok", "Trebišov", "Bánovce nad Bebravou", "Dubnica",
    "Čadca", "Rimavská Sobota", "Hlohovec", "Brezno", "Senica",
    "Nová Dubnica", "Púchov", "Malacky", "Humenné", "Snina",
]
SK_VYRADIT = TICKETPORTAL_VYRADIT + [
    "slovan", "oktagon", "balet", "muzikal", "muzikál", "divadlo",
    "rozpravk", "rozprávk", "detske", "detské", "vianoce kandr",
    "banksy", "ladova sou", "ľadová šou", "disney hits",
    "oscarova noc", "filmova hudba", "filmová hudba",
]


def _sk_znama_akce(text):
    t = (text or "").lower()
    if any(w in t for w in SK_VYRADIT) or je_vyrazeny(text):
        return False
    kapela = cisti_kapelu(text)
    return bool(odhadni_zanr(text) or je_mega(kapela)
                or je_domaci_hvezda(kapela)
                or urci_uroven(kapela, "") == "star"
                or je_znama_kapela(kapela)
                or "festival" in t)


def zkontroluj_ticketportal_sk():
    odkazy = []
    for url in ("https://www.ticketportal.sk/",
                "https://www.ticketportal.sk/Articles/1?count=60"):
        try:
            resp = stahni(url, timeout=20, pokusu=2)
        except Exception as e:
            print(f"[Ticketportal SK {url} selhalo]: {e}")
            continue
        soup = BeautifulSoup(resp.text, "html.parser")
        for a in soup.select('a[href*="/event/"]'):
            href = urljoin(url, a["href"]).split("?")[0]
            slug_akce = href.rstrip("/").rsplit("/", 1)[-1]
            if href in odkazy or "darcekovy" in slug_akce.lower():
                continue
            if re.fullmatch(r"\d+", slug_akce):
                continue
            # Předfiltr podle slugu: detail stahuj jen pro známá
            # jména, jinak by se četly desítky sportů a divadel.
            if _sk_znama_akce(slug_akce.replace("-", " ")):
                odkazy.append(href)
    vysledky = []
    for odkaz in odkazy[:45]:
        try:
            resp = stahni(odkaz, timeout=15, pokusu=1)
        except Exception as e:
            print(f"[Ticketportal SK detail selhal]: {odkaz} {e}")
            continue
        soup = BeautifulSoup(resp.text, "html.parser")
        og_t = soup.find("meta", property="og:title")
        titulek = re.sub(r"\s+", " ",
                         (og_t.get("content") if og_t else "")).strip()
        if not titulek or not _sk_znama_akce(titulek):
            continue
        og_i = soup.find("meta", property="og:image")
        poster = urljoin(odkaz, og_i["content"].strip()) \
            if og_i and og_i.get("content") else ""
        kapela = cisti_kapelu(titulek)
        zanr = odhadni_zanr(f"{kapela} {titulek}")
        for d in soup.select('[itemprop="startDate"]'):
            datum = (d.get("content") or "")[:10]
            if not re.fullmatch(r"202\d-\d\d-\d\d", datum) \
                    or datum < TODAY.isoformat():
                continue
            # Kontejner termínu: text obsahuje název, sál, město
            # a tlačítko Kúpiť. Lez nahoru, dokud se neobjeví.
            text, uzel = "", d
            titulek_norm = re.sub(r"\s+", " ", titulek)
            for _ in range(8):
                uzel = uzel.parent
                if uzel is None:
                    break
                text = re.sub(r"\s+", " ",
                              uzel.get_text(" ", strip=True))
                if "Kúpiť" in text and titulek_norm in text:
                    break
            sal, mesto = "", "Bratislava"
            if titulek_norm in text:
                zbytek = text.split(titulek_norm, 1)[1]
                zbytek = zbytek.replace("Kúpiť", "").strip(" -–—|")
                for kandidat in sorted(SK_MESTA, key=len, reverse=True):
                    if zbytek.lower().endswith(kandidat.lower()):
                        mesto = kandidat
                        sal = zbytek[:len(zbytek) - len(kandidat)]
                        sal = sal.strip(" -–—,")
                        break
                if not sal:
                    sal = zbytek
            vysledky.append(zaznam(
                kapela[:80], titulek[:160], sal or "Ticketportal SK",
                mesto, "SK", datum, zanr, "Ticketportal SK",
                odkaz, odkaz, "Ticketportal.sk", poster))
        time.sleep(0.1)
    print(f"[Ticketportal SK]: {len(vysledky)} koncertů "
          f"z {len(odkazy[:45])} detailů.")
    return vysledky




# --- Predpredaj.sk (Slovensko, Jean 21. 12. 2026) ------------------
# Slovenský prodejce vstupenek; odkazy na akce mají tvar
# /sk/listky/<slug>-RRRR-MM-DD/. Detail čteme jen pro známá
# jména (předfiltr podle slugu jako u Ticketportal SK).
def zkontroluj_predpredaj():
    odkazy = {}
    for url in ("https://predpredaj.zoznam.sk/",
                "https://predpredaj.zoznam.sk/sk/"):
        try:
            resp = stahni(url, timeout=20, pokusu=2)
        except Exception as e:
            print(f"[Predpredaj.sk {url} selhalo]: {e}")
            continue
        soup = BeautifulSoup(resp.text, "html.parser")
        for a in soup.find_all("a", href=True):
            href = urljoin(url, a["href"]).split("?")[0]
            m = re.search(r"/(?:sk/listky|en/tickets)/(.+?)-"
                          r"(202\d-\d\d-\d\d)/?$", href)
            if not m or href in odkazy:
                continue
            datum = m.group(2)
            if datum < TODAY.isoformat():
                continue
            slug_akce = m.group(1).replace("-", " ")
            text_odkazu = a.get_text(" ", strip=True)
            if _sk_znama_akce(slug_akce) or _sk_znama_akce(text_odkazu):
                odkazy[href] = datum
    vysledky = []
    for odkaz, datum in list(odkazy.items())[:45]:
        titulek, poster, text = "", "", ""
        try:
            resp = stahni(odkaz, timeout=15, pokusu=1)
            soup = BeautifulSoup(resp.text, "html.parser")
            og_t = soup.find("meta", property="og:title")
            titulek = re.sub(r"\s+", " ",
                             (og_t.get("content") if og_t else "")
                             ).strip()
            og_i = soup.find("meta", property="og:image")
            poster = urljoin(odkaz, og_i["content"].strip()) \
                if og_i and og_i.get("content") else ""
            text = soup.get_text(" ", strip=True)
        except Exception as e:
            print(f"[Predpredaj.sk detail selhal]: {odkaz} {e}")
        if not titulek:
            # Bez detailu aspoň jméno ze slugu odkazu.
            slug_akce = re.search(r"/(?:sk/listky|en/tickets)/(.+?)-202",
                                  odkaz).group(1)
            titulek = slug_akce.replace("-", " ").title()
        if not _sk_znama_akce(titulek):
            continue
        kapela = cisti_kapelu(titulek)
        zanr = odhadni_zanr(f"{kapela} {titulek}")
        mesto, sal = "Bratislava", "Predpredaj.sk"
        hledany = _normalizuj_text(f"{titulek} {text[:3000]}")
        for kandidat in sorted(SK_MESTA, key=len, reverse=True):
            if _normalizuj_text(kandidat) in hledany:
                mesto = kandidat
                break
        vysledky.append(zaznam(
            kapela[:80], titulek[:160], sal, mesto, "SK", datum,
            zanr, "Predpredaj.sk", odkaz, odkaz, "Predpredaj.sk",
            poster))
        time.sleep(0.1)
    print(f"[Predpredaj.sk]: {len(vysledky)} koncertů "
          f"z {len(list(odkazy)[:45])} detailů.")
    return vysledky


# --- GOPASS Arena Bratislava (Slovensko, Jean 28. 12. 2026) --------
# Kontrola 28. 12. 2026: Skillet 15. 7. 2027 a Desmod 30 rokov
# 10. 12. 2027 v GigRadaru chyběly, i když kapely i hala
# v seznamech jsou. Ticketportal SK čteme jen z homepage
# a článků a tam tyhle akce nejsou; prodej běží přes vlastní
# e-shop arény. Její výpis /events je čitelný bez JS: karty
# div.event-item s třídou music, slovenským datem a plakátem.
def _kapela_z_titulku(titulek):
    """Jméno kapely z titulku akce; „SKILLET — After the Storm
    Tour“ -> „Skillet“, celá velká písmena srovná na běžný tvar."""
    t = re.sub(r"\s+", " ", (titulek or "")).strip()
    casti = re.split(r"\s+[—–-]\s+", t, maxsplit=1)
    if len(casti) == 2 and (je_znama_kapela(casti[0])
                            or je_mega(casti[0])):
        t = casti[0]
    t = cisti_kapelu(t)
    if t.isupper():
        t = t.title()
    return t


def zkontroluj_gopass_arena():
    resp = stahni("https://www.gopassarena.sk/events", timeout=20)
    soup = BeautifulSoup(resp.text, "html.parser")
    vysledky = []
    for karta in soup.select("div.event-item"):
        if "music" not in (karta.get("class") or []):
            continue
        nadpis_el = karta.select_one(".event-card-title")
        odkaz_el = karta.find("a", href=True)
        if not nadpis_el or not odkaz_el:
            continue
        titulek = nadpis_el.get_text(" ", strip=True)
        if je_vyrazeny(titulek):
            continue
        datum = parsuj_datum(karta.get_text(" ", strip=True))
        if not datum:
            continue
        kapela = _kapela_z_titulku(titulek)
        if not kapela:
            continue
        poster = ""
        img_div = karta.select_one(".event-card-img")
        if img_div:
            m = re.search(r"url\(['\"]?([^'\")]+)",
                          img_div.get("style") or "")
            if m:
                poster = m.group(1)
        odkaz = urljoin("https://www.gopassarena.sk/",
                        odkaz_el["href"])
        vysledky.append(zaznam(
            kapela[:80], titulek[:160], "GOPASS Arena",
            "Bratislava", "SK", datum,
            odhadni_zanr(f"{kapela} {titulek}"),
            "GOPASS Arena", odkaz, odkaz, "GOPASS Arena", poster))
    print(f"[GOPASS Arena]: {len(vysledky)} koncertů.")
    return vysledky


# --- Wiener Stadthalle (Rakousko, Jean 28. 12. 2026) ----------------
# Kontrola 28. 12. 2026: vídeňské termíny Scorpions + Europe
# 15. 6. 2027, Trivium + In Flames 21. 4. 2027 a Powerwolf
# 13. 11. 2027 chyběly (Praha/Krakov v datech byly). Prodej
# je přes oeticket = Eventim, který číst nejde, ale samotná
# hala má čitelný výpis všech akcí na jedné stránce:
# li.event-item s názvem, datem, sálem a plakátem. Vstupenky
# v HTML odkaz nemají (widget), odkazuje se na detail haly.
def zkontroluj_wiener_stadthalle():
    resp = stahni("https://www.stadthalle.com/en/events/all-events",
                  timeout=20)
    soup = BeautifulSoup(resp.text, "html.parser")
    vysledky = []
    for polozka in soup.select("li.event-item"):
        nadpis_el = polozka.select_one("h3.title")
        datum_el = polozka.select_one("p.date")
        odkaz_el = polozka.find(
            "a", href=re.compile(r"/events/all-events/\d+/"))
        if not nadpis_el or not datum_el or not odkaz_el:
            continue
        titulek = re.sub(r"\s+", " ",
                         nadpis_el.get_text(" ", strip=True))
        titulek = re.sub(r"^Detailinfos zu\s+", "", titulek)
        if je_vyrazeny(titulek):
            continue
        # Rozsah dat (výstavy apod.) ber jen první den.
        datum = parsuj_datum(datum_el.get_text(" ", strip=True))
        if not datum:
            continue
        kapela = _kapela_z_titulku(titulek)
        if not kapela:
            continue
        # Jen známá jména: v hale hraje i kabaret, sport a show,
        # které do GigRadaru nepatří (filtr by je stejně pustil
        # přes velkou halu, proto předfiltr tady). Tribute
        # a filmové/classical show ven, i když nesou slavné jméno.
        if any(m in titulek.lower() for m in (
                "one vision of", "the music of", "meets amadeus",
                "abba gold", "classical", "in concert",
                "tribute")):
            continue
        if not (je_znama_kapela(kapela) or je_mega(kapela)):
            continue
        sal_el = polozka.select_one("p.location")
        sal = sal_el.get_text(" ", strip=True) if sal_el else ""
        venue = "Wiener Stadthalle" + (f", {sal}" if sal else "")
        img = polozka.find("img")
        poster = urljoin("https://www.stadthalle.com/",
                         img["src"]) if img and img.get("src") else ""
        odkaz = urljoin("https://www.stadthalle.com/",
                        odkaz_el["href"])
        vysledky.append(zaznam(
            kapela[:80], titulek[:160], venue, "Vídeň", "AT",
            datum, odhadni_zanr(f"{kapela} {titulek}"),
            "Wiener Stadthalle", odkaz, odkaz,
            "Wiener Stadthalle", poster))
    print(f"[Wiener Stadthalle]: {len(vysledky)} koncertů.")
    return vysledky


# --- eBilet.pl (Polsko, Jean 28. 12. 2026) ---------------------------
# Kontrola 28. 12. 2026: Wishbone Ash 8.–12. 2. 2027 a
# Thundermother 28. 3. 2027 Varšava chyběly; prodává je jen
# eBilet.pl. Kategorie rock/metal mají v HTML strukturovaná
# data (ld+json ItemList: název, první datum, město, plakát,
# odkaz na detail). Detail známé kapely čteme pro všechny
# termíny turné; když detail selže, zůstane aspoň záznam
# z výpisu. Z této sítě eBilet občas zavírá spojení (proxy),
# na GitHub Actions může jít – pojistka drží stará data.
EBILET_KATEGORIE = [
    ("Rock", "https://www.ebilet.pl/muzyka/rock"),
    ("Metal", "https://www.ebilet.pl/muzyka/metal"),
]


def _ebilet_terminy_z_detailu(odkaz):
    """[(datum, město, sál)] z detailu eBiletu, jinak []."""
    try:
        resp = stahni(odkaz, timeout=15, pokusu=1)
    except Exception as e:
        print(f"[eBilet.pl detail selhal]: {odkaz} {e}")
        return []
    soup = BeautifulSoup(resp.text, "html.parser")
    terminy = []

    def projdi(uzel):
        if isinstance(uzel, dict):
            typ = uzel.get("@type", "")
            if typ in ("Event", "MusicEvent") \
                    and uzel.get("startDate"):
                datum = str(uzel["startDate"])[:10]
                misto = uzel.get("location") or {}
                sal = misto.get("name", "") if isinstance(
                    misto, dict) else ""
                adresa = misto.get("address") or {} if isinstance(
                    misto, dict) else {}
                mesto = adresa.get("addressLocality", "") \
                    if isinstance(adresa, dict) else ""
                if re.fullmatch(r"202\d-\d\d-\d\d", datum) \
                        and datum >= TODAY.isoformat():
                    terminy.append((datum, mesto, sal))
            for hodnota in uzel.values():
                projdi(hodnota)
        elif isinstance(uzel, list):
            for hodnota in uzel:
                projdi(hodnota)

    for skript in soup.find_all("script",
                                type="application/ld+json"):
        try:
            projdi(json.loads(skript.get_text()))
        except (ValueError, TypeError):
            continue
    if not terminy:
        # Záloha: řádky „Město, Sál“ vedle data DD.MM.RRRR
        # v textu detailu.
        text = soup.get_text("\n", strip=True)
        for d, m, r in re.findall(
                r"(\d{1,2})\.(\d{1,2})\.(202\d)", text):
            try:
                datum = date(int(r), int(m), int(d)).isoformat()
            except ValueError:
                continue
            if datum >= TODAY.isoformat():
                terminy.append((datum, "", ""))
    # Bez duplicit, v pořadí data.
    return sorted(set(terminy))


def zkontroluj_ebilet():
    # Rychlý režim: první 3 stránky každé kategorie (čerstvé
    # a velké akce bývají vpředu), plný režim všechny stránky
    # podle odkazů na stránkování (nejvýš 12 na kategorii).
    max_stranek = 3 if REZIM == "fast" else 12
    akce = {}  # odkaz -> (titulek, datum, město, sál, poster, žánr)
    for zanr, zaklad in EBILET_KATEGORIE:
        stranka = 1
        while stranka <= max_stranek:
            url = zaklad if stranka == 1 \
                else f"{zaklad}?page={stranka}"
            try:
                resp = stahni(url, timeout=20, pokusu=2)
            except Exception as e:
                print(f"[eBilet.pl {url} selhalo]: {e}")
                break
            soup = BeautifulSoup(resp.text, "html.parser")
            nalezeno = 0
            for skript in soup.find_all(
                    "script", type="application/ld+json"):
                try:
                    data = json.loads(skript.get_text())
                except (ValueError, TypeError):
                    continue
                polozky = data.get("itemListElement", []) \
                    if isinstance(data, dict) else []
                for polozka in polozky:
                    item = polozka.get("item", polozka) \
                        if isinstance(polozka, dict) else {}
                    if not isinstance(item, dict):
                        continue
                    odkaz = item.get("url", "")
                    titulek = re.sub(
                        r"\s+", " ", item.get("name", "")).strip()
                    datum = str(item.get("startDate", ""))[:10]
                    if not odkaz or not titulek \
                            or not re.fullmatch(
                                r"202\d-\d\d-\d\d", datum) \
                            or datum < TODAY.isoformat():
                        continue
                    nalezeno += 1
                    if odkaz in akce:
                        continue
                    misto = item.get("location") or {}
                    sal = misto.get("name", "") if isinstance(
                        misto, dict) else ""
                    adresa = misto.get("address") or {} \
                        if isinstance(misto, dict) else {}
                    mesto = adresa.get("addressLocality", "") \
                        if isinstance(adresa, dict) else ""
                    obrazky = item.get("image") or []
                    poster = obrazky[0] if isinstance(
                        obrazky, list) and obrazky else ""
                    akce[odkaz] = (titulek, datum, mesto, sal,
                                   poster, zanr)
            # Další stránka jen když existuje odkaz na ni
            # a tahle něco přinesla.
            dalsi = soup.find(
                "a", href=re.compile(
                    rf"[?&]page={stranka + 1}\b"))
            if not nalezeno or not dalsi:
                break
            stranka += 1
            time.sleep(0.1)
    vysledky = []
    for odkaz, (titulek, datum, mesto, sal, poster,
                zanr) in akce.items():
        if je_vyrazeny(titulek) or any(
                m in titulek.lower() for m in (
                    "symfonicznie", "tribute", "revival")):
            continue
        kapela = _kapela_z_titulku(titulek)
        if not kapela:
            continue
        # Detail (všechny termíny turné) jen pro známá jména,
        # jinak by se četly stovky detailů.
        terminy = []
        if je_znama_kapela(kapela) or je_mega(kapela):
            terminy = _ebilet_terminy_z_detailu(odkaz)
            time.sleep(0.1)
        if not terminy:
            terminy = [(datum, mesto, sal)]
        for t_datum, t_mesto, t_sal in terminy:
            vysledky.append(zaznam(
                kapela[:80], titulek[:160],
                t_sal or sal or "eBilet.pl",
                t_mesto or mesto or "Polsko", "PL", t_datum,
                odhadni_zanr(f"{kapela} {titulek}",
                             vychozi=zanr),
                "eBilet.pl", odkaz, odkaz, "eBilet.pl", poster))
    print(f"[eBilet.pl]: {len(vysledky)} koncertů "
          f"z {len(akce)} akcí.")
    return vysledky


# --- Live Nation DE/AT: What's new (oznámení + spuštěné prodeje) -----
LIVENATION_WHATSNEW = [
    ("DE", "https://www.livenation.de/en/whatsnew"),
    ("AT", "https://www.livenation.at/en/whatsnew"),
]


def zkontroluj_livenation_whatsnew():
    """DE/AT homepage karty v HTML nemá, ale stránka What's new ano:
    odkazy na umělce (-tickets-adp…), jejichž stránka vypisuje termíny
    s datem, městem a sálem přímo v textu odkazu (ověřeno 13. 12. 2026).
    What's new = oznámení a právě spuštěné prodeje, tedy čerstvé."""
    vysledky = []
    for stat, url in LIVENATION_WHATSNEW:
        try:
            resp = stahni(url, timeout=20)
        except Exception as e:
            print(f"[Live Nation {stat} What's new selhalo]: {e}")
            continue
        soup = BeautifulSoup(resp.text, "html.parser")
        umelci = []
        for a in soup.find_all("a", href=True):
            href = urljoin(url, a["href"])
            if "-tickets-adp" in href and href not in [u for u, _ in umelci]:
                jmeno = re.sub(r"\s+(Tickets|INFOS|Tickets here.*)$", "",
                               a.get_text(" ", strip=True),
                               flags=re.IGNORECASE).strip()
                jmeno = re.split(r":\s+(?:Priority|Tickets|.*available)",
                                 jmeno)[0].strip()
                if jmeno and len(jmeno) > 1:
                    umelci.append((href, jmeno))
        for odkaz_umelce, kapela in umelci[:30]:
            if je_vyrazeny(kapela):
                continue
            try:
                detail = stahni(odkaz_umelce, timeout=15, pokusu=2)
            except Exception:
                continue
            dsoup = BeautifulSoup(detail.text, "html.parser")
            kategorie = ""
            mk = re.search(r"Category\s*:\s*([A-Za-z /&-]+)",
                           dsoup.get_text(" ", strip=True))
            if mk:
                kategorie = mk.group(1).strip()
            zanr = ""
            kat_low = kategorie.lower()
            if "metal" in kat_low:
                zanr = "Metal"
            elif "rock" in kat_low:
                zanr = "Rock"
            elif "hip" in kat_low or "rap" in kat_low:
                zanr = "Hip hop"
            elif "pop" in kat_low:
                zanr = "Pop"
            if not zanr:
                zanr = odhadni_zanr(kapela, popis=kategorie)
            if not zanr and kategorie and not any(
                    k in kategorie.lower() for k in
                    ("rock", "metal", "pop", "rap", "hip")):
                continue  # divadlo/komedie/klasika apod.
            img = dsoup.find("meta", property="og:image")
            poster = img.get("content", "") if img else ""
            for a in dsoup.find_all("a", href=True):
                href = urljoin(odkaz_umelce, a["href"])
                if "-tickets-edp" not in href:
                    continue
                # Země podle domény detailu; švýcarské termíny ven,
                # vídeňský termín z německé stránky je AT, ne DE.
                if "livenation.ch" in href:
                    continue
                stat_akce = ("AT" if "livenation.at" in href else
                             "DE" if "livenation.de" in href else stat)
                text = a.get_text(" ", strip=True)
                m = re.match(
                    r"(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) "
                    r"(\d{1,2}) (202\d) (.+?) Find Tickets$", text)
                if not m:
                    continue
                datum = (f"{m.group(3)}-{MESICE_EN[m.group(1)]:02d}-"
                         f"{int(m.group(2)):02d}")
                if datum < TODAY.isoformat():
                    continue
                zbytek = m.group(4).strip()
                # "Wien Ernst-Happel-Stadion Bon Jovi – Forever Tour Friday"
                casti = zbytek.split(" ", 1)
                mesto = MESTA_EN_CZ.get(casti[0].lower(), casti[0])
                sal = casti[1] if len(casti) > 1 else ""
                idx = sal.lower().find(kapela.lower().split(" ")[0])
                if idx > 0:
                    sal = sal[:idx].strip(" -–—")
                sal = re.sub(
                    r"\s+(Mon|Tue|Wed|Thu|Fri|Sat|Sun)(day)?(\s+New)?$",
                    "", sal).strip()
                vysledky.append(zaznam(
                    kapela[:80], f"{kapela} @ {sal or mesto}"[:160],
                    sal or mesto, mesto, stat_akce, datum, zanr,
                    "Live Nation", odkaz_umelce, href, "Live Nation",
                    poster))
            time.sleep(0.15)
        print(f"[Live Nation {stat} What's new]: "
              f"{sum(1 for v in vysledky if v['country'] == stat)} koncertů.")
    unikatni, videno = [], set()
    for v in vysledky:
        klic = (slug(v["band"]), v["date"], slug(v["city"]))
        if klic not in videno:
            videno.add(klic)
            unikatni.append(v)
    return unikatni


# --- Volitelné API zdroje (klíč v GitHub Secrets) --------------------
def zkontroluj_ticketmaster_api():
    """Ticketmaster Discovery API – klíč zdarma pro vývojáře
    (developer.ticketmaster.com), bez klíče zdroj mlčí. Umí filtrovat
    podle začátku prodeje (onsaleStartDateTime), takže chytá právě
    oznámené koncerty i s daty předprodejů. Země CZ/AT/DE/PL
    (SK Discovery API nenabízí)."""
    if not TICKETMASTER_API_KEY:
        print("[Ticketmaster API]: bez klíče (TICKETMASTER_API_KEY), "
              "přeskakuji.")
        return []
    vysledky = []
    od = (TODAY - timedelta(days=14)).isoformat() + "T00:00:00Z"
    for stat in ("CZ", "AT", "DE", "PL"):
        try:
            resp = stahni(
                "https://app.ticketmaster.com/discovery/v2/events.json"
                f"?apikey={TICKETMASTER_API_KEY}&countryCode={stat}"
                "&classificationName=music&size=200"
                "&sort=eventDate,date.asc"
                f"&onsaleStartDateTime={od}", timeout=20)
            data = resp.json()
        except Exception as e:
            print(f"[Ticketmaster API {stat} selhalo]: {e}")
            continue
        for ev in (data.get("_embedded") or {}).get("events", []):
            datum = ((ev.get("dates") or {}).get("start") or {}).get(
                "localDate", "")
            if not datum or datum < TODAY.isoformat():
                continue
            if ((ev.get("dates") or {}).get("status") or {}).get(
                    "code") in ("cancelled", "canceled"):
                continue
            emb = ev.get("_embedded") or {}
            saly = emb.get("venues") or [{}]
            sal = (saly[0].get("name") or "").strip()
            mesto = ((saly[0].get("city") or {}).get("name") or "").strip()
            mesto = MESTA_EN_CZ.get(mesto.lower(), mesto)
            atrakce = emb.get("attractions") or []
            kapela = (atrakce[0].get("name") if atrakce
                      else ev.get("name", "")).strip()
            if not kapela or je_vyrazeny(f"{kapela} {sal}"):
                continue
            zanr = ""
            for kl in ev.get("classifications") or []:
                g = ((kl.get("genre") or {}).get("name") or "").lower()
                sg = ((kl.get("subGenre") or {}).get("name") or "").lower()
                if "metal" in g or "metal" in sg:
                    zanr = "Metal"
                elif "rock" in g or "rock" in sg:
                    zanr = "Rock"
                elif "hip" in g or "rap" in g:
                    zanr = "Hip hop"
                elif "pop" in g:
                    zanr = "Pop"
                if zanr:
                    break
            if not zanr:
                zanr = odhadni_zanr(kapela)
            prodej = ev.get("sales") or {}
            verejny = (prodej.get("public") or {}).get("startDateTime", "")
            predprodeje = [p.get("startDateTime", "")
                           for p in prodej.get("presales") or []]
            predprodej = min([p for p in predprodeje if p], default="")
            obrazky = ev.get("images") or []
            poster = obrazky[0].get("url", "") if obrazky else ""
            vysledky.append(zaznam(
                kapela[:80], (ev.get("name") or kapela)[:160],
                sal or mesto, mesto, stat, datum, zanr,
                "Ticketmaster", ev.get("url", ""), ev.get("url", ""),
                "Ticketmaster", poster,
                presale_start=predprodej[:10], sale_start=verejny[:10]))
        print(f"[Ticketmaster API {stat}]: "
              f"{sum(1 for v in vysledky if v['country'] == stat)} koncertů.")
    return vysledky


def zkontroluj_bandsintown_api():
    """Bandsintown API – jen se schváleným app_id (bez něj 401/403,
    ověřeno 13. 12. 2026). Ptá se na mega + oblíbené kapely a filtruje
    CZ/SK/AT/PL/DE. Bez BANDSINTOWN_APP_ID zdroj mlčí."""
    if not BANDSINTOWN_APP_ID:
        print("[Bandsintown API]: bez schváleného app_id "
              "(BANDSINTOWN_APP_ID), přeskakuji.")
        return []
    zeme = {"Czech Republic": "CZ", "Czechia": "CZ", "Slovakia": "SK",
            "Austria": "AT", "Poland": "PL", "Germany": "DE"}
    kapely = []
    for jmeno in MEGA_HVEZDY + [k.lower() for k in OBLIBENE_KAPELY]:
        if jmeno not in kapely and jmeno not in ("pink", "queen", "u2",
                                                 "ghost", "muse"):
            kapely.append(jmeno)
    vysledky = []
    for kapela in kapely:
        try:
            resp = stahni(
                "https://rest.bandsintown.com/artists/"
                f"{quote(kapela, safe='')}/events"
                f"?app_id={BANDSINTOWN_APP_ID}&date=upcoming",
                timeout=15, pokusu=2)
            akce = resp.json()
        except Exception as e:
            print(f"[Bandsintown {kapela} selhalo]: {e}")
            continue
        if not isinstance(akce, list):
            continue
        for ev in akce:
            datum = (ev.get("datetime") or "")[:10]
            misto = ev.get("venue") or {}
            stat = zeme.get(misto.get("country", ""))
            if not stat or not datum or datum < TODAY.isoformat():
                continue
            mesto = MESTA_EN_CZ.get(
                (misto.get("city") or "").lower(),
                misto.get("city") or "")
            nabidky = ev.get("offers") or []
            ticket = nabidky[0].get("url", "") if nabidky else ev.get("url", "")
            jmeno = kapela.title()
            vysledky.append(zaznam(
                jmeno, (ev.get("title") or jmeno)[:160],
                misto.get("name") or mesto, mesto, stat, datum,
                odhadni_zanr(jmeno), "Bandsintown", ev.get("url", ""),
                ticket, "Bandsintown", ""))
        time.sleep(0.2)
    print(f"[Bandsintown API]: {len(vysledky)} koncertů.")
    return vysledky


# --- Prodejci jako zdroje: Ticketmaster web + GoOut feeder -----------
# Ověřeno 13. 12. 2026 curl-em bez klíče a bez JS. Oznámení koncertu
# se u prodejce objeví jako první, proto se čtou celé výpisy, ne jen
# odkazy na nákup. Eventim CZ/DE se z této sítě nenačetl (timeout,
# pravděpodobně ochrana proti robotům) a Ticketportal úplný výpis
# staví JavaScriptem bez veřejného API – ten kryjí tiskové zprávy
# výše a přímý zdroj O2 arena/universum.
TICKETMASTER_WEB = [
    # (země, doména, slug kategorie Hudba id 10001)
    ("CZ", "ticketmaster.cz", "hudba-vstupenky"),
    ("PL", "ticketmaster.pl", "muzyka-bilety"),
    ("AT", "ticketmaster.at", "konzerte-tickets"),
    ("DE", "ticketmaster.de", "konzerte-tickets"),
    # SK doména z této sítě timeoutuje; Slovensko kryje
    # Ticketportal.sk + GoOut Bratislava.
]


def zkontroluj_ticketmaster_web():
    """Kategorie Hudba má v HTML JSON-LD MusicEvent (název, datum,
    sál, město, obrázek, odkaz na vstupenky), 20 akcí na stránku,
    ?page=N až do prázdné stránky (CZ ~24 stránek do října 2028).
    Bez žánru v datech: nechává se jen známý žánr, mega/domácí/
    světová hvězda nebo velká hala, jinak by výpis zaplavila
    klasika a divadlo. API klíč není potřeba (Discovery API výše
    je volitelný doplněk s daty předprodejů)."""
    vysledky = []
    for stat, domena, slug_kat in TICKETMASTER_WEB:
        pocet_pred = len(vysledky)
        # Výpis je řazený podle data koncertu, takže čerstvě
        # oznámený koncert půl roku dopředu (Tom Jones
        # 14. 6. 2027 Pardubice) leží hluboko – 18. 12. 2026
        # až na 16. stránce CZ výpisu. Rychlý režim proto
        # u Česka čte 20 stránek (zhruba rok dopředu), jinak
        # by takový koncert objevil až ranní full běh a do té
        # doby by v datech visel jen jako starý záznam.
        if REZIM == "fast":
            max_stranek = 20 if stat == "CZ" else 3
        else:
            max_stranek = 25 if stat == "DE" else 40
        for stranka in range(max_stranek):
            url = (f"https://www.{domena}/category/{slug_kat}/10001"
                   f"?page={stranka}")
            try:
                resp = stahni(url, timeout=25, pokusu=2)
            except Exception as e:
                print(f"[Ticketmaster {stat} str. {stranka} selhalo]: {e}")
                break
            soup = BeautifulSoup(resp.text, "html.parser")
            akce = []
            for s in soup.find_all("script", type="application/ld+json"):
                try:
                    data = json.loads(s.get_text())
                except Exception:
                    continue
                if isinstance(data, list):
                    akce = [x for x in data
                            if isinstance(x, dict)
                            and x.get("@type") == "MusicEvent"]
            if not akce:
                break  # prázdná stránka = konec výpisu
            for ev in akce:
                titulek = re.sub(r"\s+", " ",
                                 ev.get("name") or "").strip()
                datum = (ev.get("startDate") or "")[:10]
                if not titulek or not datum or \
                        datum < TODAY.isoformat():
                    continue
                zruseno_tm = "cancel" in \
                    (ev.get("eventStatus") or "").lower()
                presunuto_tm = "postpon" in \
                    (ev.get("eventStatus") or "").lower()
                misto = ev.get("location") or {}
                sal = (misto.get("name") or "").strip()
                adresa = misto.get("address") or {}
                mesto = (adresa.get("addressLocality") or "").strip()
                # „Praha 1“ / „Wien 2“ -> Praha / Vídeň
                mesto = re.sub(r"\s+\d+$", "", mesto)
                mesto = MESTA_EN_CZ.get(mesto.lower(), mesto)
                # Doplňkové produkty nejsou koncerty: Fast Track,
                # parkovací lístek, VIP balíčky apod. mají na
                # Ticketmasteru vlastní záznamy se stejným datem.
                if any(w in titulek.lower() for w in
                       ("fast track", "parkovací", "parking",
                        "vip balíček", "vip package", "upgrade",
                        "premium package", "soundcheck package",
                        "kein ticket", "logen-seat", "tribute",
                        "celebrated by")):
                    continue
                if sal.strip().lower() in ("vip", "premium package",
                                           "loge"):
                    continue
                if je_vyrazeny(f"{titulek} {sal}") or any(
                        w in titulek.lower() for w in O2_VYRADIT):
                    continue
                kapela = re.split(r"\s+[-–—:|]\s+", titulek)[0].strip()
                kapela = re.sub(r"\s+202\d.*$", "", kapela).strip()
                if not kapela:
                    continue
                zanr = odhadni_zanr(f"{kapela} {titulek}")
                if not zanr and not (je_mega(kapela)
                                     or je_domaci_hvezda(kapela)
                                     or urci_uroven(kapela, sal) == "star"):
                    continue
                obrazek = ev.get("image") or {}
                if isinstance(obrazek, list):
                    obrazek = next(
                        (x for x in obrazek if isinstance(x, dict)), {})
                poster = ""
                if isinstance(obrazek, dict):
                    # Obrázek bývá plán míst v sále, ne plakát –
                    # takový na kartu nepatří.
                    popis_obr = (f"{obrazek.get('name', '')} "
                                 f"{obrazek.get('caption', '')}").lower()
                    if "plán míst" not in popis_obr and \
                            "seating" not in popis_obr:
                        poster = obrazek.get("url", "")
                elif isinstance(obrazek, str):
                    poster = obrazek
                geo = misto.get("geo") or {}
                vysledky.append(zaznam(
                    kapela[:80], titulek[:160], sal or mesto, mesto,
                    stat, datum, zanr, "Ticketmaster",
                    ev.get("url", ""), ev.get("url", ""),
                    "Ticketmaster", poster,
                    lat=geo.get("latitude"), lon=geo.get("longitude"),
                    cancelled=zruseno_tm, postponed=presunuto_tm))
            time.sleep(0.3)
        print(f"[Ticketmaster web {stat}]: "
              f"{len(vysledky) - pocet_pred} koncertů.")
    return vysledky


GOOUT_LOKALITY = [
    # (enum lokality ve feederu, země, max stránek po 100)
    ("CZ_PRAGUE", "CZ", 15), ("CZ_BRNO", "CZ", 8),
    ("CZ_OSTRAVA", "CZ", 5), ("CZ_PILSEN", "CZ", 5),
    ("SK_BRATISLAVA", "SK", 8), ("PL_WARSAW", "PL", 8),
    ("PL_KRAKOW", "PL", 5),
    # CZ_OTHER/SK_OTHER feeder jako enum lokality nezná (400).
]
GOOUT_ZANRY = [
    ("metal", "Metal"), ("hip-hop", "Hip hop"), ("hip hop", "Hip hop"),
    ("rap", "Rap"), ("rock", "Rock"), ("punk", "Rock"),
    ("alternative", "Rock"), ("indie", "Rock"), ("pop", "Pop"),
]
GOOUT_VYRADIT_TAGY = {
    "classical", "folk", "folklore", "jazz/blues/swing", "jazz",
    "country", "dechovka", "world music", "electronic", "techno",
    "house", "trance", "disco", "dance",
}


def zkontroluj_goout():
    """Veřejný feeder GoOutu (bez klíče, parametr source je povinný,
    jinak 401): kategorie CONCERTS podle lokality, JSON s názvem,
    datem, sálem, městem, žánrovými tagy, obrázkem, odkazem na
    vstupenky a datem oznámení. Rodičovské záznamy turné („various
    venues“, dlouhodobé) se vynechávají – konkrétní termíny mají
    vlastní záznamy. Žánr se bere z tagů, nehádá se."""
    vysledky = []
    for lokalita, stat, max_stranek in GOOUT_LOKALITY:
        pocet_pred = len(vysledky)
        for stranka in range(1, (3 if REZIM == "fast"
                                 else max_stranek) + 1):
            url = ("https://goout.net/services/feeder/v1/events.json"
                   "?source=bublik18.github.io&lang=cs&limit=100"
                   f"&category=CONCERTS&locality={lokalita}"
                   f"&page={stranka}")
            try:
                resp = stahni(url, timeout=30, pokusu=2)
                data = resp.json()
            except Exception as e:
                print(f"[GoOut {lokalita} str. {stranka} selhalo]: {e}")
                break
            if data.get("status") != 200:
                print(f"[GoOut {lokalita}]: {data.get('message')}")
                break
            rozvrh = data.get("schedule") or []
            if not rozvrh:
                break
            akce = data.get("events") or {}
            saly = data.get("venues") or {}
            for polozka in rozvrh:
                if polozka.get("isLongTerm"):
                    continue
                zruseno_go = bool(polozka.get("cancelled"))
                datum = (polozka.get("start") or "")[:10]
                if not datum or datum < TODAY.isoformat():
                    continue
                ev = akce.get(str(polozka.get("eventId"))) or {}
                titulek = re.sub(r"\s+", " ",
                                 ev.get("name") or "").strip()
                sal_info = saly.get(str(polozka.get("venueId"))) or {}
                sal = (sal_info.get("name") or "").strip()
                mesto = (sal_info.get("city") or "").strip()
                if not titulek or not sal or \
                        "various venues" in sal.lower() or \
                        mesto in ("Česká republika", "Česko a Slovensko",
                                  "Slovensko", ""):
                    continue
                mesto = re.sub(r"\s+\d+.*$", "", mesto)
                # „Bratislava – Staré Mesto“, „Brno-střed-Veveří“,
                # „Ostrava-Vítkovice“ -> samotné město.
                for zaklad in ("Praha", "Brno", "Ostrava", "Plzeň",
                               "Bratislava", "Varšava", "Warszawa"):
                    if mesto.lower().startswith(zaklad.lower()):
                        mesto = zaklad
                        break
                mesto = MESTA_EN_CZ.get(mesto.lower(), mesto)
                tagy = [str(t).lower() for t in (ev.get("tags") or [])]
                # Známá kapela projde i s vyřazeným tagem:
                # Beth Hart má na GoOutu jazz/blues, ale je
                # světová hvězda (Jean 27. 12. 2026).
                if any(t in GOOUT_VYRADIT_TAGY for t in tagy) and \
                        "metal" not in tagy and \
                        not je_znama_kapela(titulek):
                    continue
                zanr = ""
                for klic, nazev in GOOUT_ZANRY:
                    if any(klic in t for t in tagy):
                        zanr = nazev
                        break
                if je_vyrazeny(f"{titulek} {sal}"):
                    continue
                kapela = re.split(r"\s+[-–—:]\s+|\s+\+\s+", titulek)[0]
                kapela = kapela.strip()
                if not kapela:
                    continue
                if not zanr and not (je_mega(kapela)
                                     or je_domaci_hvezda(kapela)):
                    continue
                obrazek = ev.get("mainImage") or {}
                poster = (obrazek.get("src", "")
                          if isinstance(obrazek, dict) else "")
                poster = poster.replace("%%%", "383")
                odkaz = polozka.get("url") or ev.get("url") or ""
                odkaz = odkaz.replace("goout.net/en/", "goout.net/cs/")
                vysledky.append(zaznam(
                    kapela[:80], titulek[:160], sal, mesto, stat, datum,
                    zanr, "GoOut", odkaz, odkaz, "GoOut", poster,
                    announced_at=(polozka.get("announced") or "")[:10],
                    cancelled=zruseno_go))
            if not data.get("hasNext"):
                break
            time.sleep(0.3)
        print(f"[GoOut {lokalita}]: {len(vysledky) - pocet_pred} koncertů.")
    return vysledky


# --- Zrušené / přesunuté koncerty (Ticketportal Změny a zrušení) ----
# Jean 16. 12. 2026: zrušený koncert ze seznamu nemizí, karta je
# přeškrtnutá s nápisem ZRUŠENO (přesunutý PŘESUNUTO + nový termín).
# GoOut takové akce často dál ukazuje bez označení (Dalibor Janda
# 17. 12. 2026 Forum Karlín přesunut na 22. 2. 2027, Mega
# silvestrovské pecky 31. 12. 2026 O2 arena zrušeny), proto se čte
# ticketportal.cz/Articles/13 (stejná struktura .timeline-body jako
# tiskové zprávy, ověřeno 16. 12. 2026) a shodné koncerty se označí
# polem cancelled/postponed + newDate v koncerty.json.
# Ruční seznam je pojistka, kdyby stránka nešla načíst, a zároveň
# vzor pro další ručně přidané případy: (název, původní datum,
# "cancelled"/"postponed", nový termín nebo "").
RUCNI_ZMENY = [
    ("Dalibor Janda", "2026-12-17", "postponed", "2027-02-22"),
    ("Mega silvestrovské pecky", "2026-12-31", "cancelled", ""),
    ("Silvestrovské pecky", "2026-12-31", "cancelled", ""),
]


def _datum_z_textu(text):
    """První datum DD.MM.RRRR z textu jako ISO, jinak ''."""
    m = re.search(r"(\d{1,2})\.\s*(\d{1,2})\.\s*(202\d)", text or "")
    if not m:
        return ""
    try:
        return date(int(m.group(3)), int(m.group(2)),
                    int(m.group(1))).isoformat()
    except ValueError:
        return ""


def _nazev_ze_zmeny(nadpis):
    """Z nadpisu změny vytáhni název akce bez prefixu a data."""
    t = re.sub(r"\s+", " ", nadpis or "").strip()
    # Prefix „PŘESUNUTO:“ / „ZRUŠENO:“ / „ZMĚNA TERMÍNU…:“ pryč.
    if ":" in t:
        prefix, zbytek = t.split(":", 1)
        if any(w in bez_diakritiky(prefix).lower() for w in
               ("zrus", "presun", "zmena", "odloz")):
            t = zbytek.strip()
    t = re.sub(r"^akce\s+", "", t, flags=re.IGNORECASE)
    t = re.sub(r"\s+plánovan[áýé]\s+na\s+.*$", "", t,
               flags=re.IGNORECASE)
    t = re.sub(r"\s*[-–—]\s*oznámení o zrušení.*$", "", t,
               flags=re.IGNORECASE)
    t = re.sub(r"\s*[-–—]\s*\d{1,2}\.\s*\d{1,2}\.\s*202\d.*$",
               "", t)
    t = re.sub(r"\s+\d{1,2}\.\s*\d{1,2}\.\s*202\d.*$", "", t)
    t = re.sub(r"^zrušení koncertu\s+", "", t, flags=re.IGNORECASE)
    t = re.sub(r"\s+v\s+(praze|brně|ostravě|plzni|olomouci|"
               r"bratislavě|vídni)\b.*$", "", t, flags=re.IGNORECASE)
    return t.strip(" -–—|:")


def parsuj_zmeny_ticketportal(html_text):
    """Z HTML stránky Změny a zrušení vytáhni seznam změn:
    [{name, date, status, newDate}]. Čistá funkce bez sítě,
    aby šla otestovat na uloženém HTML."""
    soup = BeautifulSoup(html_text or "", "html.parser")
    zmeny = []
    for telo in soup.select(".timeline-body"):
        nadpis_el = telo.find("h1")
        if not nadpis_el:
            continue
        nadpis = nadpis_el.get_text(" ", strip=True)
        text = telo.get_text(" ", strip=True)
        nadpis_norm = bez_diakritiky(nadpis).lower()
        if any(w in nadpis_norm for w in
               ("zruseno", "zrusena", "zruseni", "zruseny")):
            status = "cancelled"
        elif any(w in nadpis_norm for w in
                 ("presunuto", "presun", "zmena terminu",
                  "odlozeno", "novy termin")):
            status = "postponed"
        else:
            continue  # změna programu apod. nás nezajímá
        datum = _datum_z_textu(nadpis)
        if not datum:
            # Datum v textu: „plánovaný na …“, „konat dne …“.
            m = re.search(
                r"(?:plánovan\w* na|konat dne|uskutečnit dne|"
                r"termínu)\s*(\d{1,2}\.\s*\d{1,2}\.\s*202\d)",
                text, flags=re.IGNORECASE)
            datum = _datum_z_textu(m.group(1)) if m else ""
        if not datum:
            continue
        nazev = _nazev_ze_zmeny(nadpis)
        if len(slug(nazev)) < 3:
            continue
        novy_termin = ""
        if status == "postponed":
            for vzor in (r"nově uskuteční dne\s*"
                         r"(\d{1,2}\.\s*\d{1,2}\.\s*202\d)",
                         r"nový termín[^0-9]{0,40}"
                         r"(\d{1,2}\.\s*\d{1,2}\.\s*202\d)",
                         r"přesouvá[^0-9]{0,60}"
                         r"(\d{1,2}\.\s*\d{1,2}\.\s*202\d)"):
                m = re.search(vzor, text, flags=re.IGNORECASE)
                if m:
                    novy_termin = _datum_z_textu(m.group(1))
                    if novy_termin and novy_termin != datum:
                        break
                    novy_termin = ""
        zmeny.append({"name": nazev, "date": datum,
                      "status": status, "newDate": novy_termin})
    return zmeny


def nacti_zmeny():
    """Změny z Ticketportalu + ruční seznam (pojistka)."""
    zmeny = [{"name": n, "date": d, "status": st, "newDate": nd}
             for n, d, st, nd in RUCNI_ZMENY]
    try:
        resp = stahni("https://www.ticketportal.cz/Articles/13?count=240",
                      timeout=25, pokusu=2)
        z_webu = parsuj_zmeny_ticketportal(resp.text)
        print(f"[Ticketportal Změny a zrušení]: {len(z_webu)} změn.")
        zmeny.extend(z_webu)
    except Exception as e:
        print(f"[Ticketportal Změny a zrušení selhalo]: {e} "
              "(platí ruční seznam)")
    return zmeny


def _shoda_zmeny(akce, zmena):
    """Stejné datum + název se překrývá s kapelou/titulkem."""
    if not akce.get("date") or akce["date"] != zmena["date"]:
        return False
    jmeno = slug(zmena["name"])
    if len(jmeno) < 3:
        return False
    for kandidat in (akce.get("band", ""), akce.get("title", "")):
        k = slug(kandidat)
        if not k:
            continue
        if jmeno in k or k in jmeno:
            return True
        # Překryv slov: všechna slova kapely v názvu změny
        # (nebo aspoň 60 % delšího názvu).
        slova_j = set(jmeno.split("-"))
        slova_k = set(k.split("-"))
        if slova_k and slova_k <= slova_j:
            return True
        if len(slova_j & slova_k) >= 2 and \
                len(slova_j & slova_k) >= 0.6 * max(len(slova_j),
                                                    len(slova_k)):
            return True
    return False


def oznac_zrusene(akce_list, zmeny):
    """Označ shodné koncerty cancelled/postponed, nic nemaže.
    Vrací počet označených."""
    oznaceno = 0
    for akce in akce_list:
        for zmena in zmeny:
            if _shoda_zmeny(akce, zmena):
                if zmena["status"] == "cancelled":
                    akce["cancelled"] = True
                    akce["postponed"] = False
                    akce["status"] = "cancelled"
                elif not akce.get("cancelled"):
                    akce["postponed"] = True
                    akce["status"] = "postponed"
                    if zmena.get("newDate"):
                        akce["newDate"] = zmena["newDate"]
                oznaceno += 1
                break
    return oznaceno


# --- Pragokoncert festivaly: Rock Castle / Masters of Rock / Metalfest ---
# Jean 16. 12. 2026: hledal HammerFall, GigRadar nic nenašel, i když
# HammerFall hraje v létě na Rock Castle v Moravském Krumlově
# (12.–14. 8. 2027). Příčina: festivaly Pragokoncertu prodávají
# vstupenky jen na vlastních webech (rockcastle.cz, mastersofrock.cz,
# metalfest.cz), takže je žádný dosavadní zdroj (Ticketmaster,
# Ticketportal, GoOut, Songkick, Live Nation) neměl. Filtr by
# HammerFall pustil (světová kapela), chyběl zdroj.
# Čteme aktuality všech tří festivalů (články se mezi weby sdílejí,
# proto deduplikace podle ID článku). Z článku bereme hlavičku
# festivalu (název, město, termín) a známé kapely z nadpisu článku
# nebo ze soupisky potvrzených kapel v textu – ne každou zmínku,
# aby se do dat nedostaly kapely jen zmíněné pro srovnání.
PRAGOKONCERT_FESTIVALY = [
    {
        "nazev": "Rock Castle",
        "program": "https://www.rockcastle.cz/cs/program",
        "web": "https://www.rockcastle.cz",
        "venue": "Zámecký park Moravský Krumlov (Rock Castle festival)",
        "city": "Moravský Krumlov",
        "ticket": "https://www.rockcastle.cz/cs/e-shop",
        "vzor": re.compile(
            r"ROCK CASTLE\s+(202\d)\b[^.]{0,90}?"
            r"(\d{1,2})\.\s*[–-]\s*\d{1,2}\.\s*(\d{1,2})\.\s*(202\d)",
            re.IGNORECASE),
    },
    {
        "nazev": "Masters of Rock",
        "program": "https://www.mastersofrock.cz/cs/program",
        "web": "https://www.mastersofrock.cz",
        "venue": "Areál likérky R. Jelínek Vizovice (Masters of Rock festival)",
        "city": "Vizovice",
        "ticket": "https://www.mastersofrock.cz/cs/e-shop",
        "vzor": re.compile(
            r"(?<!ZIMNÍ )MASTERS OF ROCK\s+(202\d)\b[^.]{0,110}?"
            r"(\d{1,2})\.\s*[–-]\s*\d{1,2}\.\s*(\d{1,2})\.\s*(202\d)",
            re.IGNORECASE),
    },
    {
        "nazev": "Ostrava v plamenech",
        "program": "https://ostravavplamenech.cz/",
        "web": "https://www.mastersofrock.cz",
        "venue": "Dolní Vítkovice Ostrava (Ostrava v plamenech festival)",
        "city": "Ostrava",
        "ticket": "https://www.mastersofrock.cz/cs/e-shop",
        "vzor": re.compile(
            r"OSTRAVA V PLAMENECH\s+(202\d)\b[^.]{0,110}?"
            r"(\d{1,2})\.\s*(\d{1,2})\.\s*(202\d)",
            re.IGNORECASE),
    },
    {
        "nazev": "Metalfest",
        "program": "https://www.metalfest.cz/cs/program",
        "web": "https://www.metalfest.cz",
        "venue": "Amfiteátr Lochotín Plzeň (Metalfest festival)",
        "city": "Plzeň",
        "ticket": "https://www.metalfest.cz/cs/e-shop",
        "vzor": re.compile(
            r"METALFEST(?: OPEN AIR)?\s+(202\d)\b[^.]{0,110}?"
            r"(\d{1,2})\.\s*[–-]\s*\d{1,2}\.\s*(\d{1,2})\.\s*(202\d)",
            re.IGNORECASE),
    },
]
# Zobrazení jmen, kde prosté .title() nestačí.
FESTIVAL_JMENA = {
    "hammerfall": "HammerFall", "u.d.o.": "U.D.O.",
    "ac/dc": "AC/DC", "skynd": "SKYND", "blink-182": "blink-182",
    "h2o": "H2O", "mig 21": "MIG 21", "hamatom": "Hämatom",
    "5 seconds of summer": "5 Seconds of Summer",
    "faith no more": "Faith No More", "iggy pop": "Iggy Pop",
    "kurtizany z 25. avenue": "Kurtizány z 25. Avenue",
    "cradle of filth": "Cradle of Filth",
    "children of bodom": "Children of Bodom",
    "prazsky vyber": "Pražský výběr", "pražský výběr": "Pražský výběr",
    "mňága": "Mňága a Žďorp", "mnaga": "Mňága a Žďorp",
    "dan barta": "Dan Bárta", "dan bárta": "Dan Bárta",
}
_FESTIVAL_KAPELY = None


def _festival_kapely():
    """Známé kapely pro hledání v článcích festivalů:
    normalizované jméno -> zobrazované jméno."""
    global _FESTIVAL_KAPELY
    if _FESTIVAL_KAPELY is None:
        jmena = (list(ZNAME_SVETOVE_KAPELY)
                 + list(ZNAME_DOMACI_KAPELY)
                 + list(SVETOVE_HVEZDY) + list(DOMACI_HVEZDY)
                 + list(MEGA_HVEZDY)
                 + [j for seznam in ZNAME_KAPELY.values()
                    for j in seznam]
                 + [j for seznam in ZNAMI_INTERPRETI.values()
                    for j in seznam]
                 + list(OBLIBENE_KAPELY))
        _FESTIVAL_KAPELY = {}
        for jmeno in jmena:
            klic = _normalizuj_text(jmeno)
            if len(klic) < 3 or klic in _FESTIVAL_KAPELY:
                continue
            _FESTIVAL_KAPELY[klic] = FESTIVAL_JMENA.get(
                klic, jmeno.title())
    return _FESTIVAL_KAPELY


def _kapely_z_textu(text):
    """Známé kapely vyskytující se v textu jako celé jméno."""
    norm = _normalizuj_text(text)
    pismeno = r"[a-z0-9]"
    nalezene = []
    for klic, zobrazene in sorted(_festival_kapely().items(),
                                  key=lambda x: -len(x[0])):
        if re.search(rf"(?<!{pismeno}){re.escape(klic)}(?!{pismeno})",
                     norm):
            # Delší jméno má přednost, kratší obsažené v něm
            # (např. „korn“ v „hammerking“ neprojde hranicí slova,
            # ale „rhapsody“ v delším názvu ano) nepřidávej dvakrát.
            if any(klic in _normalizuj_text(j) for j in nalezene):
                continue
            nalezene.append(zobrazene)
    return nalezene


def _festival_poradi(kapela):
    """Pořadí headlinerů festivalu: mega, hvězdy, oblíbené,
    známé kapely, ostatní. Jean 19. 12. 2026: na festivalech
    jen headlineři, z každého dne tři nejlepší kapely."""
    if je_mega(kapela):
        return 0
    if urci_uroven(kapela, "") == "star" or je_domaci_hvezda(kapela):
        return 1
    if any(kapela.lower() == o.lower() for o in OBLIBENE_KAPELY):
        return 2
    if je_znama_kapela(kapela):
        return 3
    return 4


def _jen_headlineri(zaznamy):
    """Z festivalových záznamů nech nejvýš 3 kapely na festival
    a den, přednost mega/známým kapelám; při shodě rozhoduje
    pořadí v programu (headlineři bývají uvedení první)."""
    skupiny = {}
    for zaz in zaznamy:
        klic = (_normalizuj_text(zaz.get("festival")
                                 or zaz.get("venue", "")),
                zaz.get("date", ""))
        skupiny.setdefault(klic, []).append(zaz)
    vysledek = []
    for skupina in skupiny.values():
        vysledek.extend(sorted(
            skupina,
            key=lambda z: _festival_poradi(z.get("band", "")))[:3])
    return vysledek


def zkontroluj_pragokoncert_festivaly():
    vysledky = {}
    # 1) Posbírej odkazy na články z aktualit všech tří festivalů.
    #    Stránky 1–3, ať soupiska prvních kapel nevypadne z dat,
    #    když přibudou novější články. Stejný článek se sdílí mezi
    #    weby, proto deduplikace podle číselného ID článku.
    clanky = {}
    for festival in PRAGOKONCERT_FESTIVALY:
        for stranka in (1, 2, 3):
            url = f"{festival['web']}/cs/aktuality"
            if stranka > 1:
                url += f"?page={stranka}"
            try:
                resp = stahni(url, timeout=15, pokusu=2)
            except Exception as e:
                print(f"  [Pragokoncert {festival['nazev']} "
                      f"strana {stranka} selhala]: {e}")
                continue
            soup = BeautifulSoup(resp.text, "html.parser")
            for a in soup.find_all("a", href=True):
                shoda = re.search(r"/cs/aktuality/(\d+)", a["href"])
                if shoda and shoda.group(1) not in clanky:
                    clanky[shoda.group(1)] = urljoin(url, a["href"])
    # 2) Z každého článku vytáhni festival, termín a známé kapely
    #    z nadpisu nebo ze soupisky potvrzených kapel.
    for clanek_url in list(clanky.values())[:120]:
        try:
            resp = stahni(clanek_url, timeout=15, pokusu=2)
        except Exception:
            continue
        soup = BeautifulSoup(resp.text, "html.parser")
        nadpis = ""
        if soup.title:
            nadpis = soup.title.get_text(" ", strip=True)
        h1 = soup.find("h1")
        if h1:
            nadpis = h1.get_text(" ", strip=True) or nadpis
        text = soup.get_text(" ", strip=True)
        # Festival a termín z hlavičky článku (první výskyt).
        festival = datum = rok = None
        nejlepsi = None
        for kandidat in PRAGOKONCERT_FESTIVALY:
            shoda = kandidat["vzor"].search(text)
            if shoda and (nejlepsi is None
                          or shoda.start() < nejlepsi[0]):
                nejlepsi = (shoda.start(), kandidat, shoda)
        if not nejlepsi:
            continue
        _, festival, shoda = nejlepsi
        rok, den, mesic, rok_data = shoda.groups()
        try:
            datum = date(int(rok_data), int(mesic), int(den))
        except ValueError:
            continue
        if datum < TODAY:
            continue
        # Kapely: nadpis článku + soupisky potvrzených kapel.
        zony = [nadpis]
        for segment in re.findall(
                r"(?:potvrzen\w*|hvězdami|kapelami|soupisk\w*|"
                r"jako jsou)[^:]{0,90}:\s*([^.!]{3,400})",
                text, flags=re.IGNORECASE):
            zony.append(segment)
        kapely = []
        for zona in zony:
            for kapela in _kapely_z_textu(zona):
                if kapela not in kapely:
                    kapely.append(kapela)
        if not kapely:
            continue
        og = (soup.find("meta", property="og:image")
              or soup.find("meta", attrs={"name": "twitter:image"}))
        poster = urljoin(clanek_url, og["content"].strip()) \
            if og and og.get("content") else ""
        # Datum vydání článku (oznámení) – první datum v textu,
        # které není v budoucnosti.
        oznameno = ""
        for d, m, r in re.findall(r"(\d{1,2})\.(\d{1,2})\.(202\d)",
                                  text[:2000]):
            try:
                vydano = date(int(r), int(m), int(d))
            except ValueError:
                continue
            if vydano <= TODAY:
                oznameno = vydano.isoformat()
                break
        for kapela in kapely:
            zaz = zaznam(
                kapela,
                f"{kapela} – {festival['nazev']} {rok}",
                festival["venue"], festival["city"], "CZ",
                datum.isoformat(),
                odhadni_zanr(kapela) or "Metal",
                "Pragokoncert festivaly", clanek_url,
                festival["ticket"], "Pragokoncert", poster,
                announced_at=oznameno,
                festival=f"{festival['nazev']} festival",
                festival_program=festival["program"])
            klic = (slug(kapela), datum.isoformat(),
                    slug(festival["city"]))
            puvodni = vysledky.get(klic)
            if puvodni is None or (not puvodni.get("poster")
                                   and poster):
                vysledky[klic] = zaz
    vysledky = _jen_headlineri(list(vysledky.values()))
    print(f"[Pragokoncert festivaly: {len(vysledky)} koncertů "
          f"z {len(clanky)} článků]")
    return vysledky


# --- Programy velkých českých festivalů ------------------------------
# Jean 16. 12. 2026: do zdrojů přidat programy všech známých
# českých festivalů, je tam hodně kapel. Z programu bereme
# potvrzené/přidané známé kapely (střední přísnost platí dál:
# stovky neznámých jmen z lineupů by seznam zaplavily) a každá
# taková kapela má na kartě odznak 🎪 Festival (pole festival
# + isFestival, místo obsahuje „(… festival)“). Když festival
# do programu přidá další známou kapelu, objeví se jako novinka.
# Termín se čte ze stránky festivalu; záložní termín platí jen
# pro uvedený ročník, jinak se festival přeskočí (než špatné datum).
CESKE_FESTIVALY = [
    {
        "nazev": "Brutal Assault",
        "program_url": "https://brutalassault.cz/cs/line-up",
        "program": ["https://brutalassault.cz/cs/"],
        "datum_stranky": ["https://brutalassault.cz/en/festival-info",
                          "https://brutalassault.cz/cs/"],
        "odkazy": r"/cs/band/",
        "venue": "Pevnost Josefov Jaroměř (Brutal Assault festival)",
        "city": "Jaroměř",
        "ticket": "https://brutalassault.cz/cs/tickets",
        "seller": "Brutal Assault",
        "zanr": "Metal",
        "zaloha": "2027-08-04",
    },
    {
        "nazev": "Rock for People",
        "program_url": "https://rockforpeople.cz/lineup/",
        "program": ["https://rockforpeople.cz/lineup/"],
        "datum_stranky": ["https://rockforpeople.cz/"],
        "odkazy": r"/lineup/[^/]+/$",
        "venue": "Park 360 Hradec Králové (Rock for People festival)",
        "city": "Hradec Králové",
        "ticket": "https://rockforpeople.cz/tickets/",
        "seller": "Rock for People",
        "zanr": "",
        "zaloha": "2027-06-02",
        "den_kapely": True,
    },
    {
        "nazev": "Basinfirefest",
        "program_url": "https://basin.cz/cs/line-up",
        "program": ["https://basin.cz/cs/line-up"],
        "datum_stranky": ["https://basin.cz/cs/festivalove-info"],
        "odkazy": None,  # soupiska je jen text bez odkazů na kapely
        "venue": "Spálené Poříčí (Basinfirefest festival)",
        "city": "Spálené Poříčí",
        "ticket": "https://basin.cz/cs/tickets",
        "seller": "Basinfirefest",
        "zanr": "Metal",
        "zaloha": "2027-06-23",
    },
    {
        "nazev": "Mighty Sounds",
        "program_url": "https://www.mightysounds.cz/rocnik/{rok}",
        "program": ["https://www.mightysounds.cz/rocnik/{rok}",
                    "https://www.mightysounds.cz/rocnik/{rok}?page=2",
                    "https://www.mightysounds.cz/rocnik/{rok}?page=3"],
        "datum_stranky": ["https://www.mightysounds.cz/"],
        "odkazy": r"/kapela/",
        "venue": "Letiště Tábor – Čápův Dvůr (Mighty Sounds festival)",
        "city": "Tábor",
        "ticket": "https://tickets.mightysounds.cz",
        "seller": "Mighty Sounds",
        "zanr": "Rock",
        "zaloha": "2027-06-25",
    },
    {
        "nazev": "Colours of Ostrava",
        "program_url": "https://www.colours.cz/ucinkujici/",
        "program": ["https://www.colours.cz/ucinkujici/",
                    "https://www.colours.cz/"],
        "datum_stranky": ["https://www.colours.cz/"],
        "odkazy": r"/ucinkujici/[^/]+/$",
        "venue": "Dolní Vítkovice Ostrava (Colours of Ostrava festival)",
        "city": "Ostrava",
        "ticket": "https://www.colours.cz/vstupenky/",
        "seller": "Colours of Ostrava",
        "zanr": "",
        "zaloha": "2027-07-21",
        "den_kapely": True,
    },
    {
        "nazev": "Czech Death Fest",
        "program_url": "https://mgcdf.cz/en/bands",
        "program": ["https://mgcdf.cz/en/bands"],
        "datum_stranky": ["https://mgcdf.cz/en/bands",
                          "https://mgcdf.cz/en/"],
        "odkazy": r"/en/bands/[^/]+$",
        "venue": ("Autokemp Brodský Červený Kostelec "
                  "(Czech Death Fest festival)"),
        "city": "Červený Kostelec",
        "ticket": "https://mgcdf.cz/en/tickets",
        "seller": "Czech Death Fest",
        "zanr": "Metal",
        "zaloha": "2027-06-17",
    },
    # --- Zahraniční festivaly (Jean 19. 12. 2026) ---
    # Polsko dva největší rockové/metalové: Mystic
    # Festival (metal, Gdaňsk) a Pol'and'Rock (rock,
    # Czaplinek, vstup zdarma). Německo Rock am Ring,
    # Rock im Park a Wacken Open Air, Rakousko Nova Rock.
    # Jen známé kapely, strop 3 headlineři na den platí
    # v _jen_headlineri; den kapely se čte z nadpisů dnů
    # v programu (dny_z_textu), kde den není, platí
    # začátek festivalu.
    {
        "nazev": "Nova Rock",
        "program_url": "https://www.novarock.at/en/lineup/",
        "program": ["https://www.novarock.at/en/lineup/"],
        "datum_stranky": ["https://www.novarock.at/en/"],
        "odkazy": None,
        "dny_z_textu": True,
        "venue": "Pannonia Fields Nickelsdorf (Nova Rock festival)",
        "city": "Nickelsdorf",
        "country": "AT",
        "ticket": "https://www.novarock.at/en/tickets/",
        "seller": "Nova Rock",
        "zanr": "Rock",
        "zaloha": "2027-06-09",
    },
    {
        "nazev": "Rock am Ring",
        "program_url": "https://www.rock-am-ring.com/en/line-up",
        "program": ["https://www.rock-am-ring.com/en/line-up",
                    "https://www.rock-am-ring.com/en"],
        "datum_stranky": ["https://www.rock-am-ring.com/en"],
        "odkazy": r"/en/line-up/[^/]+$",
        "dny_z_textu": True,
        "venue": "Nürburgring (Rock am Ring festival)",
        "city": "Nürburg",
        "country": "DE",
        "ticket": "https://www.rock-am-ring.com/en/tickets",
        "seller": "Rock am Ring",
        "zanr": "Rock",
        "zaloha": "2027-06-04",
    },
    {
        "nazev": "Rock im Park",
        "program_url": "https://www.rock-im-park.com/en/line-up",
        "program": ["https://www.rock-im-park.com/en/line-up",
                    "https://www.rock-im-park.com/en"],
        "datum_stranky": ["https://www.rock-im-park.com/en"],
        "odkazy": r"/en/line-up/[^/]+$",
        "dny_z_textu": True,
        "venue": "Zeppelinfeld Norimberk (Rock im Park festival)",
        "city": "Norimberk",
        "country": "DE",
        "ticket": "https://www.rock-im-park.com/en/tickets",
        "seller": "Rock im Park",
        "zanr": "Rock",
        "zaloha": "2027-06-04",
    },
    {
        "nazev": "Wacken Open Air",
        "program_url": "https://www.wacken.com/en/line-ups/bands/",
        "program": ["https://www.wacken.com/en/line-ups/bands/",
                    "https://www.wacken.com/en"],
        "datum_stranky": ["https://www.wacken.com/en"],
        "odkazy": None,
        "dny_z_textu": True,
        "venue": "Wacken (Wacken Open Air festival)",
        "city": "Wacken",
        "country": "DE",
        "ticket": ("https://www.wacken.com/en/tickets-shop/"
                   "ticket-overview-2027/"),
        "seller": "Wacken Open Air",
        "zanr": "Metal",
        "zaloha": "2027-07-28",
    },
    {
        "nazev": "Mystic Festival",
        "program_url": "https://www.mysticfestival.pl/en/artists",
        # Jen Artists: homepage opakuje soupisku bez dnů
        # a dny kapel by se pomíchaly.
        "program": ["https://www.mysticfestival.pl/en/artists"],
        "datum_stranky": ["https://www.mysticfestival.pl/en/"],
        "odkazy": None,
        "dny_z_textu": True,
        "venue": "Letnica Gdaňsk (Mystic Festival festival)",
        "city": "Gdaňsk",
        "country": "PL",
        "ticket": "https://tickets.mysticfestival.pl/en/",
        "seller": "Mystic Festival",
        "zanr": "Metal",
        "zaloha": "2027-06-10",
    },
    {
        "nazev": "Pol'and'Rock",
        "program_url": "https://en.polandrockfestival.pl/",
        "program": ["https://en.polandrockfestival.pl/"],
        "datum_stranky": ["https://en.polandrockfestival.pl/"],
        "odkazy": None,
        "dny_z_textu": True,
        # Na homepage je nejdřív kapela a pod ní den.
        "den_po_kapele": True,
        "venue": ("Letiště Czaplinek-Broczyno "
                  "(Pol'and'Rock festival)"),
        "city": "Czaplinek",
        "country": "PL",
        # Vstup je zdarma, vstupenky se neprodávají –
        # odkaz vede na stránky festivalu.
        "ticket": "https://en.polandrockfestival.pl/",
        "seller": "Pol'and'Rock",
        "zanr": "Rock",
        "zaloha": "2027-07-29",
    },
    # Slovensko (Jean 21. 12. 2026): Pohoda, aby slovenské
    # festivaly nebyly prázdné. Program z oficiálního webu,
    # jen známé kapely, strop 3 headlineři na den.
    {
        "nazev": "Pohoda",
        "program_url": "https://www.pohodafestival.sk/en/artists/music",
        "program": ["https://www.pohodafestival.sk/en/artists/music"],
        "datum_stranky": ["https://www.pohodafestival.sk/en/artists/music"],
        # Jen odkazy umělců, ne celý text stránky (v něm
        # jsou i zmínky o minulých ročnících).
        "odkazy": r"/en/artist/(?!.*-2026$)[^/]+$",
        "venue": "Letisko Trenčín (Pohoda festival)",
        "city": "Trenčín",
        "country": "SK",
        "ticket": "https://www.pohodafestival.sk/en/shop/tickets-2027",
        "seller": "Pohoda",
        "zanr": "",
        "zaloha": "2027-07-08",
    },
]

_MESICE_EN_PLNE = {m: i + 1 for i, m in enumerate(
    ["january", "february", "march", "april", "may", "june",
     "july", "august", "september", "october", "november",
     "december"])}
_MESICE_FESTIVAL = dict(_MESICE_EN_PLNE)
_MESICE_FESTIVAL.update({
    "januar": 1, "februar": 2, "marz": 3, "märz": 3, "mai": 5,
    "juni": 6, "juli": 7, "oktober": 10, "dezember": 12,
    "stycznia": 1, "lutego": 2, "marca": 3, "kwietnia": 4,
    "maja": 5, "czerwca": 6, "lipca": 7, "sierpnia": 8,
    "wrzesnia": 9, "września": 9, "pazdziernika": 10,
    "października": 10, "listopada": 11, "grudnia": 12,
    "ledna": 1, "unora": 2, "února": 2, "brezna": 3, "března": 3,
    "dubna": 4, "kvetna": 5, "května": 5, "cervna": 6,
    "června": 6, "cervence": 7, "července": 7, "srpna": 8,
    "zari": 9, "září": 9, "rijna": 10, "října": 10,
    "prosince": 12,
})
_DNY_TYDNE = ("monday|tuesday|wednesday|thursday|friday|"
              "saturday|sunday|montag|dienstag|mittwoch|"
              "donnerstag|freitag|samstag|sonntag|poniedzialek|"
              "poniedziałek|wtorek|sroda|środa|czwartek|piatek|"
              "piątek|sobota|niedziela|pondeli|pondělí|utery|"
              "úterý|streda|středa|ctvrtek|čtvrtek|patek|pátek|"
              "nedele|neděle")


def _den_z_nadpisu(radek, zacatek):
    """Datum z nadpisu dne v programu festivalu, jinak None.
    Platí jen den v rámci festivalu (začátek až +6 dní),
    aby se nechytala data novinek a jiných ročníků."""
    if len(radek) > 60:
        return None
    norm = _normalizuj_text(radek)
    mesice = "|".join(sorted(_MESICE_FESTIVAL, key=len,
                             reverse=True))
    den = mesic = None
    m = re.search(rf"(?:{_DNY_TYDNE})?\W*(\d{{1,2}})\.?\s+"
                  rf"({mesice})\b", norm)
    if m:
        den, mesic = int(m.group(1)), _MESICE_FESTIVAL[m.group(2)]
    else:
        m = re.search(rf"\b({mesice})\s+(\d{{1,2}})\b", norm)
        if m:
            mesic, den = _MESICE_FESTIVAL[m.group(1)], int(m.group(2))
        else:
            m = re.search(rf"(?:{_DNY_TYDNE})\W*(\d{{1,2}})"
                          rf"\.(\d{{1,2}})\.?", norm) or \
                re.fullmatch(r"(\d{1,2})\.(\d{1,2})\.?", norm)
            if m:
                den, mesic = int(m.group(1)), int(m.group(2))
    if not den or not mesic:
        return None
    try:
        datum = date(zacatek.year, mesic, den)
    except ValueError:
        return None
    if zacatek <= datum <= zacatek + timedelta(days=6):
        return datum
    return None


def _festival_datum(texty, zaloha):
    """Začátek festivalu z textů stránek, jinak záloha pro svůj rok."""
    vzory = [
        # 25. – 27. 6. 2027 / 23.-26.6. 2027
        (r"(\d{1,2})\.\s*[–-]\s*\d{1,2}\.\s*(\d{1,2})\.\s*(202\d)",
         (3, 2, 1)),
        # 21–24/07/2027
        (r"(\d{1,2})\s*[–-]\s*\d{1,2}/(\d{1,2})/(202\d)", (3, 2, 1)),
        # 25. června – 27. června 2027
        (r"(\d{1,2})\.\s*([a-záčďéěíňóřšťúůýž]+)\s*[–-]\s*"
         r"\d{1,2}\.\s*[a-záčďéěíňóřšťúůýž]+\s+(202\d)", None),
    ]
    for text in texty:
        for vzor, poradi in vzory:
            m = re.search(vzor, text or "", flags=re.IGNORECASE)
            if not m:
                continue
            try:
                if poradi:
                    datum = date(int(m.group(poradi[0])),
                                 int(m.group(poradi[1])),
                                 int(m.group(poradi[2])))
                else:
                    mesic = MESICE.get(m.group(2).lower())
                    if not mesic:
                        continue
                    datum = date(int(m.group(3)), mesic,
                                 int(m.group(1)))
            except ValueError:
                continue
            if datum >= TODAY:
                return datum
        # August 4-7 2027
        m = re.search(
            r"(january|february|march|april|may|june|july|august|"
            r"september|october|november|december)\s+(\d{1,2})\s*"
            r"[–-]\s*\d{1,2}\s+(202\d)", text or "",
            flags=re.IGNORECASE)
        if m:
            try:
                datum = date(int(m.group(3)),
                             _MESICE_EN_PLNE[m.group(1).lower()],
                             int(m.group(2)))
            except ValueError:
                datum = None
            if datum and datum >= TODAY:
                return datum
    # Záloha jen když stránky mluví o stejném ročníku.
    if zaloha and any(zaloha[:4] in (t or "") for t in texty):
        datum = date.fromisoformat(zaloha)
        if datum >= TODAY:
            return datum
    return None


def _kapela_z_odkazu(text):
    """Známá kapela z textu odkazu v programu, jinak ''.

    Jméno musí být na začátku nebo na konci textu odkazu
    („blink-182 US Středa 2. 6.“, „PUNK Dropkick Murphys“),
    aby se nechytaly náhodné zmínky uprostřed vět."""
    norm = _normalizuj_text(text)
    norm = re.sub(r"\s+", " ", norm).strip(" ☆★·|-–—")
    pismeno = r"[a-z0-9]"
    nejlepsi = ""
    for klic, zobrazene in _festival_kapely().items():
        if len(klic) <= len(_normalizuj_text(nejlepsi)):
            continue
        if re.match(rf"{re.escape(klic)}(?![a-z0-9])", norm) or \
                re.search(rf"(?<![a-z0-9]){re.escape(klic)}$", norm):
            nejlepsi = zobrazene
    return nejlepsi


def zkontroluj_ceske_festivaly():
    vysledky = {}
    for festival in CESKE_FESTIVALY:
        # Ročník v URL (Mighty Sounds): zkus letošní i příští rok,
        # platný je ten s budoucím termínem a kapelami v programu.
        roky = [TODAY.year, TODAY.year + 1] \
            if any("{rok}" in u for u in festival["program"]) \
            else [TODAY.year]
        zaznamy_festivalu = []
        for rok in roky:
            stranky = []  # (url, soup, text)
            for url_vzor in festival["program"]:
                url = url_vzor.format(rok=rok)
                try:
                    resp = stahni(url, timeout=20, pokusu=2)
                except Exception as e:
                    print(f"  [{festival['nazev']} program selhal]: {e}")
                    continue
                soup = BeautifulSoup(resp.text, "html.parser")
                stranky.append((url, soup,
                                soup.get_text(" ", strip=True),
                                soup.get_text("\n", strip=True)))
            if not stranky:
                continue
            datum_texty = [t for _, _, t, _ in stranky]
            for url in festival["datum_stranky"]:
                if any(url == u for u, _, _, _ in stranky):
                    continue
                try:
                    resp = stahni(url, timeout=20, pokusu=2)
                    datum_texty.append(BeautifulSoup(
                        resp.text, "html.parser").get_text(
                        " ", strip=True))
                except Exception:
                    pass
            zacatek = _festival_datum(datum_texty, festival["zaloha"])
            if not zacatek:
                continue
            if any("{rok}" in u for u in festival["program"]) \
                    and zacatek.year != rok:
                continue  # program jiného ročníku než termín
            # Plakát festivalu z og:image programu.
            poster = ""
            for url, soup, _, _ in stranky:
                og = soup.find("meta", property="og:image")
                if og and og.get("content"):
                    poster = urljoin(url, og["content"].strip())
                    break
            kapely = {}  # slug -> (jméno, datum, url programu)
            if festival.get("dny_z_textu"):
                # Program po dnech: nadpis dne (Friday, June 4)
                # a pod ním jména kapel, každé na svém řádku.
                # Bereme jen známé kapely (přesná shoda řádku),
                # den platí do dalšího nadpisu.
                zname = _festival_kapely()
                if festival.get("odkazy"):
                    # Headlineři bývají obrázkové odkazy bez
                    # textu (Rock am Ring/im Park) – jméno je
                    # v adrese odkazu a pořadí odkazů je
                    # pořadí programu, headlineři první.
                    bez_znaku = {}
                    for klic, zobrazene in zname.items():
                        bez_znaku.setdefault(
                            re.sub(r"[^a-z0-9]", "", klic), zobrazene)
                    for url, soup, text, text_radky in stranky:
                        aktualni = zacatek
                        for el in soup.find_all(
                                ["h1", "h2", "h3", "h4", "a"]):
                            text_el = el.get_text(" ", strip=True)
                            den = _den_z_nadpisu(text_el, zacatek)
                            if den:
                                aktualni = den
                                continue
                            if el.name != "a":
                                continue
                            href = el.get("href") or ""
                            if not re.search(festival["odkazy"], href):
                                continue
                            slug_odkazu = href.rstrip("/").rsplit(
                                "/", 1)[-1]
                            jmeno = zname.get(
                                _normalizuj_text(text_el)) or \
                                bez_znaku.get(re.sub(
                                    r"[^a-z0-9]", "",
                                    _normalizuj_text(slug_odkazu)))
                            if jmeno:
                                kapely.setdefault(
                                    slug(jmeno),
                                    (jmeno, aktualni, url))
                for url, soup, text, text_radky in stranky:
                    aktualni = zacatek
                    posledni_kapela = None
                    for radek in text_radky.splitlines():
                        radek = radek.strip(" \t·|-–—")
                        if not radek:
                            continue
                        den = _den_z_nadpisu(radek, zacatek)
                        if den:
                            aktualni = den
                            if festival.get("den_po_kapele") \
                                    and posledni_kapela:
                                jmeno = posledni_kapela
                                kapely[slug(jmeno)] = (jmeno, den, url)
                            posledni_kapela = None
                            continue
                        klic = _normalizuj_text(radek)
                        if klic in zname:
                            kapely.setdefault(
                                slug(zname[klic]),
                                (zname[klic], aktualni, url))
                            posledni_kapela = zname[klic]
                        else:
                            posledni_kapela = None
                if len(kapely) < 3:
                    # Program bez dnů/jmen na řádcích (Wacken,
                    # Mystic): známé kapely z celého textu,
                    # datum = začátek festivalu.
                    kapely = {}
            for url, soup, text, text_radky in stranky:
                if kapely:
                    break
                if festival["odkazy"]:
                    kandidati = [
                        a.get_text(" ", strip=True)
                        for a in soup.find_all("a", href=True)
                        if re.search(festival["odkazy"], a["href"])]
                else:
                    kandidati = None
                if kandidati is None:
                    for kapela in _kapely_z_textu(text):
                        kapely.setdefault(
                            slug(kapela), (kapela, zacatek, url))
                    continue
                for text_odkazu in kandidati:
                    kapela = _kapela_z_odkazu(text_odkazu)
                    if not kapela:
                        continue
                    datum = zacatek
                    if festival.get("den_kapely"):
                        # „Faith No More US Čtvrtek 3. 6.“ – den
                        # vystoupení v rámci festivalu.
                        m = re.search(r"(\d{1,2})\.\s*(\d{1,2})\.\s*$",
                                      text_odkazu)
                        if m:
                            try:
                                den = date(zacatek.year,
                                           int(m.group(2)),
                                           int(m.group(1)))
                            except ValueError:
                                den = None
                            if den and abs((den - zacatek).days) <= 7:
                                datum = den
                    kapely.setdefault(slug(kapela),
                                      (kapela, datum, url))
            for kapela, datum, url in kapely.values():
                zaznamy_festivalu.append(zaznam(
                    kapela,
                    f"{kapela} – {festival['nazev']} {datum.year}",
                    festival["venue"], festival["city"],
                    festival.get("country", "CZ"),
                    datum.isoformat(),
                    odhadni_zanr(kapela) or festival["zanr"],
                    "Festivaly", url, festival["ticket"],
                    festival["seller"], poster,
                    festival=f"{festival['nazev']} festival",
                    festival_program=festival["program_url"].format(
                        rok=datum.year)))
            if zaznamy_festivalu:
                break
        for zaz in zaznamy_festivalu:
            vysledky[(slug(zaz["band"]), zaz["date"],
                      slug(zaz["city"]))] = zaz
        print(f"[{festival['nazev']}: {len(zaznamy_festivalu)} "
              f"známých kapel z programu]")
    vysledky = _jen_headlineri(list(vysledky.values()))
    print(f"[Festivaly: {len(vysledky)} koncertů]")
    return vysledky


ZDROJE = [
    ("Hudební magazíny", zkontroluj_magaziny),
    ("Ticketportal", zkontroluj_ticketportal),
    ("Ticketportal SK", zkontroluj_ticketportal_sk),
    ("Predpredaj.sk", zkontroluj_predpredaj),
    ("GOPASS Arena", zkontroluj_gopass_arena),
    ("Wiener Stadthalle", zkontroluj_wiener_stadthalle),
    ("eBilet.pl", zkontroluj_ebilet),
    ("Sono Centrum", zkontroluj_sono),
    ("Forum Karlín", zkontroluj_forum_karlin),
    ("T ARENA", zkontroluj_t_arena),
    ("O2 arena", zkontroluj_o2),
    ("Songkick", zkontroluj_songkick),
    ("Live Nation", zkontroluj_livenation),
    ("Live Nation", zkontroluj_livenation_whatsnew),
    ("Ticketmaster", zkontroluj_ticketmaster_api),
    ("Ticketmaster", zkontroluj_ticketmaster_web),
    ("GoOut", zkontroluj_goout),
    ("Bandsintown", zkontroluj_bandsintown_api),
    ("Pragokoncert festivaly", zkontroluj_pragokoncert_festivaly),
    ("Festivaly", zkontroluj_ceske_festivaly),
]
# Rychlý režim každé 2 hodiny: jen čerstvé a levné zdroje.
# Songkick (hluboký výpis podle data koncertu) a programy sálů
# jedou jen ve full režimu (ráno v 7:00); jejich data mezitím drží pojistka.
RYCHLE_ZDROJE = {"Hudební magazíny", "Ticketportal",
                 "Ticketportal SK", "Predpredaj.sk", "O2 arena",
                 "GOPASS Arena", "Wiener Stadthalle", "eBilet.pl",
                 "Live Nation", "Ticketmaster", "GoOut", "Bandsintown"}


def odesli_ntfy(nove):
    if not nove or not NTFY_ENABLED:
        if nove and not NTFY_ENABLED:
            print("[ntfy vypnuto přes GIGRADAR_NTFY=0]")
        return
    # Nejdřív mega, pak světové/domácí hvězdy, pak zbytek.
    nove = sorted(nove, key=lambda a: (
        not a.get("isMega"), not a.get("isBigStar"),
        not a.get("isDomesticStar"), a.get("date") or "9999"))
    nadpis = f"GigRadar: {len(nove)} nových koncertů"
    radky = []
    for a in nove[:6]:
        radek = (f"• {'🔥 ' if a.get('isMega') else ''}{a['band']} – "
                 f"{a['venue']} ({a['city']}) {a['date']}")
        predprodej = a.get("presaleStart") or a.get("saleStart") or ""
        if predprodej and predprodej >= TODAY.isoformat():
            radek += f" | předprodej/prodej od {predprodej}"
        radky.append(radek.rstrip())
    zprava = "\n".join(radky)
    if len(nove) > 6:
        zprava += f"\n... a dalších {len(nove) - 6} v aplikaci."
    try:
        requests.post(
            f"https://ntfy.sh/{NTFY_TOPIC}",
            data=zprava.encode("utf-8"),
            headers={"Title": nadpis.encode("utf-8"), "Priority": "high",
                     "Tags": "guitar,loudspeaker",
                     "Click": "https://bublik18.github.io/"
                              "bubluv-hlidac-koncertu/"},
            timeout=10)
        print("Push notifikace přes ntfy odeslána.")
    except Exception as e:
        print(f"[Chyba ntfy]: {e}")


def main():
    print("=== START SBĚRU BUDOUCÍCH KONCERTŮ ===")
    stare, mel_predchozi = nacti_predchozi()

    nalezene = []
    vysledky_zdroju = {}
    print(f"[Režim: {REZIM}]")
    for nazev, funkce in ZDROJE:
        if REZIM == "fast" and nazev not in RYCHLE_ZDROJE:
            vysledky_zdroju.setdefault(nazev, [])
            continue
        try:
            vysledek = funkce()
        except Exception as e:
            print(f"[{nazev} selhalo]: {e} (ostatní zdroje jedou dál)")
            vysledek = []
        # Zúžení na známé kapely a větší sály (střední přísnost)
        # hned u zdroje: pojistka proti výpadku pak porovnává
        # filtrované počty s filtrovanými a vyřazené koncerty
        # nikdy nevyskočí jako novinky / push.
        pred_filtrem = len(vysledek)
        vysledek = [a for a in vysledek if projde_filtrem(a)]
        if pred_filtrem != len(vysledek):
            print(f"[{nazev}: filtr známých kapel a větších sálů "
                  f"{pred_filtrem} -> {len(vysledek)}]")
        vysledky_zdroju.setdefault(nazev, []).extend(vysledek)
        nalezene.extend(vysledek)

    # Pojistka proti výpadku zdroje: když zdroj vrátí 0 (typicky
    # Songkick blokuje IP GitHub Actions), NEPŘEPISUJ jeho staré
    # budoucí koncerty prázdnem – zachovej je z předchozího souboru.
    # Bez tohohle spadl počet z 267 na 58 během jednoho běhu.
    # Zachované záznamy nejsou nové a žánr se jim přepočítá novým
    # klasifikátorem (starý hádaný "Rock" tak zmizí i z nich).
    def zdroj_zaznamu(zaznam_stary):
        jmeno = zaznam_stary.get("sourceName", "")
        for nazev, _ in ZDROJE:
            if jmeno == nazev or (nazev == "Hudební magazíny" and jmeno in
                                  {w["name"] for w in CZ_HUDOBNI_WEBY}):
                return nazev
            if nazev == "Festivaly" and jmeno in (
                    "České festivaly", "Zahraniční festivaly"):
                return nazev
        return jmeno

    # Částečný výpadek: zdroj jako celek žije, ale jedno město
    # vypadlo (13. 12. 2026 Songkick Praha/Berlín/Vídeň = 0, zbytek
    # jel, a data spadla z 293 na 214). Proto se počítá po
    # skupinách (zdroj + země + město): když skupina vrátí míň
    # než polovinu budoucích koncertů než minule (a bylo jich
    # aspoň 5), chybějící staré záznamy se podrží.
    def skupina(zaznam_x):
        return (zdroj_zaznamu(zaznam_x), zaznam_x.get("country", ""),
                normalizuj_mesto(zaznam_x.get("city", "")))

    stare_pocty, nove_pocty = {}, {}
    for stary in stare.values():
        if stary.get("date") and stary["date"] >= TODAY.isoformat():
            k = skupina(stary)
            stare_pocty[k] = stare_pocty.get(k, 0) + 1
    for nazev, vysledek in vysledky_zdroju.items():
        for akce in vysledek:
            k = skupina(akce)
            nove_pocty[k] = nove_pocty.get(k, 0) + 1
    vypadle_skupiny = {
        k for k, pocet in stare_pocty.items()
        if pocet >= 5 and nove_pocty.get(k, 0) * 2 < pocet}
    if vypadle_skupiny:
        print("[Pojistka: částečný výpadek skupin "
              f"{sorted(vypadle_skupiny)} – chybějící staré koncerty "
              "se podrží.]")

    zachovane = 0
    for stary in stare.values():
        if not stary.get("date") or stary["date"] < TODAY.isoformat():
            continue
        nazev_zdroje = zdroj_zaznamu(stary)
        if vysledky_zdroju.get(nazev_zdroje) and \
                skupina(stary) not in vypadle_skupiny:
            continue  # zdroj i skupina žijí, čerstvá data platí
        kopie = dict(stary)
        kopie["genre"] = odhadni_zanr(
            f"{kopie.get('band', '')} {kopie.get('title', '')}") \
            if kopie.get("sourceName") != "Songkick" else kopie.get("genre", "")
        kopie["stale"] = True
        if not projde_filtrem(kopie):
            continue  # starý záznam, který by dnes filtrem neprošel
        nalezene.append(kopie)
        zachovane += 1
    if zachovane:
        print(f"[Pojistka: zachováno {zachovane} koncertů ze zdrojů/"
              "skupin, které tentokrát vrátily 0 nebo míň než "
              "polovinu.]")

    # Deduplikace: stejná kapela + datum + město = jeden záznam,
    # přednost má ten s odkazem na prodejce a obrázkem.
    unikatni = {}
    for akce in nalezene:
        # I zachované staré záznamy (pojistka proti výpadku) můžou
        # mít město s balastem z dřívějšího běhu – vyčisti před
        # deduplikací, ať se „Prague Doors: …“ a „Praha“ slijí.
        akce["city"] = normalizuj_mesto(akce.get("city", ""))
        if akce["date"] and akce["date"] < TODAY.isoformat():
            continue  # jen budoucí
        jadro = re.split(r"\s*\*\s*|\s+feat\.?\s+|\s+ft\.?\s+",
                         akce["band"], flags=re.IGNORECASE)[0]
        klic = (slug(jadro), akce["date"], slug(akce["city"]))
        puvodni = unikatni.get(klic)
        if puvodni is None:
            # Stejný koncert z jiného zdroje pod delším názvem
            # (např. „MIKA“ z Live Nation vs „MIKA LIVE IN CARTOON
            # MOTION“ z programu T ARENY): stejné datum a město a
            # jedno jméno je začátkem druhého = duplicita.
            moje = slug(jadro)
            for k2, a2 in unikatni.items():
                # Datum musí sedět a buď město, nebo sál (město
                # umí přijít i jako „Brno Doors: 6:30 PM…“).
                if k2[1] != klic[1] or len(moje) < 3 or len(k2[0]) < 3:
                    continue
                if k2[2] != klic[2] and slug(a2.get("venue", "")) != \
                        slug(akce.get("venue", "")):
                    continue
                if moje.startswith(k2[0]) or k2[0].startswith(moje) \
                        or podobny_nazev(akce.get("band", ""),
                                         a2.get("band", "")) \
                        or podobny_nazev(akce.get("title", ""),
                                         a2.get("title", "")):
                    klic, puvodni = k2, a2
                    break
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
                vitez, porazeny = akce, puvodni
            else:
                vitez, porazeny = puvodni, akce
            for pole in ("poster", "genre", "announcedAt",
                         "presaleStart", "saleStart", "festival"):
                if not vitez.get(pole) and porazeny.get(pole):
                    vitez[pole] = porazeny[pole]
            # Zrušení/přesunutí z kteréhokoli zdroje platí,
            # i když vítězný záznam je z jiného zdroje.
            if porazeny.get("cancelled") and not vitez.get("cancelled"):
                vitez["cancelled"] = True
                vitez["postponed"] = False
                vitez["status"] = "cancelled"
            elif porazeny.get("postponed") and \
                    not vitez.get("cancelled") and \
                    not vitez.get("postponed"):
                vitez["postponed"] = True
                vitez["status"] = "postponed"
                vitez["newDate"] = porazeny.get("newDate") or \
                    vitez.get("newDate") or ""

    for akce in unikatni.values():
        dopln_pole(akce)

    # Chybějící plakát doplň z jiného termínu téže kapely
    # (turné má stejný plakát; např. VESNA Hodonín, Dream
    # Theater Lodž, BEN CRISTOVAO Praha). U Manowar uprav_poster
    # vždy dosadí současnou fotku bez Karla Logana.
    plakaty_kapel = {}
    for akce in unikatni.values():
        if akce.get("poster"):
            jadro = re.split(r"\s*\*\s*|\s+feat\.?\s+|\s+ft\.?\s+|"
                             r"\s*[:–-]\s+|\s+\+\s+", akce.get("band", ""),
                             flags=re.IGNORECASE)[0]
            plakaty_kapel.setdefault(slug(jadro), akce["poster"])
    for akce in unikatni.values():
        if not akce.get("poster"):
            jadro = re.split(r"\s*\*\s*|\s+feat\.?\s+|\s+ft\.?\s+|"
                             r"\s*[:–-]\s+|\s+\+\s+", akce.get("band", ""),
                             flags=re.IGNORECASE)[0]
            klic = slug(jadro)
            plakat = plakaty_kapel.get(klic, "")
            if not plakat and len(klic) >= 5:
                # Jiný termín téže kapely pod delším názvem
                # (Dalibor Janda vs „DALIBOR JANDA s kapelou
                # Prototyp na zámku“): plakát se převezme i při
                # shodě začátku jména, jinak fotka chybí
                # (Jean 18. 12. 2026).
                for k2, p2 in plakaty_kapel.items():
                    if k2.startswith(klic + "-") or \
                            klic.startswith(k2 + "-"):
                        plakat = p2
                        break
            akce["poster"] = uprav_poster(akce.get("band", ""), plakat)

    # Zrušené/přesunuté označit (nemazat) podle Ticketportal
    # stránky Změny a zrušení + ručního seznamu.
    try:
        pocet_zmen = oznac_zrusene(list(unikatni.values()),
                                   nacti_zmeny())
        if pocet_zmen:
            print(f"[Zrušené/přesunuté označeno: {pocet_zmen} "
                  "koncertů (zůstávají v seznamu).]")
    except Exception as e:
        print(f"[Označení zrušených selhalo]: {e}")

    # Pojistka filtru i po deduplikaci (kdyby se záznam dostal
    # do dat jinou cestou): vyřazené koncerty se do novinek
    # a pushů nedostanou.
    unikatni = {k: a for k, a in unikatni.items() if projde_filtrem(a)}

    # Novinka se pozná podle stabilní identity koncertu
    # (kapela + datum + město), NE podle id – id obsahuje zdroj,
    # takže stejný koncert nejdřív ze Songkicka a pak z O2 areny
    # by vypadal jako nový a poslal falešný push.
    def identita(akce_x):
        jadro = re.split(r"\s*\*\s*|\s+feat\.?\s+|\s+ft\.?\s+",
                         akce_x.get("band", ""), flags=re.IGNORECASE)[0]
        return (slug(jadro), akce_x.get("date", ""),
                slug(normalizuj_mesto(akce_x.get("city", ""))))

    stare_podle_identity = {}
    for stary in stare.values():
        stare_podle_identity.setdefault(identita(stary), stary)

    nove = []
    for akce in unikatni.values():
        stary = stare_podle_identity.get(identita(akce)) or stare.get(
            akce["id"])
        # Nové = nebylo v předchozím souboru. Při úplně prvním běhu
        # (žádný předchozí soubor) neoznačuj vše jako nové a neposílej push.
        akce["isNew"] = bool(mel_predchozi and stary is None)
        # Staré oznámení (zdroj ho vydal před >30 dny, jen jsme ho
        # dosud neměli) není čerstvá novinka – koncert přidáme,
        # ale bez červeného označení a bez pushu.
        oznamen = akce.get("announcedAt") or ""
        if akce["isNew"] and oznamen:
            try:
                if (TODAY - date.fromisoformat(oznamen)).days > 30:
                    akce["isNew"] = False
            except ValueError:
                pass
        # addedAt: kdy se koncert poprvé objevil (pro záložku Novinky).
        if stary is not None:
            akce["addedAt"] = stary.get("addedAt") or ""
            # Fotka, kterou zdroj přestal dodávat, se nemaže –
            # včerejší plakát zůstává (Dalibor Janda měl fotku
            # jeden den a druhý den ne, Jean 18. 12. 2026).
            if not akce.get("poster") and stary.get("poster"):
                akce["poster"] = uprav_poster(akce.get("band", ""),
                                               stary["poster"])
            # Oznámení/předprodej si nech z čerstvějšího zdroje,
            # jinak zachovej staré.
            for pole in ("announcedAt", "presaleStart", "saleStart"):
                if not akce.get(pole):
                    akce[pole] = stary.get(pole, "")
        else:
            akce["addedAt"] = (TODAY.isoformat()
                               if mel_predchozi and akce["isNew"] else "")
        if akce["isNew"]:
            nove.append(akce)

    if len(nove) > 80:
        # Hromadný import (např. první běh po přidání nového zdroje):
        # stovky "nových" najednou nejsou novinky, jen první načtení.
        # Běžné koncerty neoznačuj červeně a neposílej push, ALE
        # mega/světové/domácí hvězdy ano – právě kvůli nim aplikace
        # existuje a čerstvé oznámení nesmí zapadnout v importu.
        def cerstve_oznamene(a):
            ozn = a.get("announcedAt") or ""
            try:
                return bool(ozn) and (TODAY - date.fromisoformat(ozn)).days <= 30
            except ValueError:
                return False
        prioritni = sorted(
            [a for a in nove
             if a.get("isMega") or a.get("isDomesticStar")
             or a.get("isBigStar") or cerstve_oznamene(a)],
            key=lambda a: (not a.get("isMega"),
                           not a.get("isDomesticStar"),
                           not a.get("isBigStar"),
                           a.get("date") or "9999"))[:30]
        print(f"[Hromadný import: {len(nove)} koncertů najednou – "
              f"jako novinky nechávám jen {len(prioritni)} prioritních.]")
        for akce in nove:
            if akce not in prioritni:
                akce["isNew"] = False
                akce["addedAt"] = ""
        nove = prioritni

    # Poslední pojistka před zápisem dat: Jiří Korn se
    # nikdy nesmí načíst jako megakapela Korn, ať záznam
    # přišel z kteréhokoli zdroje nebo ze starých dat.
    for akce in unikatni.values():
        if je_jiri_korn(akce.get("band", "")):
            akce["isMega"] = False
            akce["isBigStar"] = False
            akce["tier"] = "other"
            akce["genre"] = "Pop"
        # Starý odkaz na vstupenky Brutal Assaultu hází chybu 500;
        # festivaly se v rychlém režimu znovu nenačítají a pojistka
        # drží staré záznamy, takže odkaz přepiš při zápisu dat.
        for pole, hodnota in akce.items():
            if hodnota == "https://brutalassault.cz/cs/vstupenky":
                akce[pole] = "https://brutalassault.cz/cs/tickets"
        # Program festivalu i pro staré záznamy držené pojistkou,
        # festivaly se v rychlém režimu znovu nenačítají.
        if akce.get("isFestival") or akce.get("festival"):
            akce["festivalProgramUrl"] = festival_program_url(akce)
        # Oficiální logo festivalu i pro staré záznamy držené
        # pojistkou, jinak by na kartách zůstaly staré plakáty.
        logo = festival_logo(akce)
        if logo:
            akce["poster"] = logo

    # Festivaly: jen headlineři, nejvýš 3 kapely na festival
    # a den (Jean 19. 12. 2026). Platí i pro staré záznamy
    # držené pojistkou, jinak by všechny kapely zůstaly v datech
    # do ranního běhu.
    festivalove = [a for a in unikatni.values()
                   if a.get("isFestival") or a.get("festival")]
    if festivalove:
        nechane = {id(a) for a in _jen_headlineri(festivalove)}
        unikatni = {k: a for k, a in unikatni.items()
                    if not (a.get("isFestival") or a.get("festival"))
                    or id(a) in nechane}
        nove = [a for a in nove if id(a) in
                {id(x) for x in unikatni.values()}]

    # Vzestupně podle data, koncerty bez data na konec.
    serazene = sorted(unikatni.values(),
                      key=lambda x: (x["date"] or "9999-12-31", x["band"].lower()))
    vystup = {
        "updatedAt": datetime.now().strftime("%d.%m.%Y %H:%M"),
        "newCount": len(nove),
        "concerts": serazene,
        "znamiAuto": _auto_cache(),
    }
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(vystup, f, ensure_ascii=False, indent=2)

    print(f"=== HOTOVO: {len(serazene)} unikátních akcí, nových: {len(nove)} ===")
    odesli_ntfy([a for a in nove
                 if not a.get("cancelled") and not a.get("postponed")])


if __name__ == "__main__":
    main()
