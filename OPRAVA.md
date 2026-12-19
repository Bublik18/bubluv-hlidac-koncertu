# Oprava GigRadaru – 13. 12. 2026

## Co Jean přehraje na GitHubu (do kořene repozitáře)
1. `hlidac.py`
2. `index.html`
3. `koncerty.json` (293 koncertů – bez něj by se zahraniční koncerty
   po výpadku Songkicka samy nevrátily, na webu je teď jen 58)

POZOR (13. 12. 2026, čerstvost): `.github/workflows/hlidac.yml`
se tentokrát MĚNÍ (kontroly každé 2 hodiny) – přehrát do
`.github/workflows/` v repozitáři, jinak zůstane starý režim
3× denně.

## Co bylo špatně
- Songkick odsud (z tohoto prostředí) funguje normálně (200, JSON-LD
  MusicEvent), ale z GitHub Actions zřejmě blokuje datacentrovou IP
  (403/429). Běh 13. 12. trval jen ~15 s a Songkick i většina magazínů
  vrátily 0.
- Hlavní chyba byla v hlidac.py: když zdroj vrátil 0, jeho staré
  koncerty se prostě smazaly. Proto počet spadl z 267 na 58.
- Žánr se u programů sálů hádal jako výchozí „Rock“, takže ve filtru
  Rock+Metal byla i Jitka Čvančarová. Navíc index.html pouštěl
  koncerty bez žánru žánrovým filtrem dál a zobrazoval je jako Rock.

## Co se změnilo
- **Pojistka proti výpadku:** zdroj, který vrátí 0, si zachová své
  budoucí koncerty z předchozího souboru (označené `stale`), místo
  aby zmizely. Ověřeno simulací úplného výpadku: 288 koncertů zůstalo.
- **Songkick odolněji:** plné prohlížečové hlavičky, session,
  opakování pokusů při 403/429/5xx s pauzami.
- **Záložní zdroj Live Nation PL + CZ:** velké koncerty z homepage
  a detailů (v testu PL 14, CZ 8). DE/AT homepage má data jen přes
  JS a SK doména neexistuje – pro ně drží data pojistka + Songkick,
  když projde. Eventim/Bandsintown/ConcertArchives vrací 403 i odsud.
- **Žánry bez hádání:** žánr jen ze známého interpreta v názvu nebo
  jasného žánrového slova v názvu/popisu detailu akce; jinak
  „žánr neuveden“ a koncert do žánrového filtru vůbec nepatří.
- **Světové hvězdy:** označení má koncert ve velké hale nad ~5000
  (O2 arena/universum, stadiony, open-air; Forum Karlín a Sono se
  jako velká hala nepočítají), nebo kapela z kurátorského seznamu
  světových jmen v kódu (rozšiřitelný) bez ohledu na sál.
  Tribute/revival kapely označení nedostanou.
- **index.html:** odstraněn filtr „Okolí do 20 km“ (tlačítko i logika),
  opraven žánrový filtr a zobrazení žánru, přidán potvrzovací dialog
  před odebráním kapely z oblíbených (ve všech 5 jazycích).

## Test (13. 12. 2026, ntfy vypnuté)
- Celkem **289 koncertů**: CZ 124, PL 100, DE 49, AT 11, SK 5.
- Žánry: Metal 105, Rock 85, Pop 41, Hip hop 34, neuveden 24.
- Sono Centrum: 37 koncertů, z toho Rock 8 + Metal 7 = 15 ve filtru
  Rock/Metal (Dire Straits Show, Deep Purple Tribute, U.D.O.,
  DUO JATEKOK, KAMELOT, IGORRR, Jelen, David Koller, Harlej,
  MASTODON, Mňága a Žďorp, Michal Prokop, TARJA, PURPENDICULAR,
  PARADISE LOST). Z filtru vypadly např. Jitka Čvančarová (Pop),
  Richard Müller (Pop), Ben Cristovao (Pop), Dan Bárta (Pop),
  IMT Smile (Pop), Jarek Nohavica (neuveden), Stella Cole (Pop),
  John Scofield (Pop), Jiří Krhut (neuveden).
- Světové označení v Sonu dostanou: U.D.O., KAMELOT, IGORRR,
  MASTODON, TARJA, PARADISE LOST. Nedostanou ho např. Harlej, Jelen,
  David Koller, Mňága, Michal Prokop ani tribute kapely.
  Ve Foru Karlín ho dostanou SUZI QUATRO, KALEO, Anthrax,
  MINISTRY, CANNIBAL CORPSE, MESHUGGAH; nedostanou Dalibor Janda,
  Tata Bojs, Vesna, Bonobo ad. (Forum už samo o sobě označení nedává).
- JS ověřeno přes `node --check`.

## Další úpravy 13. 12. 2026 (po Jeanových připomínkách)
- **Domácí hvězda:** nové pole `isDomesticStar` a zelený odznak
  „🏠 Domácí hvězda“ (překlady do 5 jazyků) pro české a slovenské
  top interprety – kurátorský rozšiřitelný seznam cca 50 jmen
  v hlidac.py (Kabát, Kryštof, Lucie, Chinaski, Mirai, Ewa Farna,
  Monkey Business, Harlej, Škwor, Jelen, Olympic, Tata Bojs,
  Horkýže Slíže, IMT Smile, No Name ad.). Tribute/revival odznak
  nedostanou. V datech má odznak 20 koncertů, např. Richard Müller,
  Dalibor Janda, Ben Cristovao, Dan Bárta, IMT Smile, Tata Bojs,
  Jarek Nohavica, Jelen, Vesna, David Koller, Harlej, Mňága a Žďorp,
  Michal Prokop, Calin & Viktor Sheen, Olympic, Meky Žbirka.
- **T ARENA Brno:** nová aréna na Výstavišti (kapacita až 12 500)
  je v seznamu velkých hal, takže její koncerty mají označení
  světové hvězdy / velké haly. Její program z t-arena.cz
  (/cs/program/hudba) jde číst přímo a je napojený jako zdroj:
  8 akcí (Grand Opening 8. 1. 2027, K-Pop Fever, Calin & Viktor
  Sheen 2×, Michael Lives Forever, Olympic, Mika 17. 11. 2027,
  Meky Žbirka). Vážná hudba, muzikály a country z jejího programu
  se vyřazují stejně jako jinde. Duplicita Mika z Live Nation vs
  program arény se slučuje.
- **Filtr města:** zvolené město platí vždy, i pro oblíbené kapely.
  Příčina chyby: oblíbené kapely obcházely filtr země i města,
  takže při volbě Brna zůstávaly pražské koncerty z Fora Karlín.
  Ověřeno na datech: celá ČR 117 koncertů, Brno 50 (jen Brno,
  Forum Karlín 0), Praha 60, Brno+Metal 15, Brno+festivaly 2.
  Žánr, země i ostatní filtry se po změně překreslují (renderAll);
  volba počtu položek 10/20/50 v této verzi není.
- **Vlastní město pryč:** přidávání „moje město“ odstraněno
  (UI i logika), seznam měst pro země zůstává.
- **Jedna kategorie kapel:** „Moje kapely“ a „Oblíbené kapely“
  sloučeny do jedné – Oblíbené kapely. Uložená data se migrují
  (starý seznam se sloučí, o žádnou kapelu uživatel nepřijde;
  odebrané pevné kapely si aplikace pamatuje). Přidávat jde dál
  vyhledáváním i hvězdičkou v seznamu koncertů. Kliknutí na kapelu
  v seznamu oblíbených otevře její internetové stránky (odkaz se
  ukládá do prohlížeče, když chybí, aplikace se na něj zeptá),
  odebrání je samostatné tlačítko „Odebrat kapelu“ s potvrzením.
  Překlady do 5 jazyků, JS ověřeno `node --check`.

## Test po úpravách (13. 12. 2026, ntfy vypnuté)
- Celkem **293 koncertů**: CZ 129, PL 99, DE 49, AT 11, SK 5.
- Z T ARENA 8 akcí, odznak Domácí hvězda má 20 koncertů.

## Návod aktualizován 13. 12. 2026
- Záložka Návod ve všech 5 jazycích (cs/sk/en/de/pl) odpovídá
  současnému stavu: město jen ze seznamu a změna města seznam hned
  přefiltruje, žánry bez hádání (koncert bez jasného žánru
  v žánrovém filtru není), označení 🌍 světová hvězda / velká hala
  (nad 5 000 nebo světová kapela ze seznamu, např. Mastodon v Sonu;
  Forum Karlín a Sono velké haly nejsou) a 🏠 domácí hvězda,
  jedna kategorie Oblíbené kapely (klik = stránky kapely, odebrání
  samostatným tlačítkem s potvrzením), kontroly 3× denně
  9/13/17, obrázky vždy, kontakt jeanbubla+gigradar@gmail.com,
  přidání ikony na plochu.
- V ntfy části návodu jsou klikací tlačítka na stažení aplikace:
  Android (Google Play, io.heckel.ntfy) a iPhone (App Store),
  ve všech jazycích; kanál bubluv-hlidac-koncertu zůstává
  v kopírovacím boxu.
- Ověřeno: `node --check` OK, v index.html nejsou zmínky
  o okolí 20 km ani o přidávání vlastního města.

## Filtr země bez výjimek 13. 12. 2026
- Jeanův problém: po přepnutí země na Slovensko zůstávaly v seznamu
  i české koncerty (např. Mastodon), protože oblíbené kapely
  obcházely filtr země. Nově zvolená země platí vždy bez výjimek,
  stejně jako město – ani pro oblíbené kapely, ani pro světové
  hvězdy. Stejně přísně se filtruje i seznam kapel z dat na
  záložce Kapely.
- Záložka Novinky používá stejnou filtrovací funkci
  (`filteredConcerts().filter(isRecent)`), takže se filtr země
  chová konzistentně i tam.
- Texty v aplikaci a návodu (5 jazyků) upraveny: už se netvrdí, že
  se oblíbené kapely hledají i v ostatních zemích.
- Ověřeno extrahovanou skutečnou funkcí v Node na koncerty.json
  (Mastodon v oblíbených): SK 5 koncertů, jen SK, Mastodon 0;
  CZ 129, jen CZ; Brno 55, jen Brno; DE 49, PL 99, AT 11, vždy jen
  zvolená země; Novinky při SK bez cizích koncertů.
  `node --check` OK.
- Jean přehraje na GitHub jen index.html (hlidac.py, koncerty.json
  ani workflow se nemění).

## Překlad názvů měst ve filtru 13. 12. 2026
- Jeanův problém: při německém jazyku a zemi Německo byl popisek
  „Land & Stadt“ německy, ale města ve filtru zůstávala česky
  (Berlín, Mnichov, Drážďany…), protože seznam měst je v kódu
  i v datech uložený česky a vypisoval se bez překladu.
- Nově se názvy měst zobrazují v jazyce aplikace (cs/sk/en/de/pl)
  přes mapu `CITY_NAMES_I18N` a funkci `cityLabel()` v index.html.
  Překládá se jen zobrazený text – interní hodnota filtru
  (`opt.value`, klíč města z dat) se nemění, takže filtrování
  dál porovnává původní hodnoty. Město bez ustáleného názvu
  v daném jazyce zůstává v původní podobě (např. Frankfurt,
  Innsbruck, Baden). Seznam měst se řadí podle zobrazeného názvu.
- Příklady v němčině: Berlin, München, Dresden, Leipzig,
  Nürnberg, Hamburg, Köln (DE); Prag, Brünn, Pilsen, Olmütz (CZ);
  Warschau, Krakau, Breslau, Danzig (PL); Wien, Linz, Graz,
  Salzburg (AT); Pressburg, Kaschau (SK). V polštině např.
  Monachium, Drezno, Praga, Wiedeń; v angličtině Munich, Prague,
  Warsaw, Vienna.
- Přeložené město se ukazuje i na kartě koncertu a v měsíčním
  kalendáři. Varianty názvů z dat (Prague, Warsaw, Kraków, Wien…)
  míří na stejný překlad jako český klíč.
- Ostatní popisky filtrů zkontrolovány ve všech 5 jazycích:
  země se nově v selectu zobrazují celým názvem v jazyce aplikace
  (např. de: Tschechien, Slowakei, Deutschland, Polen,
  Österreich; hodnoty CS/SK/DE/PL/AT se nemění), volba
  „Město (celá republika)“ i tlačítka Jen festivaly / Hledat
  pouze oblíbené už přeložené byly, názvy žánrů (Rock, Metal,
  Pop, Rap, Hip hop) jsou ve všech jazycích stejné. Navíc
  přeložen text „žánr neuveden“ na kartě koncertu a odznak NOVÉ.
- Ověřeno extrahovanými funkcemi v Node na koncerty.json:
  seznamy měst pro DE i CZ (a SK/PL/AT) ve všech 5 jazycích,
  hodnoty filtru beze změny; `node --check` OK.
- Jean přehraje na GitHub jen index.html (hlidac.py, koncerty.json
  ani workflow se nemění).

## Předvyplněné oficiální stránky kapel (13. 12. 2026)

- Jean čekal, že po kliknutí na oblíbenou kapelu už tam odkaz
  na oficiální stránky bude – dosud se aplikace při chybějícím
  odkazu ptala uživatele.
- Nová mapa `BAND_WEBSITES` v index.html: **190 kapel** má
  předvyplněný oficiální web – pevný seznam (Monkey Business,
  Judas Priest, Kabát), domácí hvězdy a světové kapely ze
  seznamů v hlidac.py. Příklady: kabat.cz, krystof.net,
  monkeybusiness.cz, ewafarna.cz, ironmaiden.com,
  judaspriest.com, mastodonrocks.com, metallica.com,
  nightwish.com, sabaton.net.
- Adresy ověřené 13. 12. 2026 přímým dotazem na doménu;
  nefunkční, zaparkované nebo nejisté adresy schválně chybí
  (např. Elán, Richard Müller, Turbo, Kreyson, Calin, Rytmus),
  raději žádný odkaz než špatný.
- Kliknutí na oblíbenou kapelu: nejdřív odkaz uložený
  uživatelem, jinak předvyplněný oficiální web, a teprve když
  není ani ten, aplikace se zeptá jako dosud. Jméno se hledá
  bez diakritiky a velikosti písmen, u složených názvů
  (Calin & Viktor Sheen, Lucie Bílá vs. Lucie) vyhrává
  nejdelší shoda.
- Návod ve všech 5 jazycích upraven: u známých kapel je odkaz
  předvyplněný.
- Ověřeno v Node na vzorových jménech (Kabát, MASTODON,
  Kryštof, Lucie Bílá, Mötley Crüe, AC/DC…), `node --check` OK.
- Jean přehraje na GitHub jen index.html; finální verze se
  zatím nedělá, jen se sbírají opravy.

## Nesmyslná města ve filtru (13. 12. 2026)

- Jeanův screenshot: ve filtru města pro Česko byly kromě měst
  i položky „Prague Doors: 6:30 PM Show: 8:00 PM“ apod.
  Příčina: Live Nation detail – regex v `zkontroluj_livenation()`
  bral město z textu stránky a za městem zůstal balast
  („Doors: … Show: …“, v Polsku „Tickets Line-Up Disabled
  access“). V datech bylo 16 takových záznamů (CZ i PL),
  navíc varianty Prague/Lódz místo Praha/Lodž.
- hlidac.py: nová `normalizuj_mesto()` – odřízne balast za
  městem (Doors/Show/Tickets/Line-Up/…), časy a sjednotí
  cizí varianty na kanonický český název (Prague -> Praha,
  Kraków -> Krakov, Lódz -> Lodž, Wien -> Vídeň…). Volá se
  v `zaznam()`, v `dopln_pole()` i před deduplikací v `main()`,
  takže se vyčistí i zachované staré záznamy z pojistky
  proti výpadku zdroje.
- index.html: seznam měst ve filtru je omezený na známá města
  dané země (`KNOWN_CITIES`: seznam největších měst + menší
  místa z dat, např. Prostějov, Slavkov u Brna, Gliwice,
  Baden). `normalizeCityName()` dělá stejnou normalizaci i
  v prohlížeči (filtr, karta koncertu, kalendář), takže ani
  stará data s balastem filtr nerozbijí; uložená neznámá
  volba města se zahodí na celou zemi.
- koncerty.json vyčištěn skriptem přes `normalizuj_mesto()`
  (16 záznamů opraveno, celkem dál 293, žádné duplicity).
  Města v datech: CZ Praha 68, Brno 55, Ostrava 2, Prostějov,
  Velké Meziříčí, Sudoměřice, Slavkov u Brna; PL Varšava 49,
  Krakov 44, Lodž 4, Vratislav, Gliwice; DE Berlín/Mnichov;
  AT Vídeň/Baden; SK Bratislava.
- Ověřeno v Node extrahovanými skutečnými funkcemi
  z index.html (i s uměle vloženými špinavými hodnotami):
  filtr pro Česko = celá země, Brno, Hradec Králové, Jihlava,
  Olomouc, Ostrava, Pardubice, Plzeň, Praha (jednou),
  Prostějov, Slavkov u Brna, Sudoměřice, Velké Meziříčí.
  `node --check` OK.
- Jean přehraje na GitHub hlidac.py, index.html a koncerty.json;
  workflow se nemění.

## 🔥 Mega koncert (13. 12. 2026)
- Jeanovo zadání: jen úplně největší mega hvězdy, zhruba
  první patnáctka v každém žánru, se ukazují ze VŠECH zemí,
  i když má zakliknutou jinou zemi. Ostatní koncerty včetně
  běžných světových kapel (Mastodon) platí jen pro zvolenou
  zemi. Symbol 🔥 si Jean vybral sám.
- hlidac.py: kurátorský rozšiřitelný seznam `MEGA_HVEZDY`
  (~15 jmen na žánr: rock AC/DC, Rolling Stones, Guns N'
  Roses…; metal Metallica, Iron Maiden, Rammstein…; pop
  Taylor Swift, Ed Sheeran, Coldplay…; rap/hip hop Eminem,
  Jay-Z, Kendrick Lamar…), nové pole `isMega` v datech
  (`je_mega()` v `dopln_pole()`). Tribute/revival/relived
  označení nedostanou, jméno se hledá jako celé slovo/fráze;
  „Pink“ jen jako celé jméno, aby nechytalo The Australian
  Pink Floyd Show.
- index.html: oranžový odznak „🔥 Mega koncert“ na kartě
  (překlady do 5 jazyků), odlišený od světové i domácí
  hvězdy. Filtr: mega koncerty procházejí filtrem země
  i města vždy (ze všech 5 zemí, i při zvoleném Brně),
  ostatní filtry (žánr, oblíbené, festivaly) pro ně platí
  dál. Novinky používají stejnou funkci, chovají se stejně.
  Návod ve všech 5 jazycích o mega koncertech doplněn.
- Data: koncerty.json přegenerován přes `dopln_pole()`
  (ntfy vypnuté), celkem dál 293. Mega koncerty v datech: 3
  – Five Finger Death Punch (31. 1. 2027, Praha, O2 arena),
  Megadeth (2. 4. 2027, Krakov, TAURON Arena), Sabaton
  (4. 5. 2027, Bratislava, Tipos Aréna).
- Ověřeno v Node extrahovanou skutečnou `filteredConcerts()`
  (Mastodon nastavený jako oblíbený): při CZ se ukážou mega
  z PL i SK (131 = 129 CZ + Megadeth + Sabaton), běžné
  zahraniční ne; při SK Mastodon 0; při Brně mega ze
  zahraničí ano; při žánru Pop mega metal ne. `node --check`
  OK.
- Jean přehraje na GitHub hlidac.py, index.html a
  koncerty.json; workflow se nemění.

## Ochrana proti automatickému překladu prohlížeče (13. 12. 2026)
- Jeanovi Chrome automaticky překládal stránku do češtiny
  a komolil texty (Němec, Rako, Controllova), přestože
  aplikace má vlastní přepínač jazyků.
- index.html: `<html lang="cs" translate="no">`, meta
  `<meta name="google" content="notranslate" />` a
  `class="notranslate"` na `<body>`. Jazyk dokumentu dál
  nastavuje JS podle zvoleného jazyka aplikace
  (`document.documentElement.lang = state.lang`), ochrana
  proti překladu prohlížeče tím zůstává v platnosti.
- Jeanovi stačí na GitHub přehrát jen index.html;
  hlidac.py, koncerty.json ani workflow se nemění.

## Filtr města: jen osm největších měst (13. 12. 2026)
- Jean: v seznamu měst nechat jen osm největších, končit
  Prahou – menší města (Prostějov, Slavkov u Brna,
  Sudoměřice, Velké Meziříčí apod.) ve filtru nechce.
- index.html: `KNOWN_CITIES` = přesně osm měst ze seznamu
  `COUNTRIES` pro každou zemi, `populateCities()` už města
  z dat do filtru nepřidává. Koncerty z menších měst se dál
  ukazují při volbě celé země. Návod ve všech 5 jazycích
  upraven (osm největších měst + menší města při celé zemi).
- Ověřeno v Node: CZ/SK/DE/PL/AT mají ve filtru po 8
  městech; Česko = celá země, Brno, Hradec Králové,
  Jihlava, Olomouc, Ostrava, Pardubice, Plzeň, Praha.
  Prostějov, Slavkov u Brna, Sudoměřice, Velké Meziříčí,
  Gliwice i Baden jsou v datech, ale ve filtru ne.
  `node --check` OK.
- Jeanovi stačí na GitHub přehrát jen index.html;
  hlidac.py, koncerty.json ani workflow se nemění.

## Sabaton Praha + pojistka částečného výpadku (13. 12. 2026)
- Jean: Sabaton v Praze (2. 5. 2027, O2 arena, má lístky) se
  neukazoval ani v obyčejných, ani v mega koncertech.
- Příčina: Songkick Praha se četl jen 3 stránky (50/stránka),
  což sahalo do 19. 3. 2027; Sabaton 2. 5. 2027 byl až na
  5. stránce. Na Live Nation CZ Sabaton nebyl. Bratislava
  (4. 5. 2027) v datech byla, protože je míň hustá.
- Oprava 1: Songkick 10 stránek na město (prázdná stránka
  sběr ukončí), částečné selhání stránky nechá už sebrané.
- Oprava 2: nový zdroj O2 arena + O2 universum
  (o2arena.cz/events/, čitelný bez JS): 58 koncertů, přímý
  odkaz „Koupit vstupenku“ z detailu (Ticketportal/
  Ticketmaster). Vyřazení jen podle titulku – perex Sabatonu
  zmiňuje The Legendary Orchestra a „orchestr“ by ho vyřadil.
  Sport/stand-up/šlágr apod. ven přes O2_VYRADIT.
- Živá data po běhu 9:00 klesla 293 → 214: Songkick jako
  celek žil, ale Praha/Berlín/Vídeň vrátily 0, takže stará
  pojistka (jen zdroj = 0) nezabrala.
- Pojistka posílena na skupiny (zdroj + země + město):
  když skupina vrátí míň než polovinu budoucích koncertů
  než minule (a bylo jich aspoň 5), chybějící staré záznamy
  se podrží. Simulace na živém běhu: vypadlé skupiny přesně
  Songkick CZ Praha, DE Berlín, AT Vídeň, podrželo by se
  77 záznamů (214 + 77 ≈ původních 293 po deduplikaci).
- Lokální běh (ntfy vypnuté): 646 koncertů (CZ 215, DE 204,
  PL 139, AT 83, SK 5) – víc stránek Songkicku = víc dat.
  SABATON 2. 5. 2027 Praha O2 arena je v datech jako
  🔥 mega, odkaz Ticketportal. Mega celkem 7 (FFDP 4×,
  Megadeth Krakov, Sabaton Praha + Bratislava); One Vision
  of Queen už mega není.
- Jean přehraje na GitHub hlidac.py, index.html a
  koncerty.json; workflow se nemění.

## Seznam měst podle velikosti (13. 12. 2026)
- Jean: seznam měst ve filtru poskládat podle velikosti
  města, ne abecedně – je to přirozenější.
- index.html: stejných osm měst pro každou zemi, jen
  pořadí podle počtu obyvatel od největšího. CZ: Praha,
  Brno, Ostrava, Plzeň, Olomouc, Hradec Králové,
  Pardubice, Jihlava. SK: Bratislava, Košice, Prešov,
  Žilina, Nitra, Banská Bystrica, Trnava, Trenčín.
  DE: Berlín, Hamburk, Mnichov, Kolín nad Rýnem,
  Frankfurt, Lipsko, Drážďany, Norimberk. PL: Varšava,
  Krakov, Vratislav, Lodž, Poznaň, Gdaňsk, Štětín,
  Katovice. AT: Vídeň, Štýrský Hradec, Linec, Salcburk,
  Innsbruck, Klagenfurt, Sankt Pölten, Bregenz.
- `populateCities()` už seznam abecedně neřadí podle
  přeloženého názvu, takže pořadí podle velikosti platí
  ve všech jazycích aplikace. Návod ve všech 5 jazycích
  doplněn o řazení podle velikosti.
- Ověřeno v Node skutečnou `populateCities()` pro všech
  5 zemí v češtině, němčině a polštině; `node --check` OK.
- Jeanovi stačí na GitHub přehrát jen index.html.

## Tlačítko u oblíbených kapel: jen „Odebrat“ (13. 12. 2026)
- Jean: na tlačítko u oblíbených kapel dát jen „Odebrat“
  místo „Odebrat kapelu“.
- index.html: popisek zkrácen ve všech 5 jazycích
  (cs „Odebrat“, sk „Odobrať“, en „Remove“,
  de „Entfernen“, pl „Usuń“), včetně poznámky u oblíbených
  kapel a návodu ve všech jazycích. Potvrzovací dialog
  zůstal s plným textem.
- Jeanovi stačí na GitHub přehrát jen index.html.

## Stavový text pod tlačítkem Zkontrolovat (13. 12. 2026)
- Jean: pod tlačítkem Zkontrolovat se mu v češtině
  ukazovalo polsky „Sprawdzanie zakończone (569 wydarzeń)“.
- Příčina: `applyLanguageTexts()` stavový text přepisovala
  jen před první kontrolou (`dataset.hasChecked`). Jakmile
  kontrola doběhla, text zůstal v jazyce, ve kterém doběhla,
  a přepnutí jazyka aplikace ho nepřeložilo.
- Oprava: stav kontroly se drží jako druh + počet
  (`checkStatus`: idle / running / done / error) a text se
  vždy skládá podle aktuálního jazyka v `renderCheckStatus()`.
  `applyLanguageTexts()` ho překresluje při každém přepnutí
  jazyka, takže se přeloží i už dokončená kontrola, nejen
  nová. Přidán i chybový stav `statusError` ve všech
  5 jazycích – když se koncerty.json nenačte, ukáže se
  „Kontrola se nepodařila…“ místo „dokončena (0 akcí)“.
- Ověřeno v Node extrahovanými skutečnými funkcemi:
  kontrola doběhlá v polštině (569) se po přepnutí na
  češtinu ukáže jako „Kontrola dokončena (569 akcí)“;
  všechny 4 stavy ve všech 5 jazycích; `node --check` OK.
- Jeanovi stačí na GitHub přehrát jen index.html.

## Nejčerstvější oznámení koncertů (13. 12. 2026)
- Jeanův účel aplikace: upozornit na čerstvě oznámený koncert co
  nejrychleji, aby šly koupit nejlepší místa i v předprodeji
  (je členem klubu Live Nation, nákup před oficiálním prodejem).
  Oznámení staré měsíce už je k ničemu.
- **Bandsintown:** zahrnutý dosud nebyl a bez schválení být nemůže.
  Ověřeno 13. 12. 2026: API bez app_id vrací 401, s vymyšleným
  app_id 403, web blokuje Cloudflare. Legální cesta je jen požádat
  Bandsintown o vlastní app_id (písemný souhlas, pro umělce a
  organizace zastupující umělce). Kód je připravený: stačí app_id
  vložit do GitHub Secrets jako `BANDSINTOWN_APP_ID` a zdroj se
  sám zapne (mega + oblíbené kapely, filtr CZ/SK/AT/PL/DE).
- **Ticketmaster:** web výpis staví JavaScriptem, ale Discovery API
  je pro vývojáře zdarma (klíč po registraci na
  developer.ticketmaster.com, 5 000 dotazů denně). Kód je
  připravený: klíč do GitHub Secrets jako `TICKETMASTER_API_KEY`,
  zdroj se sám zapne. Ptá se na CZ/AT/DE/PL (SK API nenabízí),
  filtruje podle začátku prodeje za posledních 14 dní a ukládá
  data předprodejů (`presaleStart`/`saleStart`), která se ukazují
  na kartě koncertu a v push zprávě.
- **Songkick API:** nové klíče se pro hobby/nekomerční projekty
  neschvalují (partnerská smlouva a licenční poplatek), proto
  zůstává čtení veřejných stránek měst jako dosud.
- **Nový zdroj Ticketportal – tiskové zprávy**
  (ticketportal.cz/Articles/9, čitelné bez JS): oznámení koncertů
  a předprodejů přímo od prodejce, včetně data vydání
  (`announcedAt`). V testu 15 oznámení (mj. Sabaton Praha
  2. 5. 2027, Five Finger Death Punch, Škwor, Electric Callboy).
  Datum koncertu se bere aspoň 21 dní po vydání, aby se nezaměnilo
  s datem předprodeje.
- **Nový zdroj Live Nation DE/AT „What's new“:** oznámení a právě
  spuštěné prodeje pro Německo a Rakousko (dosud jen CZ/PL
  homepage). V testu 49 koncertů po deduplikaci (Bon Jovi Vídeň,
  Bruno Mars Vídeň, Backstreet Boys, Fall Out Boy…), země podle
  domény detailu, švýcarské termíny ven, žánr z kategorie.
- **GoOut/Ticketmaster web:** připojeny jako zdroje bez klíče
  (GoOut veřejný feeder, Ticketmaster web JSON-LD) – detail viz
  následující sekce. Eventim se z této sítě nenačetl (timeout).
- **Četnost kontrol:** jeden rytmus každé 2 hodiny přes den
  (7:00–21:00), zvláštní kontroly 9/13/17 zrušeny (Jean:
  stačí každé 2 hodiny). Ranní běh v 7:00 je režim full
  (všechny zdroje včetně hlubokého Songkicka), ostatní běhy
  režim fast (jen čerstvé/levné zdroje: magazíny, Ticketportal,
  Live Nation, O2 bez detailů, API). Songkick se ve fast režimu přeskočí – jeho výpis je
  řazený podle data koncertu, ne oznámení, a hluboký sběr je
  drahý; stará data podrží pojistka. Ruční spuštění = full.
  POZOR: tentokrát se mění i `.github/workflows/hlidac.yml`,
  Jean ho musí přehrát do `.github/workflows/` v repozitáři.
- **Poznání novinky opraveno:** novinka se pozná podle stabilní
  identity (kapela + datum + město), ne podle id se zdrojem –
  stejný koncert nejdřív ze Songkicka a pak z O2 areny už nepošle
  falešný push. Staré oznámení (vydané před >30 dny, jen jsme ho
  dosud neměli) se přidá bez červeného označení a bez pushu.
  Hromadný import (>80 nových najednou) dál nespamuje, ale
  mega/světové/domácí hvězdy z něj jako novinky projdou a push
  pošlou. Push je řazený mega → světové → domácí, ukazuje
  předprodej a kliknutím otevře aplikaci. Záložka Novinky je
  řazená od nejčerstvěji přidaných, ne podle data koncertu.
- Návod ve všech 5 jazycích aktualizován (četnost kontrol, zdroje,
  řazení novinek).

## Prodejci vstupenek jako zdroje koncertů (13. 12. 2026)
- Jeanovo zadání: Ticketportal, Ticketmaster a GoOut nemají být
  jen odkazy na nákup, ale i zdroje – oznámení se u prodejce
  objeví jako první a vstupenky rychle mizí. Ověřeno curl-em
  bez API klíče a bez JS, žádná captcha na výpisech.
- **Ticketmaster – PŘIPOJEN (web, bez klíče):** kategorie Hudba
  (id 10001) na ticketmaster.cz/.pl/.at má v HTML JSON-LD
  MusicEvent (název, datum, sál, město, obrázek, odkaz na
  vstupenky), 20 akcí/stránku, `?page=N` až do prázdné stránky
  (CZ ~24 stránek do října 2028). V testu CZ 105, PL 81, AT 24
  koncertů po filtru (známý žánr / mega / domácí / světová
  hvězda / velká hala; Fast Track a parkovací lístky ven).
  DE je čitelné stejně, ale objem je obrovský (stránka 20 sahá
  jen do února 2027), proto se nečte – Berlín/Mnichov kryje
  Songkick a Live Nation. SK doména z této sítě timeoutuje.
  Discovery API (klíč zdarma pro vývojáře, musel by si ho
  vytvořit Jean) zůstává volitelný doplněk s daty předprodejů,
  pro samotný sběr už potřeba není.
- **GoOut – PŘIPOJEN (feeder, bez klíče):** veřejný
  `goout.net/services/feeder/v1/events.json?source=<doména>
  &category=CONCERTS&locality=<CZ_PRAGUE|CZ_BRNO|CZ_OSTRAVA|
  CZ_PILSEN|SK_BRATISLAVA|PL_WARSAW>` vrací JSON s názvem,
  datem, sálem, městem, žánrovými tagy, obrázkem, odkazem a
  datem oznámení (`announcedAt`). Bez parametru source vrací
  401. Žánr se bere z tagů, klasika/folk/jazz/elektronika ven,
  rodičovské záznamy turné („various venues“) ven. V testu
  Praha 349, Brno 85, Ostrava 36, Plzeň 48, Bratislava 8,
  Varšava 2 koncertů.
- **Ticketportal – PŘIPOJEN částečně:** úplný výpis akcí se
  staví JavaScriptem (AJAX) a veřejné API nemá; detail akce
  čitelný je (mikrodata), ale bez výpisu není co procházet.
  Kryjí ho tiskové zprávy (oznámení při spuštění prodeje, viz
  výše) a přímý zdroj O2 arena/universum, kde Ticketportal
  velké pražské koncerty prodává.
- **Eventim – NEPŘIPOJEN:** eventim.cz i .de se z této sítě
  nenačetly (timeout, pravděpodobně ochrana proti robotům).
  Kdyby se z GitHub Actions načetl, šel by připojit stejně
  jako Ticketmaster; ověřit to odsud nejde.
- Celé výpisy Ticketmasteru a GoOutu jedou v režimu full
  (ráno v 7:00); ve fast režimu jedou jen první 3 stránky každého
  (čerstvé zdroje včetně Ticketportal tiskových zpráv), aby
  kontrola každé 2 hodiny nebyla drahá. Pojistka proti výpadku
  a deduplikace platí stejně jako pro ostatní zdroje.
- Test režimu fast (ntfy vypnuté): 2 min 8 s lokálně (většinu
  času berou timeouty magazínů přes zdejší proxy; na GitHubu
  bez proxy to bude rychlejší), 1184 koncertů po pojistce,
  žádné falešné novinky ze starých zdrojů.
- Lokální běh (ntfy vypnuté): **1190 unikátních koncertů**
  (CZ 643, DE 241, PL 186, AT 107, SK 13; podle zdroje po
  deduplikaci GoOut 459, Songkick 442, Ticketmaster 99,
  Live Nation 64, O2 arena 58, Sono 37, Forum Karlín 17,
  T ARENA 8, Ticketportal 5, Fakker! 1). Sabaton 2. 5. 2027
  Praha O2 arena je v datech jako 🔥 mega s odkazem na
  Ticketportal; Ticketmaster i GoOut ho mají také, deduplikace
  nechala záznam z O2 areny.

## Zúžení na známé kapely a větší sály (13. 12. 2026)
- Jean: 1100 koncertů je katastrofa, nikdo to nebude kontrolovat.
  Malé koncerty nechce – Kabinet Múz úplně ven, z Flédy jen
  opravdu dobrá kapela. Zvolil střední variantu: známé kapely
  plus střední sály.
- Filtr `projde_filtrem()` v hlidac.py běží hned u každého
  zdroje (pojistka proti výpadku porovnává filtrované počty
  s filtrovanými, vyřazené koncerty nikdy nevyskočí jako
  novinky/push) a pro jistotu i po deduplikaci:
  - Vždy projde: 🔥 mega, domácí hvězda, světová kapela,
    oblíbená kapela (Monkey Business, Judas Priest, Kabát)
    a koncert ve velké hale 5000+ (O2 arena/universum,
    T ARENA, stadiony, letiště).
  - Střední sál cca 1500–5000 (Sono, Forum Karlín, Roxy,
    Lucerna Velký sál, SaSaZu, Hala Vodova, Bobycentrum,
    Columbiahalle, Zenith, Muffathalle, Progresja, Stodoła,
    Palladium, Torwar, Arena Wien, Gasometer, Majestic
    Music Club apod. – seznam `STREDNI_SALY`): jen známá
    kapela z kurátorských seznamů `ZNAME_KAPELY`
    (cca 30–50 jmen na zemi + světová jména cca 20–25
    na žánr; světové/domácí/mega seznamy se počítají taky,
    široký žánrový seznam ZNAMI_INTERPRETI schválně ne).
  - Malý klub pod cca 1000 (Kabinet Múz, Fléda, Café V lese,
    Rock Café apod.) a neznámý sál: ven, ledaže mega/domácí/
    světová/oblíbená kapela. Známá kapela z oznámení bez
    uvedeného sálu projde. Tribute/revival známá kapela není.
  - Sály se porovnávají jako celá fráze bez diakritiky
    („Sport Arena“ není „T ARENA“, Stodoła = Stodola);
    Halle D ve Wiener Stadthalle je střední sál (~2000),
    ne velká hala.
- Data vyčištěna stejným filtrem (ntfy vypnuté, žádný nový
  sběr): **1190 -> 398 koncertů** (CZ 184, PL 91, DE 80,
  AT 39, SK 4; mega 20, domácí hvězdy 70). Kabinet Múz:
  26 koncertů vypadlo, zůstal jen Prago Union (domácí
  hvězda). Fléda: 11 vypadlo, zůstaly Monkey Business,
  Napalm Death a Katatonia. Sabaton 2. 5. 2027 Praha
  O2 arena i Bratislava a Mastodon v Sono Centru zůstávají.
- Návod ve všech 5 jazycích doplněn: hlídají se známé kapely
  a větší sály, malé klubové koncerty se schválně nezobrazují.
- Ověřeno: py_compile, node --check; simulace hlavního běhu
  s falešným zdrojem – malý klub a neznámá kapela ve středním
  sále ven, známá ve středním sále je novinka, opakovaný běh
  bez novinek a při výpadku zdroje pojistka podrží data
  bez falešných novinek.

## 🔥 Mega koncerty přes tlačítko (13. 12. 2026, změna zadání)

Záložka Mega se nedělá a návod zůstává spodní záložkou
(Novinky / Koncerty / Kapely / Návod). Mega koncerty řeší
jen tlačítko/přepínač „🔥 Mega ze zahraničí“ ve filtrech
v Koncertech, výchozí zapnuté, volba se pamatuje v prohlížeči.

Pravidlo v Koncertech: od každé mega kapely jen jeden termín.
Je-li termín ve zvolené zemi, ukáže se jen ten (přednost
zvolené město, pak nejblíž referenčnímu bodu, pak nejdřív).
Není-li ve zvolené zemi a tlačítko je zapnuté, ukáže se
nejbližší termín z okolní země. Blízkost: vzdálenost
(haversine) od zvoleného města, jinak od Brna pro CZ /
hlavního města zvolené země; souřadnice z koncertu, jinak
z města, jinak střed země; nesousední země má penalizaci
400 km, takže sousední země má přednost. Je-li tlačítko
vypnuté, cizí mega termíny se v Koncertech neukazují.
V Novinkách čerstvé mega ze všech zemí zůstávají kvůli
předprodeji. Návod ve všech 5 jazycích obsahuje větu:
pokud je tlačítko zapnuté, zobrazují se mega koncerty
v okolních zemích, pokud stejný koncert není ve tvé zemi
(v příslušném jazyce).

Ověřeno v Node na koncerty.json skutečnou funkcí
filteredConcerts(): CZ zapnuto – SABATON jen jednou
2. 5. 2027 Praha CZ, Five Finger Death Punch jen jednou
Praha, celkem 7 mega (po jednom na kapelu); PL zapnuto –
Sabaton jednou z Prahy (nejbližší, v Polsku nehraje),
Five Finger Death Punch polský termín Lodž; PL i CZ
vypnuto – žádné cizí mega v Koncertech; Novinky mají
všech 20 mega termínů. node --check OK.
Jean přehraje na GitHub jen index.html.

## Odstranění tlačítka „Jen festivaly“ (13. 12. 2026)

Jean: tlačítko „Jen festivaly“ odstranit; pokud se akce
odehrává na festivalu, má zůstat označená jako festival.

- Tlačítko/filtr „Jen festivaly“ je odstraněný z filtrů
  v Koncertech včetně funkce toggleOnlyFestivals, podmínky
  ve filteredConcerts(), výchozího stavu a překladů tlačítka
  ve všech 5 jazycích. Stará uložená volba onlyFestivals
  v prohlížeči se při načtení maže (delete saved.onlyFestivals),
  takže nic nerozbije a seznam už neovlivňuje.
- Festivalové akce dál mají na kartě odznak 🎪 Festival
  (polsky 🎪 Festiwal) přes isFestivalConcert() a
  tierBadgesHtml(); odznak existuje ve všech 5 jazycích.
  Samostatná sekce festivalů podle země v aplikaci není,
  takže nebylo co dalšího nechávat.
- Návod ve všech 5 jazycích už tlačítko „Jen festivaly“
  nezmiňuje a u označení koncertů říká, že akce na festivalu
  je na kartě označená odznakem festivalu.

Ověřeno v Node skutečnými funkcemi z index.html na
koncerty.json (398 koncertů): při CZ seznam 146 koncertů,
z toho 3 festivalové (Tři sestry Open air Tour 2027,
XIII. století, Hammerfall) a 143 nefestivalových; ani
uměle nastavená stará volba state.onlyFestivals=true seznam
nezměnila. Odznak festivalu ověřen pro cs/sk/en/de/pl.
node --check OK. Jean přehraje na GitHub jen index.html.

## Odbavení novinek (13. 12. 2026)

Jean: nové koncerty se v Novinkách načítaly při každém
načtení stránky a zůstávaly tam, nešly odbavit. Příčina:
isRecent() brala isNew / addedAt mladší 14 dní bez ohledu
na to, jestli už Jean novinku viděl.

- Každá karta v záložce Novinky má tlačítko „Odbaveno ✓“
  (sk Vybavené ✓, en Done ✓, de Erledigt ✓,
  pl Załatwione ✓). Po kliknutí novinka z Novinek zmizí
  a při dalším načtení se už neukáže.
- Odbavení se pamatuje v prohlížeči (state.dismissedNews
  v localStorage gigradar_state_v3) podle stabilní identity
  koncertu kapela+datum+město+země (bez diakritiky, bez
  přípony turné za dvojtečkou, město normalizované
  Prague -> Praha), ne podle id zdroje. Odbavená novinka
  se tedy nevrátí ani po změně zdroje/id.
- Počet „Nové akce (n)“ ukazuje jen neodbavené novinky
  (isRecent včetně kontroly odbavení). Červená tečka
  a odznak NOVÉ se po odbavení taky neukazují.
- Koncert po odbavení dál zůstává v záložce Koncerty,
  z dat se nic nemaže. Nově přidaný koncert po další
  kontrole se v Novinkách ukáže, dokud ho Jean neodbaví.
- Poznámka v Novinkách i návod ve všech 5 jazycích říkají,
  že novinky zůstávají, dokud je tlačítkem Odbaveno
  neodklikneš, pak už se znovu neukazují.

Ověřeno v Node simulací celého skriptu z index.html
s falešným DOM a localStorage: 2 novinky -> klik na
Odbaveno -> 1 novinka, počet Nové akce (2) -> (1),
v Koncertech dál 2 koncerty; po reloadu (nový kontext,
stejný localStorage) a stejném koncertu z jiného zdroje
s jiným id a variantou města Praha/Prague se odbavená
novinka nevrátila. node --check OK. Jean přehraje na
GitHub jen index.html.

## Přejmenování tlačítka v Novinkách (13. 12. 2026)

Jeanovi přišlo „Odbaveno“ divné, proto se tlačítko
v Novinkách přejmenovalo na „Beru na vědomí“
(sk Beriem na vedomie, en Got it, de Verstanden,
pl Rozumiem). Poznámka v Novinkách i návod ve všech
5 jazycích zmiňují tlačítko novým názvem. Funkce se
nemění: po kliknutí novinka z Novinek zmizí, po reloadu
se nevrátí a koncert dál zůstává v záložce Koncerty.
Jean přehraje na GitHub jen index.html.

## Nový vzhled podle návrhu 5 (13. 12. 2026)

Jean si vybral návrh 5 a řekl o něm, že je to pecka
a nádhera a takhle by to mělo vypadat. Vzhled
index.html je předělaný do oranžovo-černého
industriálního metalového stylu:

- černý kovový plech se škrábanci, nýty v rozích
  panelů a karet a oranžovými jiskrami na pozadí,
- oranžové šestihranné logo G, nadpis GIGRADAR
  a podnadpis Bublův hlídač koncertů,
- hranaté seříznuté panely, karty, tlačítka
  a záložky (clip-path), aktivní záložka oranžová
  s černým textem,
- větší plakáty koncertů v kovovém rámu,
- výrazné oranžové datum na samostatném řádku karty,
- odznak Mega koncert jako oranžová vlajka,
  mega karta má oranžový akcent a záři,
- tlačítko Vstupenky oranžové, velké, dobře
  trefitelné na mobilu (min. výška tlačítek
  44-52 px), písmo zvětšené a kontrast držený
  kvůli čitelnosti pro Jeana.

Funkce se nemění: záložky Novinky/Koncerty/Kapely/
Návod, tlačítko Mega ze zahraničí, Beru na vědomí
v Novinkách, žádné tlačítko Jen festivaly, odznak
festivalu, filtry země/město/žánry, oblíbené kapely,
návod v 5 jazycích, notranslate, plakáty zachované.
Ověřeno node --check a grepem klíčových prvků
(btnMegaAbroad, Beru na vědomí, festivalBadge,
notranslate, všechny čtyři záložky; btnOnlyFestivals
a Jen festivaly 0 výskytů). Jean přehraje na GitHub
jen index.html, workflow spouštět nemusí.

## Vzhled podle návrhu 5 podruhé, pořádně (13. 12. 2026)

Jean řekl, že první oranžovo-černá verze je odfláknutá,
vypadá úplně jinak než návrh 5 a nelíbí se mu. Vzhled
je proto předělaný znovu a co nejvěrněji návrhu, ne jen
barvami. Tlačítka a záložky jsou o něco menší, aby na
mobilu držela v jednom řádku jako na návrhu, ale pořád
dobře trefitelná (min. 44 px) a čitelná.

- Celá stránka je tmavý poškrábaný kovový plech (CSS
  gradienty + data-URI SVG šum, žádné externí obrázky)
  s oranžovými jiskrami a uhlíky a tmavými okraji.
- Hlavička je nýtovaný kovový panel: oranžové
  šestihranné logo G s tmavým středem a září, velký
  kovový nápis GIGRADAR, oranžový podnadpis.
  Nové akce a Zkontrolovat jsou v kompaktním proužku
  pod hlavičkou, ne ve dvou velkých řádcích.
- Záložky Novinky/Koncerty/Kapely/Návod jsou nově i
  nahoře pod hlavičkou jako zkosené kovové desky
  s ikonou a nýty, aktivní jasně oranžová s černým
  textem; spodní nýtovaná navigace zůstává a obě se
  synchronizují.
- Pod záložkami je proužek SEZNAM KONCERTŮ s počtem
  koncertů a tlačítkem Filtry / Řazení jako na návrhu.
  Filtry (žánry, země, město, oblíbené, Mega ze
  zahraničí) se otevírají tímto tlačítkem, takže první
  obrazovka patří koncertům; návod v 5 jazycích to
  zmiňuje.
- Karta koncertu: plakát vlevo (zhruba třetina šířky)
  ve vlastním těžkém kovovém rámu s rohovými plechy
  a nýty, vpravo oranžové datum ve zkoseném štítku
  i s dnem v týdnu (PÁ • 15. 11. 2025), název kapely,
  📍 město a sál, pod tím země/žánr/prodejce,
  odznaky a oranžové zkosené tlačítko VSTUPENKY →
  přes šířku sloupce. Bez plakátu je v rámu 🎸.
- Odznak MEGA KONCERT je oranžová vlajka přes levý
  horní roh karty s plamenem; ostatní odznaky
  (festival, světová kapela, domácí hvězda, oblíbená,
  nové) jsou kovové štítky ve stejném stylu.

Funkce se nemění: záložky, Mega ze zahraničí, Beru na
vědomí v Novinkách, žádné tlačítko Jen festivaly,
odznak festivalu, filtry země/město/žánry, oblíbené
kapely, návod v 5 jazycích, notranslate, plakáty
a odkazy na vstupenky. Ověřeno node --check, grepem
klíčových prvků a simulací celé aplikace v Node
(jsdom) s reálnými daty: 146 karet pro Česko, datum
s dnem v týdnu, mega vlajky, otevření filtrů,
přepínání horních i spodních záložek, Beru na vědomí
odebere novinku, němčina přeloží záložky, proužek
i tlačítko filtrů. Screenshot se v prostředí pořídit
nepodařilo (prohlížeč bez grafického výstupu), vzhled
je čistě CSS nad stávající strukturou. Jean přehraje
na GitHub jen index.html, workflow spouštět nemusí.

## Vzhled podle návrhu 5 potřetí: skutečné textury (13. 12. 2026)

Jean novou CSS verzi viděl a nelíbila se mu: s návrhem
to nemělo nic společného. Čisté CSS kovový plech
s nýty a jiskrami nenapodobí, proto má aplikace nově
skutečné obrázkové textury vygenerované podle návrhu 5
a logo G vyříznuté přímo z návrhu:

- `pozadi.jpg` – tmavý poškrábaný kovový plech
  s nýty, plechy přes sebe a oranžovými jiskrami,
  pozadí celé stránky.
- `panel.jpg` – stejný kov pro hlavičku, záložky,
  filtry, spodní navigaci a rám plakátu.
- `karta.jpg` – jiný výřez kovu pro karty koncertů.
- `oranzova.jpg` – oranžový kovový plech pro aktivní
  záložku, tlačítko Vstupenky, mega vlajku a vybrané
  filtry.
- `logo.jpg` – oranžové šestihranné logo G s jiskrami
  vyříznuté z návrhu 5.

Nad texturami je tmavý závoj, aby text zůstal čitelný.
Tlačítka menší, v jednom řádku. Funkce se nemění.

**POZOR, tentokrát Jean na GitHub nahrává 6 souborů:**
`index.html`, `pozadi.jpg`, `panel.jpg`, `karta.jpg`,
`oranzova.jpg` a `logo.jpg` (všechny do kořene
repozitáře vedle index.html). Workflow spouštět nemusí.

## Tlačítko „Nezajímá mě“ (13. 12. 2026)

Na kartě každého koncertu (Novinky i Koncerty) je
nově menší kovové tlačítko **✕ Nezajímá mě**
(sk Nezaujíma ma, en Not interested, de Kein
Interesse, pl Nie interesuje mnie). Po kliknutí
koncert zmizí ze všech seznamů (Koncerty, Novinky,
kalendář i Kapely) a už se znovu neukáže ani po
reloadu ani po změně zdroje – ukládá se do
localStorage podle stabilní identity
kapela+datum+město+země, stejně jako Beru na
vědomí. Při prvním načtení se ukazují všechny
koncerty, skryté jsou jen ty odkliknuté.

Vrácení: ve filtrech je tlačítko **Zobrazit skryté
koncerty (n)** s počtem skrytých. Po kliknutí se
skryté koncerty zase ukážou (jen pro tuhle návštěvu
stránky) a na jejich kartě je místo Nezajímá mě
tlačítko **Zobrazit znovu**, kterým se koncert
vrátí natrvalo. Tlačítko se pak jmenuje **Skrýt
skryté koncerty (n)** a skryté zase schová.
Návod ve všech 5 jazycích tlačítko i vrácení
vysvětluje.

Ověřeno node --check a simulací celé aplikace
v Node (jsdom): koncert se po kliknutí skryl
z Koncertů i Novinek, po reloadu zůstal skrytý,
Zobrazit skryté koncerty (1) ho ukázalo
s tlačítkem Zobrazit znovu a po vrácení je
seznam zase kompletní; němčina přeloží tlačítka.

**Jean na GitHub nahrává pro jistotu 6 souborů:**
`index.html`, `pozadi.jpg`, `panel.jpg`,
`karta.jpg`, `oranzova.jpg` a `logo.jpg` (všechny
do kořene repozitáře). Textury už na GitHubu
možná má z minula, změna je jen v index.html.
Workflow spouštět nemusí.

## Nová ikona – oranžový paroháč (13. 12. 2026)

Stará ikona byla krásná jen velká, malá nebyla
vidět. Nová ikona aplikace je velký oranžový
metalový paroháč na černém zašlém ocelovém
plechu s nýtky a jiskrami, ve stylu stránky,
čitelný i malý. Hlavička aplikace s logem G
zůstává beze změny, mění se ikona aplikace.

Nové soubory v balíčku: `ikona-512.png`,
`ikona-192.png`, `apple-touch-icon.png` (180),
`favicon-32.png`, `favicon.ico` a `manifest.json`
(jméno GigRadar, ikony 192/512, černá barva
pozadí i tématu). V index.html jsou nastavené
favicon, apple-touch-icon, manifest a theme-color,
takže se paroháč použije při přidání na plochu
telefonu i v záložce prohlížeče. Návod v 5
jazycích u přidání na plochu novou ikonu zmiňuje.
Pokud má Jean starou ikonu už na ploše, musí ji
smazat a přidat znovu, telefon si starou drží.

**Jean na GitHub nahrává 7 souborů:**
`index.html`, `manifest.json`, `ikona-512.png`,
`ikona-192.png`, `apple-touch-icon.png`,
`favicon-32.png` a `favicon.ico` (všechny do
kořene repozitáře). Textury už na GitHubu má.
Workflow spouštět nemusí.

Oprava ikony: bílé rožky v rozích jsou odstraněné,
rohy jsou vyplněné černým plechem, ikona je celá
černá až do rohů, žádné bílé trojúhelníky.

## Tlačítka na kartě v jednom řádku (13. 12. 2026)

Pod tlačítkem Vstupenky je na kartě koncertu jeden
řádek: vlevo **☆ Do oblíbených**, vpravo
**✕ Nezajímá mě**. Řádek se na mobilu nezalamuje,
tlačítka jsou stejně široká, kompaktnější, ale
čitelná a nejméně 44 px vysoká. V Novinkách je pod
nimi dál tlačítko Beru na vědomí přes celou šířku.
Funkce, překlady i vzhled s texturami se nemění.

Ověřeno node --check a simulací celé aplikace
v Node (jsdom): pořadí tlačítek na kartě i
v Novinkách sedí, klik na Do oblíbených kapelu
uloží do oblíbených a klik na Nezajímá mě koncert
skryje a uloží do skrytých.

**Jean na GitHub nahrává jen `index.html`.**
Textury i ikony už tam má, workflow spouštět nemusí.

## Paroháč u záložky Koncerty (13. 12. 2026)

U tlačítka/záložky **Koncerty** je místo plamínku
🔥 oranžový paroháč, v horní i spodní navigaci,
ve všech jazycích. Ruka je vyříznutá z ikony
aplikace jako průhledný obrázek `parohac.png`
(oranžová na tmavém pozadí); na aktivní oranžové
záložce se ukazuje černá verze `parohac-cerny.png`,
aby paroháč na oranžové nezmizel. Ostatní záložky,
funkce i vzhled s texturami se nemění.

**Jean na GitHub nahrává 3 soubory** (do kořene
repozitáře): `index.html`, `parohac.png` a
`parohac-cerny.png`. Workflow spouštět nemusí.

## Zamítnuté kapely (13. 12. 2026)

Tlačítko **✕ Nezajímá mě** na kartě koncertu už
neskrývá jen jeden koncert. Po kliknutí vyskočí
potvrzení: „Pokud tě kapela … opravdu nezajímá, už
se ti nebude nikdy načítat do koncertů. Zařadit ji
mezi zamítnuté kapely?“ (tlačítka **Ano, zamítnout**
/ **Zrušit**, překlady v 5 jazycích). Po potvrzení
se celá kapela zařadí mezi zamítnuté
(`state.rejectedBands` v localStorage, identita =
normalizovaný název bez diakritiky a bez přípony
turné za dvojtečkou) a všechny její koncerty
zmizí z Koncertů, Novinek, měsíčního kalendáře
i ze seznamu Kapely z koncertů. Zamítnutá kapela
se zároveň odebere z oblíbených.

Na záložce **Kapely** je nová sekce **Zamítnuté
kapely** se seznamem takto označených kapel a
tlačítkem **Odebrat** u každé; po odebrání se
koncerty kapely zase zobrazují. Prázdný seznam
ukazuje poznámku, že tam zatím žádná zamítnutá
kapela není. Návod v 5 jazycích funkci vysvětluje.
Jednotlivé koncerty skryté dřívější verzí
(`hiddenConcerts`) jdou pořád vrátit ve filtrech
přes Zobrazit skryté koncerty / Zobrazit znovu.

Ověřeno simulací celé aplikace (jsdom): klik na
Nezajímá mě → potvrzení s názvem kapely → po
zrušení se nic nemění, po potvrzení jsou oba
koncerty kapely pryč (i záznam s příponou turné),
kapela je v seznamu Zamítnuté kapely, po reloadu
drží, Odebrat koncerty vrátí. `node --check` OK.

**Jean na GitHub nahrává jen `index.html`.**
Textury, ikony i paroháči už tam má, workflow
spouštět nemusí.

## Odstranění sekce Kapely z koncertů (13. 12. 2026)

Na přání Jeana je ze záložky **Kapely** celá sekce
**Kapely z koncertů** odstraněná, včetně vyhledávání
v ní, souvisejícího kódu a překladů ve všech
5 jazycích. Na záložce Kapely teď zůstávají jen
**Oblíbené kapely** (přidání zadáním názvu nebo
tlačítkem ☆ Do oblíbených u koncertu, klik na kapelu
otevře její web, odebrání tlačítkem Odebrat)
a **Zamítnuté kapely** s tlačítkem Odebrat.
Návod v 5 jazycích sekci už nezmiňuje a u oblíbených
kapel říká přidání zadáním názvu. Vzhled s texturami
i paroháč u záložky Koncerty zůstávají.

Ověřeno `node --check` a simulací celé aplikace
(jsdom) s reálnými daty: záložka Kapely má jen dva
panely (Oblíbené kapely, Zamítnuté kapely) ve všech
5 jazycích, oblíbená kapela je v seznamu, přidání
kapely zadáním názvu funguje, zamítnutá kapela je
v seznamu Zamítnuté kapely, její koncerty jsou
skryté a po Odebrat se seznam vyprázdní. Návod
v žádném jazyce odstraněnou sekci nezmiňuje.

**Jean na GitHub nahrává jen `index.html`.**
Textury, ikony i paroháči už tam má, workflow
spouštět nemusí.

## Oprava záložky Koncerty (13. 12. 2026, verze b)

Jean hlásil, že záložka **Koncerty** zmizela a sekce
**Kapely z koncertů** na záložce Kapely pořád je.
Kontrola kódu, balíčku i živé stránky: záložka
Koncerty v aplikaci je (horní `top-events` i spodní
`nav-events`, s paroháčem, na aktivní oranžové
záložce černým), sekce Kapely z koncertů v kódu
není (žádný panel, vyhledávání ani zmínka v návodu
v 5 jazycích; na Kapely jen Oblíbené a Zamítnuté
kapely). Živá stránka byla bajtově shodná
s balíčkem, takže Jeanovi nejspíš telefon ukazoval
starou verzi z mezipaměti / nainstalované aplikace.

Pro jistotu aplikace teď po načtení vždy výslovně
otevře záložku Koncerty a soubor nese značku verze
2026-12-13b. Ověřeno `node --check` a simulací
(jsdom) s reálnými daty: všechny 4 záložky
(Novinky / Koncerty / Kapely / Návod) existují
nahoře i dole, přepínají se, Koncerty ukazují
146 karet pro Česko, Kapely bez sekce Kapely
z koncertů, popisky ve všech 5 jazycích.

**Jean na GitHub nahrává jen `index.html`** a pak
stránku otevře přes odkaz s `?v=5`, aby obešel
starou verzi v telefonu. Workflow spouštět nemusí.

## Oprava prázdného seznamu koncertů (13. 12. 2026, verze c)

Jeanovi se v Chromu aplikace načetla, záložky tam byly
a kontrola hlásila 398 akcí, ale seznam ukazoval
„0 koncertů“ a „Žádný koncert neodpovídá zvoleným
filtrům.“ Příčina byla v uloženém stavu v prohlížeči
(`gigradar_state_v3` v localStorage): ve filtrech měl
vybraného **Bena Cristovaa** jako filtr podle jedné
kapely, nejspíš omylem kliknutého v bývalé sekci
Kapely z koncertů. Nastavit šel dřív kliknutím, ale
po odstranění sekce už v aplikaci nebyl vidět způsob,
jak ho zrušit, a uložená hodnota seznam vynulovala.

Oprava v `index.html` (verze 2026-12-13c):

- **Filtr podle jedné kapely je úplně odstraněný** na
  Jeanovo přání: štítek vybrané kapely ve filtrech je
  pryč, nastavit ho kliknutím nejde a uložený
  `bandFilter` se při načtení maže a nikdy nepoužije.
  Návod v 5 jazycích ho nezmiňoval ani předtím
  (ověřeno), takže tam není co měnit.
- **Validace uloženého stavu při načtení:** město musí
  patřit ke zvolené zemi (včetně aliasů Prague →
  Praha), jinak celá země; žánry musí být platné
  (přijímají se i tvary „rock“, „Hip-Hop“) a neprázdné,
  jinak všechny žánry; „jen oblíbené“ (`onlyFavs`) se
  při startu vždy vypíná; země se přijímá i jako kód
  z dat (CZ → Česko); poškozený stav (neplatný JSON,
  pole místo objektu) aplikaci nerozhodí. Vyčištěný
  stav se hned uloží zpět.
- **Pojistka po prvním načtení dat:** když seznam
  Koncertů vyjde prázdný, ale data existují a po resetu
  filtrů (Česko, celá země, všechny žánry, mega ze
  zahraničí zapnuto) by koncerty byly, filtry se
  automaticky resetují. Zamítnuté kapely, skryté
  koncerty ani oblíbené se nemění – když by i po
  resetu bylo prázdno (např. všechno zamítnuté),
  původní filtry zůstanou. Pojistka běží jen jednou
  za návštěvu, pozdější vědomé filtrování (třeba
  město bez koncertů) neruší.

Ověřeno `node --check` a simulací celé aplikace
(jsdom) s reálnými daty (398 akcí) a poškozeným/
uloženým stavem: cizí město u Česka, prázdné
i neplatné žánry, žánry v jiném tvaru, zapnuté
`onlyFavs` + uložený `bandFilter`, přesný Jeanův
případ s uloženým Benem Cristovaem (146 karet,
`bandFilter` z uloženého stavu zmizel, štítek ve
filtrech není), platné filtry s 0 výsledky
(Slovensko/Trenčín/Rap – pojistka resetovala na
Česko a seznam naplnila), všechno zamítnuté
(seznam správně prázdný, filtry se neresetovaly,
zamítnuté kapely zachovány), pojistka se zamítnutou
kapelou/skrytým koncertem/oblíbenou kapelou (vše
zachováno), vědomý filtr Brno + Rock/Metal
(26 karet, filtr se neresetoval), poškozený JSON
i stav jako pole, země CZ + město Prague
(normalizováno na Česko/Praha). Čistý start ukazuje
146 koncertů pro Česko.

**Jean na GitHub nahrává jen `index.html`.**
Textury, ikony i paroháči už tam má, workflow
spouštět nemusí. Po nahrání stačí stránku znovu
načíst – uložený filtr kapely se sám smaže, nic
dalšího dělat nemusí. Kdyby telefon ukazoval starou
verzi, otevřít odkaz s `?v=6`.

## Instalace z Chromu (PWA) – service worker

Jeanovi se při instalaci z Chromu neobjevila ikona na ploše
(zkoušel to potřetí). Manifest i ikony na živé stránce byly,
chyběl service worker, bez kterého Chrome aplikaci
nenainstaluje jako PWA.

- Nový `sw.js`: při instalaci nacachuje index.html, textury
  a ikony; `koncerty.json` jde vždy ze sítě (čerstvá data),
  cache jen jako offline záloha; ostatní cache-first
  s aktualizací na pozadí. Cache je verzovaná
  (`gigradar-v1`), stará verze se při aktivaci smaže.
- Registrace service workeru v `index.html`.
- `manifest.json`: přidána maskable ikona (ikona-512.png),
  `id`, `start_url` a `scope` konzistentně `./`,
  `short_name` GigRadar.

Ověření: `node --check` skriptu z index.html i sw.js,
manifest platný JSON, soubory v zipu.

**Jean na GitHub nahrává 3 soubory:** `index.html`, `sw.js`
a `manifest.json`. Ikony i textury už tam má, workflow
spouštět nemusí. Pak v Chromu stránku znovu načíst
(případně odkaz s `?v=7`), tři tečky vpravo nahoře
a Instalovat aplikaci – ikona paroháče se objeví na ploše.

## Reflexně červené tlačítko Filtry / Řazení

Jean: tlačítko Filtry udělat fakt v jiné barvě, třeba
červené, úplně reflexně, protože filtry jsou teď schované
pod tlačítkem a je důležité, aby ho lidé našli.

- Tlačítko `Filtry / Řazení` je výrazně reflexně červené
  (jasný červený přechod se škrábanci jako kovový plech,
  bílý tučný text, světlý okraj a červená záře), aby
  v oranžovo-černém vzhledu okamžitě bilo do očí.
- Zkosený kovový tvar tlačítka je zachovaný; otevřený stav
  je ještě jasnější červený s vnitřním stínem.
- Ostatní tlačítka a funkce beze změny.

Ověření: `node --check` skriptů z index.html.

**Jean na GitHub nahrává jen `index.html`.** Workflow
spouštět nemusí. Kdyby telefon ukazoval starou verzi,
otevřít odkaz s `?v=8`.

## Tlačítko Filtry / Řazení vlevo pod Novinkami

Jean: poslední úprava dne, přesunout červené tlačítko
Filtry doleva, pod záložku Novinky.

- Reflexně červené tlačítko `Filtry / Řazení` je teď
  na levé straně proužku pod záložkami, tedy pod
  Novinkami. Nadpis Seznam koncertů a počet koncertů
  jsou vpravo od něj.
- Červená barva, funkce otevírání filtrů i ostatní
  vzhled a funkce beze změny. Nadpis se na úzkém
  mobilu případně zkrátí, řádek nepřetéká.

Ověření: `node --check` skriptů z index.html a simulace
v jsdom – pořadí v proužku je tlačítko, nadpis, počet;
kliknutí filtry otevře a druhé zavře.

**Jean na GitHub nahrává jen `index.html`.** Workflow
spouštět nemusí. Kdyby telefon ukazoval starou verzi,
otevřít odkaz s `?v=9`.

## Textové úpravy: Novinky bez vysvětlivky, kratší návod k ikoně
- Ze záložky Novinky odstraněna vysvětlivka o červených tečkách / Beru na vědomí ve všech 5 jazycích (poznámka, překlady i kód).
- V Návodu u přidání ikony na plochu text zkrácen, končí „…přímo mezi ikonami v telefonu. Hotovo.“ (obdobně sk/en/de/pl), část o oranžovém paroháči na černém nýtovaném plechu odstraněna.
- Jean na GitHub nahrává jen index.html.

## Velká koncertní místa CZ/SK/AT/PL/DE (14. 12. 2026)

Jean: sám projít, kde se konají velké akce, a ta místa
zařadit do zdrojů. Prošel jsem stadiony, letiště, velké
open-air areály a arény nad ~5 000 v CZ/SK/AT/PL/DE a
doplnil je do `VELKE_HALY` v hlidac.py (koncert tam vždy
projde střední přísností) a hlavní z nich i do
`KNOWN_VENUES` (správné město, země a odkaz na prodejce
z oznámení). Samostatné zdroje pro jednotlivá místa se
nepřidávaly – koncerty odtud dál přicházejí přes
Ticketmaster/Ticketportal/GoOut/Live Nation/Songkick,
nově ale žádný velký koncert na těchto místech
neodfiltrujeme.

Přidaná místa (výběr): CZ Letiště Milovice, Park 360 a
Letiště Hradec Králové, Vypich, Strahov, Letná, Eden/
Fortuna (už byla), Malšovická aréna, Doosan Arena,
Andrův stadion, Vítkovice Aréna; SK Tehelné pole,
Letisko Trenčín, Košická futbalová aréna (Tipos aréna a
Zimný štadión už byly); AT Donauinsel, Krieau,
Schwarzlsee, Messe Congress Graz, Stadthalle Graz,
Olympiaworld Innsbruck, TipsArena Linz, Flugfeld
Civitas Nova; PL Stadion Śląski, Ergo Arena, Lotnisko
Bemowo, PreZero Arena Gliwice, Hala Stulecia, stadiony
ve Vratislavi, Varšavě, Gdaňsku a Poznani, letiště
Gdynia-Kosakowo a Rakowice; DE Veltins Arena, Signal
Iduna Park, Volksparkstadion, Arena Lipsko,
Hanns-Martin-Schleyer-Halle, Olympiapark Mnichov,
SAP Garden, PSD Bank Dome, ZAG Arena, Deutsche Bank
Park, MHPArena, RheinEnergieStadion, Red Bull Arena
Lipsko, Max-Schmeling-Halle, Velodrom a Wuhlheide
v Berlíně (Olympiastadion, Waldbühne, Lanxess, Festhalle,
Barclays a Uber Arena už byly). Duplicity ze seznamu
odstraněny, střední přísnost beze změny.

Ověření: `python3 -m py_compile hlidac.py` OK; test
klasifikace – neznámá kapela na Letišti Milovice projde
jako velká hala (tier star), stejně Park 360, Tehelné
pole, Donauinsel, Stadion Śląski, Veltins-Arena;
Kabinet Múz, Forum Karlín a Halle D dál velká hala
nejsou.

**Jean na GitHub nahrává jen `hlidac.py`.** Workflow
spouštět nemusí, další plánovaná kontrola nová místa
použije sama.

## Odpolední kompletní úprava 14. 12. 2026

Tři poznamenané úpravy naráz (verze 2026-12-14a):

1. Text „Seznam koncertů“ vedle červeného tlačítka Filtry
   odstraněn ve všech 5 jazycích, včetně CSS, překladů
   `listTitle` a kódu. V proužku zůstává jen červené
   tlačítko Filtry / Řazení vlevo a počet koncertů vpravo.
2. Návod ve všech 5 jazycích má výrazné upozornění
   ⚠️ Filtry jsou velice důležité: když něco zaklikneš
   a neodklikneš, koncerty, které se předtím zobrazovaly,
   se přestanou zobrazovat; může to působit jako vada,
   ale většina problémů se skrývá ve špatném nastavení
   filtrů. Když koncert chybí, zkontroluj nejdřív filtry.
3. Manowar bez Karla Logana: GoOut i Songkick u Manowar
   nabízejí starou fotku s Karlem Loganem (GoOut
   goout.net/i/096/962905-383.jpg, Songkick profilový
   obrázek artists/539429), který už dávno není členem
   kapely a byl obviněn z pedofilie. V hlidac.py je
   `PLAKAT_OVERRIDE` pro Manowar (žádný plakát, karta
   ukáže 🎸) a seznam `BLOKOVANE_PLAKATY`; `uprav_poster`
   se volá v `zaznam` i `dopln_pole`, takže platí pro
   čerstvé záznamy ze všech zdrojů i zachované staré.
   GoOutu byl 14. 12. 2026 poslán e-mail s žádostí
   o odstranění fotky (žádost 219945).

Ověření: `node --check` skriptů z index.html OK,
`python3 -m py_compile hlidac.py` OK, test – Manowar
s GoOut i Songkick obrázkem dostane prázdný poster
v `zaznam` i `dopln_pole`, ostatní kapely plakát
neztratí; „Seznam koncertů“ ani `listTitle` v index.html
už nejsou, upozornění ⚠️ je 5×.

**Jean na GitHub nahrává `index.html` a `hlidac.py`.**
Workflow spouštět nemusí, další plánovaná kontrola
Manowar bez Loganovy fotky zapíše sama.

## Oprava aktualizace v telefonu 14. 12. 2026 večer

Jean nahrál odpolední úpravu, ale telefon i po zavření
a promazání paměti dál ukazoval starý text „Seznam…“
vedle Filtry. Příčina: sw.js měl cache `gigradar-v1`
a stránku bral cache-first s `ignoreSearch`, takže
uložená stará kopie index.html vyhrávala nad sítí.

Oprava v sw.js:

- verze cache zvýšena na `gigradar-v2`, stará cache se
  při aktivaci smaže,
- stránka (navigace, `/`, `*.html`) jde network-first:
  vždy čerstvá ze sítě, cache jen jako záloha offline,
  takže úpravy se ukazují hned,
- `koncerty.json` dál network-first,
- ostatní soubory (obrázky, ikony, manifest) zůstávají
  cache-first s aktualizací na pozadí.

V index.html registrace service workeru nově
s `updateViaCache: "none"` a `registration.update()`,
aby se nová verze sw.js vždy ověřila na síti.

**Jean na GitHub nahrává `sw.js` a `index.html`.**
Workflow spouštět nemusí. Po nahrání stačí GigRadar
v telefonu jednou zavřít a znovu otevřít.

## Dávka úprav 16. 12. 2026

Jeanova přání z 14.–16. 12., jedna dávka:

1. **Abecední řazení kapel** – Oblíbené i Zamítnuté kapely
   se řadí podle ABCD (`localeCompare` cs, `sensitivity:
   "base"`, bez ohledu na velikost písmen).
2. **Ocelové šestihranné šrouby místo bílých teček** –
   `--rivet` je nově SVG šestihranný šroub s kovovým
   přechodem, odleskem, vnitřním otvorem a stínem;
   velikost 14 px na panelech/kartách a 12 px na
   záložkách/spodní navigaci (min. ~2 mm, spíš 3 mm).
3. **Přepínač tmavé / světlé pozadí** – tlačítko ☀️/🌙
   v hlavičce vedle jazyka, volba v `state.theme`
   (localStorage), světlý režim `body.light` (světlý
   plech, tmavý text, oranžová a červené Filtry zůstávají),
   popisek tlačítka i odstavec v Návodu v 5 jazycích.
4. **Zrušené / přesunuté koncerty se označují, nemažou** –
   karta přeškrtnutá červeně + razítko ZRUŠENO /
   ZRUŠENÉ / CANCELLED / ABGESAGT / ODWOŁANY, přesunutý
   PŘESUNUTO apod. i s novým termínem; označení i
   v měsíčním kalendáři. V hlidac.py se čte Ticketportal
   stránka Změny a zrušení (Articles/13?count=240, stejná
   struktura .timeline-body jako tiskové zprávy) a shodné
   koncerty (stejné datum + překryv názvu) dostanou
   `cancelled`/`postponed`/`status`/`newDate` v
   koncerty.json. Ruční pojistka `RUCNI_ZMENY`: Dalibor
   Janda 17. 12. 2026 přesunut na 22. 2. 2027, Mega
   silvestrovské pecky 31. 12. 2026 zrušeny. Zrušené
   z GoOut feederu a Ticketmaster webu se taky
   nevyhazují, jen označí; push přes ntfy se pro
   zrušené/přesunuté neposílá.

Verze v index.html 2026-12-16 (i viditelně v patičce),
cache v sw.js zvýšena na `gigradar-v3`.

Ověření: `node --check` všech skriptů z index.html
i sw.js OK, `py_compile hlidac.py` OK, test abecedního
řazení OK, parser Změn na živém HTML našel 195 změn
včetně obou známých případů s novým termínem
22. 2. 2027; na živých koncerty.json (384 akcí) se
označily přesně ty dva koncerty, žádný falešný.

**Jean na GitHub nahrává `index.html`, `hlidac.py`
a `sw.js`.** Workflow spouštět nemusí, další plánovaná
kontrola označené koncerty zapíše sama.

## Světlý režim podle varianty 4 – 16. 12. 2026

Jean si ze čtyř náhledů vybral poslední: světle šedý
diamantový/slzičkový plech s velkými ocelovými nýty,
oranžové akcenty, červené Filtry. Upraven jen světlý
režim (`body.light`) v index.html, tmavý beze změny:

- Vzor slziček jako SVG data URI (`--diamond`, dlaždice
  56×56 px, střídavé šikmé výstupky se světlem a stínem)
  na pozadí stránky, hlavičce, panelech, kartách,
  záložkách, spodní navigaci a modálním okně; pod ním
  světle šedý kovový přechod, na kartách světlejší
  překryv, aby text zůstal čitelný.
- Ocelové šestihranné šrouby ve světlém režimu větší
  (17 px) s výraznějším stínem.
- Tmavý text (#17191c), oranžová i červené Filtry
  zůstávají; aktivní záložka/čip/spodní navigace si
  ve světlém režimu drží oranžovou texturu.
- Barva motivu prohlížeče pro světlý režim #dfe3e6.

Ověření: `node --check` všech 3 skriptů z index.html OK.
Jean na GitHub nahrává jen `index.html`.

## QR kód pro sdílení – 16. 12. 2026 večer
- Dole na stránce (viditelné ve všech záložkách) tlačítko „📷 QR kód pro sdílení“ ve všech 5 jazycích.
- Po kliknutí se zobrazí QR kód (nový soubor qr.png, vygenerovaný pro https://bublik18.github.io/bubluv-hlidac-koncertu/, funguje i offline přes cache) a pod ním adresa jako prostý, označitelný text.
- Návod doplněn ve všech 5 jazycích, verze 16. 12. 2026b, cache gigradar-v4, qr.png přidán do ASSETS v sw.js.
- Jean na GitHub nahrává index.html, sw.js a nový qr.png.

## Hledání kapely – 16. 12. 2026 večer
- V proužku nad seznamem (viditelné v Novinkách i Koncertech, druhý řádek pod červeným tlačítkem Filtry a počtem koncertů) je políčko s lupou 🔍 „Hledat kapelu…“. Při psaní se seznam hned filtruje jen na shodné kapely, bez ohledu na diakritiku a velikost písmen (shoda v názvu kapely přes normalizeNewsPart, platí i pro měsíční kalendář a mega pravidlo jednoho termínu).
- Červené tlačítko ✕ vedle políčka (viditelné jen při neprázdném hledání) hledání vymaže. Prázdné hledání = všechny koncerty podle ostatních filtrů.
- Pojistka proti uvěznění: když hledání nic nenajde, místo prázdného seznamu je srozumitelná hláška s názvem hledané kapely a oranžové tlačítko „Zrušit hledání“. Hledání se neukládá do localStorage, po načtení stránky je vždy prázdné.
- Překlady do 5 jazyků (placeholder, křížek, hláška, tlačítko), Návod doplněn ve všech 5 jazycích, verze 16. 12. 2026c, cache gigradar-v5.
- Ověření: node --check všech 3 skriptů z index.html i sw.js OK; test filtrování na reálných koncerty.json (398 akcí): prázdné/mezery = vše, sabaton/SABATON = 2, rybicky = Rybičky = 1, neexistující = 0.
- Jean na GitHub nahrává index.html a sw.js (hlidac.py a qr.png z předchozí dávky, pokud je ještě nenahrál).

## Novinky jako první stránka + hledání kdekoliv – 16. 12. 2026 večer
- Aplikace se po spuštění otevírá na záložce Novinky, ne Koncerty (startovní switchTab("news"), aktivní horní i spodní záložka Novinky, sekce tab-news viditelná, tab-events skrytá).
- Na stránce Novinky je odstraněný čtvereček/box s nadpisem Novinky (labelNews pryč i z JS). Na jeho místě nahoře na Novinkách je jediné vyhledávací pole kapely s lupou 🔍 (přesunuté z proužku Filtry; v Koncertech už samostatné pole není, ale když hledání běží a přepne se na Koncerty, seznam i kalendář ukazují tytéž výsledky).
- Hledání najde koncert kapely kdekoliv a kdykoliv: při neprázdném hledání se ignoruje zvolená země, město, žánr, „jen oblíbené“ i pravidlo jednoho mega termínu a výsledky se ukazují na Novinkách místo novinek (bez tlačítka Beru na vědomí), řazené podle data koncertu. Zamítnuté kapely a skryté koncerty se respektují dál. Po vymazání hledání (✕) se vrátí novinky a filtry zase platí.
- Návod ve všech 5 jazycích aktualizován (otevírá se Novinky, hledání nahoře na Novinkách kdekoliv/kdykoliv), hláška o nenalezené kapele upravena. Verze 16. 12. 2026d, cache gigradar-v6.
- Ověření: node --check všech 3 skriptů z index.html i sw.js OK; test vytažených funkcí: při zvoleném Česku/Praze/žánru Pop/„jen oblíbené“ hledání „sabaton“ našlo Prahu/CZ i Berlín/DE (skrytá Vídeň ne), zamítnutá kapela se nenašla, po vymazání hledání filtry zase platí; startovní záložka news ověřena v kódu i aktivních záložkách.
- Jean na GitHub nahrává index.html a sw.js (hlidac.py a qr.png z předchozích dávek, pokud je ještě nenahrál).

## Oprava hledání kapely – 16. 12. 2026 večer (Jeanovo hlášení po nahrání)
- Jean: „když napíšeš kapelu, tak se udělá křížek, lupa tam je, ale nevyhledává to. Pole má být trošičku menší, aby nezasahovalo do nýtků. Má tam být jen okýnko a tlačítko Vyhledat nebo něco tak.“
- Diagnóza (jsdom test s reálnými koncerty.json, 398 akcí): samotné filtrování v čerstvém stavu fungovalo (Sabaton = 2), křížek se Jeanovi udělal, takže oninput běžel. Slabá místa: (1) renderAll() při každém písmenu znovu stavěl stovky karet v Koncertech + měsíční kalendář + seznamy kapel – na telefonu mohlo zamrzat a vypadat, že hledání nevyhledává; (2) hledání spoléhalo jen na oninput – text vložený diktováním/našeptávačem bez této události se vůbec nevyhledal (v testu reprodukováno: hodnota v poli bez oninput = seznam beze změny); (3) shoda byla jen přesný podřetězec názvu kapely – opačné pořadí slov („Death Punch Five“) ani kapela jen v názvu akce se nenašly; (4) výsledky pod klávesnicí nemusely být vidět.
- Oprava: při psaní se s krátkým zdržením (120 ms) překreslí jen seznam výsledků a počet koncertů, ostatní seznamy se dorenderují při přepnutí záložky (searchRenderPending) nebo vymazání hledání. Lupa pryč, jen okýnko + oranžové tlačítko Vyhledat (5 jazyků) + křížek ✕. Tlačítko i Enter čtou hodnotu přímo z okýnka (funguje i po diktování), schovají klávesnici a posunou výsledky do zorného pole; hledání funguje i při psaní (oninput/onchange/oncompositionend). Shoda po slovech v názvu kapely i akce, interpunkce = mezery („ac dc“ najde AC/DC), pořadí slov nevadí. Hledání dál kdekoliv/kdykoliv, křížek zůstává.
- Pole menší (výška 40px, menší písmo) a panel má boční odstup 30px, aby pole ani tlačítka nezasahovaly do ocelových šroubů/nýtků na hranách panelu.
- Návod ve všech 5 jazycích aktualizován (okýnko + tlačítko Vyhledat/Enter), verze 16. 12. 2026e, cache gigradar-v7.
- Ověření: node --check všech 3 skriptů z index.html i sw.js OK; jsdom test s reálnými daty: psaní „Sabaton“ = 2 koncerty, křížek vrátí 31 novinek, tlačítko Vyhledat bez oninput události „rybicky 48“ = 1, Enter s opačným pořadím „Death Punch Five“ = 5, po přepnutí na Koncerty tytéž výsledky i v kalendáři, nenalezená kapela ukáže hlášku se Zrušit hledání, německý popisek tlačítka Suchen. Žádné chyby v konzoli.
- Jean na GitHub nahrává index.html a sw.js.

## Sjednocená tlačítka Vyhledat a QR kód – 16. 12. 2026 večer
- Jean: tlačítko Vyhledat a tlačítko QR kód musí být stejné jako ostatní tlačítka na celé stránce, stejné pozadí jako na stránkách.
- Příčina rozdílu: .btn-search a .btn-qr chyběly v seznamu prvků s oranžovou texturou oranzova.jpg (tu mají VSTUPENKY, aktivní záložka apod.) a měly jen hladký přechod, menší zkosení (9px), jiné písmo a stín.
- Oprava: obě tlačítka mají přesně styl VSTUPENKY – oranžová textura oranzova.jpg, zkosení 14px, písmo .98rem/900, prostrkání .9px, velká písmena, vnitřní stíny a záře; v tmavém i světlém režimu (přidána do texturového pravidla i do body.light pravidla). Vyhledat si drží výšku 40px podle okýnka, QR 46px jako VSTUPENKY.
- Verze 16. 12. 2026f, cache gigradar-v8.
- Ověření: node --check všech skriptů z index.html i sw.js OK.
- Jean na GitHub nahrává index.html a sw.js.

## Menší vyhledávací pole posunuté doprava – 16. 12. 2026 večer
- Jean: vyhledávací políčko ještě kapičku zmenšit a stáhnout kousek doprava asi o 2 mm, aby nebylo tak blízko šroubu.
- Pole je menší (výška 38px místo 40px, menší písmo a odsazení) a levý odstup panelu je 38px místo 30px, tedy pole je stažené o 8px (asi 2 mm) doprava od levého šroubu/nýtku. Tlačítko Vyhledat i křížek mají výšku podle pole (38px), styl tlačítek jinak beze změny (stejný jako ostatní tlačítka).
- Verze 16. 12. 2026g, cache gigradar-v9.
- Jean na GitHub nahrává index.html a sw.js.

## Kontrolka na tlačítku Filtry – 16. 12. 2026 večer
- Jean: na tlačítku Filtry kontrolka, která se rozsvítí, když zvolená lokalita neodpovídá jazyku aplikace, nebo je zatržené jen jedno město místo celé republiky. Čeština + Česko + celá republika = nesvítí; Brno = svítí; čeština + Německo = svítí; stejně u všech jazyků (polština = Polsko + celá republika).
- Pravidlo: kontrolka svítí, když země neodpovídá jazyku (cs→CS, sk→SK, de→DE, pl→PL; angličtina vlastní zemi z pěti nemá, země sama ji nerozsvítí, jen zvolené město) NEBO je zvolené konkrétní město. Jinak nesvítí.
- Výrazná žlutá svítící LED (16px, záře) v pravém horním rohu červeného tlačítka Filtry, mimo tlačítko, aby ji zkosení clip-path neschovalo; viditelná v tmavém i světlém režimu. Aktualizuje se při změně země, města i jazyka (updateFilterIndicator v renderAll a updateFiltersToggleLabel).
- Návod ve všech 5 jazycích doplněn o vysvětlení kontrolky. Verze 16. 12. 2026h, cache gigradar-v10.
- Ověření: node --check všech 3 skriptů z index.html i sw.js OK; test pravidla vytaženého z index.html: cs/CS/celá=nesvítí, cs/CS/Brno=svítí, cs/DE=svítí, cs/AT=svítí, sk/SK=nesvítí, de/DE=nesvítí, de/AT=svítí, pl/PL=nesvítí, pl/DE=svítí, en/DE/celá=nesvítí, en/DE/Berlín=svítí.
- Jean na GitHub nahrává index.html a sw.js.

## Tlačítko Filtry kousek doprava – 16. 12. 2026 večer
- Jean: tlačítko Filtry posunout kousek doprava, ať není tak moc u kraje; počet koncertů nechat, kde je.
- Obal tlačítka (.filters-wrap) má margin-left 10px, takže červené tlačítko Filtry je o 10px dál od levého kraje proužku. Žlutá kontrolka (LED) je uvnitř obalu, posunula se spolu s tlačítkem. Počet koncertů vpravo beze změny (margin-left: auto).
- Verze 16. 12. 2026i (včetně sjednocení anglické patičky), cache gigradar-v11.
- Jean na GitHub nahrává index.html a sw.js.

## Zrušit hledání jako ostatní tlačítka, šrouby jen v rozích, kontrolka uvnitř Filtry – 16. 12. 2026 večer
- Jean: tlačítko „Zrušit hledání“ (objeví se, když se kapela nenajde) musí být stejné jako zbytek tlačítek; šroubky nechat jen v rozích a udělat je kapičku větší; kontrolku u Filtry dát dovnitř tlačítka, aby nezasahovala do šroubku.
- Zrušit hledání (.btn-clear-search) má přesně styl VSTUPENKY/Vyhledat/QR: oranžová textura oranzova.jpg (přidáno do texturového pravidla i body.light), zkosení 14px, písmo .98rem/900, prostrkání .9px, velká písmena, vnitřní stíny a záře.
- Šrouby: z panelů/karet/hlavičky/proužku odstraněny šrouby uprostřed hran (bylo 8, teď 4 jen v rozích) a zvětšeny 14→17px (světlý režim 17→20px); horní záložky 12→14px, spodní navigace 12→15px, rohové plechy plakátu 14→16px – všude jen rohy.
- Kontrolka je uvnitř tlačítka Filtry vedle textu Filtry / Řazení (žlutá LED 14px se září, daleko od zkosených rohů, clip-path ji neschová, tmavý i světlý režim). Popisek tlačítka je v samostatném spanu btnFiltersLabel a JS přepisuje jen ten, takže kontrolka při otevírání/zavírání filtrů nezmizí.
- Verze 16. 12. 2026j, cache gigradar-v12.
- Ověření: node --check všech 3 skriptů z index.html i sw.js OK; kontrola, že v CSS nezůstaly pozice šroubů uprostřed hran a LED je uvnitř tlačítka.
- Jean na GitHub nahrává index.html a sw.js.

## Šrouby jen v rozích, prostřední pryč, ještě větší – 16. 12. 2026 večer
- Jean: šroubky jsou tři na jedné straně, prostřední vždycky dát pryč, nechat jen v rozích a větší.
- Projduta všechna místa, kde se šrouby kreslí: hlavička, panely (včetně vyhledávacího), karty, proužek Filtry, horní záložky, spodní navigace, rohové plechy plakátu a modální okno. V CSS žádná pozice uprostřed hrany nezůstala (ověřeno grepem background-position): panely/karty/hlavička/proužek/modální okno mají 4 šrouby jen v rozích, záložky a rohové plechy plakátu 2 úhlopříčné rohy, spodní navigace 4 rohy.
- Šrouby ještě zvětšeny: panely/karty/hlavička/proužek/modální okno 17→20px (světlý režim 20→23px), horní záložky 14→16px, spodní navigace 15→18px, rohové plechy plakátu 16→19px.
- Modálnímu oknu šrouby v rozích přidány (dřív žádné nemělo).
- Verze 16. 12. 2026k, cache gigradar-v13.
- Jean na GitHub nahrává index.html a sw.js.

## Zelená kontrolka na tlačítku Filtry – 16. 12. 2026 večer
- Jean: kontrolku na tlačítku Filtry změnit ze žluté na zelenou.
- Výrazně svítící zelená LED uvnitř červeného tlačítka Filtry vedle textu (zelený přechod, zelená záře, tmavě zelený okraj; ve světlém režimu tmavý okraj), viditelná v tmavém i světlém režimu.
- Návod ve všech 5 jazycích upraven: zelená kontrolka svítí, když je zvolená jiná země, než odpovídá jazyku aplikace, nebo jedno město místo celé země, tedy že je použitý filtr lokality; když jazyk a země souhlasí a je zvolená celá země, nesvítí.
- Verze 16. 12. 2026l, cache gigradar-v14.
- Jean na GitHub nahrává index.html a sw.js.

## QR kód jen v Návodu – 16. 12. 2026 večer
- Jean: oddělat tlačítko QR kód dole na stránce a nechat QR kód akorát v Návodu.
- Tlačítko QR kód pro sdílení i rozbalovací QR panel dole na stránce odstraněny (včetně CSS .btn-qr/.qr-share, funkce toggleQr a překladů qrBtn/qrHint).
- V Návodu ve všech 5 jazycích je QR kód vidět přímo (obrázek qr.png) s adresou https://bublik18.github.io/bubluv-hlidac-koncertu/ jako prostým textem a krátkým vysvětlením, že si lidé můžou GigRadar předávat naskenováním.
- Verze 16. 12. 2026m, cache gigradar-v15.
- Jean na GitHub nahrává index.html a sw.js (qr.png už tam je z dřívějška).

## Přepínač vzhledu pod jazykem – 16. 12. 2026 večer
- Jean: tlačítko nočního/světlého vzhledu zakrývalo písmeno R v nadpisu GIGRADAR.
- Výběr jazyka CS a tlačítko sluníčka/měsíčku jsou nově pod sebou v pravém sloupci hlavičky (jazyk nahoře, přepínač vzhledu pod ním), stejně široké, takže ničemu nezavazejí a nadpis je celý vidět v tmavém i světlém režimu i na úzkém telefonu.
- Verze 16. 12. 2026n, cache gigradar-v16.
- Jean na GitHub nahrává index.html a sw.js.

## Texty mimo rohové šrouby – 16. 12. 2026 večer
- Jean: text „kontrola koncertů“ lezl do šroubku a nebyl vidět; zkontrolovat všechny nápisy, aby nelezly do šroubů, případně zvětšit pole.
- Projduty hlavička, panely, vyhledávací panel, proužek Filtry, karty, záložky, spodní navigace, patička i modální okno. Šrouby zabírají v rozích až 6–29 px (světlý režim), proto vnitřní odsazení zvětšeno aspoň na 30 px od hran (hlavička, panely, karty, proužek, modální okno 34–36 px, navigace 28–32 px), mega vlajka posunuta doprava mimo šroub, na úzkém telefonu mírně menší písmo názvu kapely a data. Platí tmavý i světlý režim.
- Verze 16. 12. 2026o, cache gigradar-v17.
- Jean na GitHub nahrává index.html a sw.js.

## Klikací QR kód a adresa v Návodu – 16. 12. 2026 večer
- Jean: v Návodu u QR kódu musí být adresa jako klikací odkaz, aby se po klepnutí na ni i na QR kód GigRadar otevřel.
- QR obrázek (qr.png) v Návodu je ve všech 5 jazycích obalený odkazem na https://bublik18.github.io/bubluv-hlidac-koncertu/ a adresa pod ním je klikací odkaz (podtržený, oranžový, v světlém režimu tmavě oranžový), zároveň zůstává označitelná jako text (user-select: all). Nápovědní texty upraveny na klepnutí na kód/adresu.
- Verze 16. 12. 2026p, cache gigradar-v18.
- Jean na GitHub nahrává index.html a sw.js.

## Sdílet / Zkopírovat odkaz v Návodu – 16. 12. 2026 večer
- Jean: je v aplikaci a potřebuje poslat odkaz kamarádovi na WhatsApp; QR kód je mu na to k ničemu a nechce kvůli odkazu nikoho oslovovat. V aplikaci má být něco, co zkopíruje / pošle.
- V Návodu u QR kódu a adresy jsou ve všech 5 jazycích dvě oranžová tlačítka ve stejném stylu jako ostatní (oranžová textura oranzova.jpg, zkosení, písmo, stín; tmavý i světlý režim): „Sdílet odkaz“ a „Zkopírovat odkaz“. Adresa pod QR kódem zůstává vidět jako klikací text.
- Sdílet odkaz používá navigator.share s názvem GigRadar, krátkým textem v jazyce aplikace a adresou https://bublik18.github.io/bubluv-hlidac-koncertu/, takže jde vybrat WhatsApp; když sdílení není dostupné (nebo selže jinak než zrušením uživatelem), odkaz se zkopíruje do schránky.
- Zkopírovat odkaz zkopíruje adresu do schránky (Clipboard API, záloha přes textarea) a ukáže potvrzení „Odkaz zkopírován“ (v ostatních jazycích přeložené).
- Návod ve všech 5 jazycích doplněn o vysvětlení obou tlačítek. Verze 16. 12. 2026q, cache gigradar-v19.
- Jean na GitHub nahrává index.html a sw.js.

## Tip autorovi jen na vylepšení, bez verze v patičce – 16. 12. 2026 večer
- Jean: tip v Návodu zjednodušit jen na „Máš-li nápad nebo tip na vylepšení, napiš autorovi“ a e-mail; zmínku o tipu na kapelu/festival odstranit a nic jiného tam nepsat. Dole v patičce verzi vůbec nepsat.
- Upraven kontaktní panel i odstavec v Návodu ve všech 5 jazycích (cs/sk/en/de/pl), e-mail jeanbubla+gigradar@gmail.com zůstává.
- Z patičky ve všech jazycích odstraněna verze; zůstává „© 2026 GigRadar · Autor: Bubla“ a řádek o nekomerčním rozcestníku.
- Verze 16. 12. 2026r (jen v komentáři v kódu, ne na stránce), cache gigradar-v20.
- Jean na GitHub nahrává index.html a sw.js.

## Dokončení podle kontroly – 16. 12. 2026 večer
- Jean schválil všechny návrhy z kontroly, blíží se finiš.
- Počet koncertů v proužku Filtry posunutý doleva od rohového šroubku (margin-right 14px) a na úzkém telefonu (do 360px) se už neschovává, jen se zmenší spolu s tlačítkem Filtry.
- Slovensko: nový zdroj Ticketportal.sk (homepage + články, detaily známých akcí s termíny, sálem, městem a plakátem; v testu 12–19 koncertů, 10–16 prošlo filtrem). Predpredaj.sk a Ticketmaster.sk z této sítě nešly načíst, Live Nation SK neexistuje, GoOut feeder zná pro SK jen Bratislavu. Přidány slovenské střední sály (Peugeot aréna, Incheba, amfiteátry aj.).
- Žánry: doplněna známá jména bez žánru a porovnávání bez diakritiky; na živých datech se žánr doplní u 86 z 97 akcí bez žánru (zbytek neznámé/komedie/tribute, žánr se nehádá). Chybějící žánr se doplňuje i v dopln_pole. Jiří Korn už není metaloví Korn.
- Duplicity: stejné datum + město/sál + podobný název (Kryštof 35 let společně vs KRYŠTOF 35 SPOLEČNĚ) se sloučí; z poraženého záznamu se přebírá plakát, žánr a data oznámení/předprodeje.
- Plakáty: chybějící plakát se doplní z jiného termínu téže kapely (VESNA, Dream Theater, BEN CRISTOVAO, Pražský výběr), Ticketportal detail dává og:image, plán míst z Ticketmasteru se jako plakát odmítá. Manowar zůstává bez plakátu záměrně, Tom Jones plakát ze zdroje nemá.
- Opraven pád zdroje Ticketmaster web (nedefinované zruseno_tm/presunuto_tm).
- Svislé odsazení panelů/karet/proužku/navigace zmenšené, vodorovné odsazení od šroubů zůstává 30–40px.
- Kontrolka Filtry má aria popisek „filtr lokality je zapnutý“ ve všech 5 jazycích a tlačítko aria-expanded.
- Návod ve všech 5 jazycích doplněn o slovenský Ticketportal.sk. Verze 16. 12. 2026s, cache gigradar-v21.
- Ověření: node --check všech 3 skriptů z index.html i sw.js OK, python syntaxe hlidac.py OK, zdroje Ticketportal SK / GoOut / Songkick Bratislava / Ticketmaster web (fast) otestovány živě. Celý full běh se odsud přes pomalou síť nedokončil (Ticketmaster výpisy), na GitHub Actions běží rychleji.
- Jean na GitHub nahrává index.html, sw.js a hlidac.py.

## Celý paroháč ve spodních Koncertech – 16. 12. 2026 večer
- Jean: dole se špatně zobrazuje tlačítko Koncerty, chybí půlka paroháče; dřív to nedělalo.
- Příčina: po zvětšení bočního odsazení spodní navigace na 30–32px kvůli rohovým šroubům se ikona paroháče + nápis Koncerty do úzkého tlačítka nevešly; centrovaný obsah s overflow:hidden a zkosením se ořezával z obou stran, takže chyběla půlka ikony. Samotné obrázky parohac.png/parohac-cerny.png (78×128) jsou v pořádku.
- Oprava: na telefonu (do 430px) menší písmo spodních tlačítek, menší mezera a ikona 12×20px, do 380px ikona 10×17px, do 340px 9×15px; background-size:contain, takže se paroháč nikdy neořízne. Odsazení od rohových šroubů zůstává. Platí tmavý i světlý režim, aktivní černý i neaktivní oranžový paroháč.
- Verze 16. 12. 2026t, cache gigradar-v22.
- Jean na GitHub nahrává index.html a sw.js.

## Celé nápisy spodních tlačítek – 16. 12. 2026 večer
- Jean: dole u tlačítek chybí písmeno, nápisy se nevejdou celé.
- Příčina: ikona vedle nápisu + velké boční odsazení navigace kvůli šroubům + zkosení rohů tlačítek ořezávalo písmena.
- Oprava: ikona je nově nad nápisem u všech čtyř spodních tlačítek, menší zkosení (6px), menší boční odsazení navigace (24/20/18px) a menší šrouby v rozích navigace (14px), písmo se na úzkém telefonu zmenšuje (.72/.66/.6rem). Celé nápisy ve všech 5 jazycích včetně Neuigkeiten a Instrukcja, paroháč celý (contain). Tmavý i světlý režim.
- Verze 16. 12. 2026u, cache gigradar-v23.
- Jean na GitHub nahrává index.html a sw.js.

## Menší spodní tlačítka, větší mezery – 16. 12. 2026 večer
- Jean: spodní tlačítka zmenšit a udělat mezi nimi větší mezery; dřív se to zobrazovalo v pořádku.
- Oprava: spodní tlačítka mají max. šířku 78px, menší výšku (44px) a menší svislé odsazení navigace; mezery mezi tlačítky zvětšené na 14px (12px do 430px, 10px do 360px, 8px do 320px) a tlačítka vycentrovaná. Ikona zůstává nad nápisem, celé nápisy ve všech 5 jazycích včetně Neuigkeiten a Instrukcja, paroháč celý (contain). Šrouby jen v rozích navigace (14px) a tlačítek se nedotýkají. Tmavý i světlý režim, úzký telefon.
- Verze 16. 12. 2026v, cache gigradar-v24.
- Jean na GitHub nahrává index.html a sw.js.

## Spodní navigace zpět do původního stavu – 16. 12. 2026 večer
- Jean upřesnil, že byl pochopen obráceně: spodní tlačítka se dřív zobrazovala úplně v pořádku a teprve zmenšení tlačítek a větší mezery mezi nimi způsobily, že se nápisy a paroháč nevešly.
- Oprava: spodní navigace vrácena do původního funkčního stavu – tlačítka zpět na původní velikost (flex:1, min. výška 48px, bez max. šířky), mezery mezi nimi původní malé (6px), ikona vedle nápisu jako dřív (ne nad ním), původní zkosení rohů 11px.
- Boční odsazení navigace (20px, na úzkém telefonu 19/18px) drží tlačítka mimo rohové šrouby (14px jen v rozích), aby šrouby netlačily do tlačítek ani nápisů.
- Písmo spodních tlačítek se na úzkém telefonu plynule zmenšuje podle šířky (clamp s vw), německé a polské nápisy (Neuigkeiten / Instrukcja) mají o něco menší písmo; celé nápisy ve všech 5 jazycích a celý paroháč (background-size:contain, aktivní černý / neaktivní oranžový) zůstávají vidět i na 320px. Šířky nápisů ověřeny přepočtem podle metrik tučného písma pro šířky 320–430px.
- Tmavý i světlý režim beze změny (barvy tlačítek se neměnily). Verze 16. 12. 2026w, cache gigradar-v25.
- Jean na GitHub nahrává index.html a sw.js.

## Spodní tlačítka jako vrchní záložky – 16. 12. 2026 večer
- Jean: spodní tlačítka udělat jako vrchní záložky, ikona nad nápisem.
- Oprava: spodní tlačítka mají ikonu nad nápisem stejně jako vrchní záložky (flex-direction:column, mezera 1px, min. výška 54px jako vrchní záložky). Tlačítka zůstávají v původní velikosti (flex:1, bez max. šířky) a mezery mezi nimi původní malé (6px); zmenšená tlačítka a větší mezery se nevracejí.
- Ikona nad nápisem nechává nápisu celou šířku tlačítka, takže celé nápisy ve všech 5 jazycích včetně Neuigkeiten a Instrukcja i celý paroháč (background-size:contain, aktivní černý / neaktivní oranžový) zůstávají vidět i na úzkém telefonu; šířky ověřeny přepočtem pro 320–430px. Šrouby jen v rozích navigace (14px), boční odsazení drží tlačítka mimo ně. Tmavý i světlý režim beze změny barev.
- Balíček GigRadar-final.zip má soubory přímo v kořenu zipu, bez složky oprava-songkick (jediná podsložka .github/workflows).
- Verze 16. 12. 2026x, cache gigradar-v26.
- Jean na GitHub nahrává index.html a sw.js.

## 16. 12. 2026 večer – nýty místo šestihranných šroubů
- Šestihranné šroubky nahrazené kulatými černošedými ocelovými nýty jako na pozadí: vystínované, světlo zleva shora, tmavý okraj a stín, větší než dosavadní šrouby, jen v rozích.
- Odsazení textů zvětšené, aby se nýtů nedotýkaly. Tmavý i světlý režim.
- Cache gigradar-v27. Jean nahrává index.html a sw.js.

## Volič měst vedle země – 16. 12. 2026 večer
- Jean: točítko s městy dát zpátky tam, kde bylo vedle volby republiky/země, jinak se filtry zbytečně prodlužují.
- Oprava: země a město jsou vedle sebe v jednom řádku, který se nikdy nezalomí; oba voliče se pružně zmenší (země 42 %, město 58 %, min-width 0), na telefonu do 430px menší písmo a odsazení, takže se vejdou i na úzký telefon.
- Návod ve všech 5 jazycích doplněn, že volič města je hned vedle volby země.
- Verze 16. 12. 2026y, cache gigradar-v28. Balíček má soubory přímo v kořenu zipu.
- Jean na GitHub nahrává index.html a sw.js.

## Tmavě černé nýty – 16. 12. 2026 večer
- Jean: nýty jsou světle šedé a rušivé, mají být úplně tmavě černé nebo tmavě šedé, tak jak jsou na pozadí.
- Oprava: SVG nýt ztmavený na tmavě černou/tmavě šedou ocel, vystínování jen jemné (slabý odlesk), aby nýt nerušil. Velikost a umístění jen v rozích beze změny, tmavý i světlý režim.
- Cache gigradar-v29. Balíček má soubory přímo v kořenu zipu.
- Jean na GitHub nahrává index.html a sw.js.

## Světlé nýty ve světlém režimu – 16. 12. 2026 večer
- V tmavém režimu zůstávají tmavě černé/tmavě šedé nýty jako na pozadí.
- Ve světlém režimu (body.light) mají nýty světlou variantu: světle šedá ocel ladící se světlým diamantovým plechem, jemné vystínování a odlesk zleva shora.
- Velikost a umístění jen v rozích beze změny (přepsaná jen proměnná --rivet, všechny panely/karty/záložky/navigace ji používají).
- Cache gigradar-v30. Balíček má soubory přímo v kořenu zipu.
- Jean na GitHub nahrává index.html a sw.js.

## Poloprůhledná razítka ZRUŠENO / PŘESUNUTO – 16. 12. 2026 večer
- Jean: nápis PŘESUNUTO musí být víc průhledný, protože překrývá název umělce a není to čitelné.
- Oprava: razítka ZRUŠENO i PŘESUNUTO jsou poloprůhledná – slabé bílé pozadí (rgba .30 místo .88), mírně průhledný rámeček i písmo, jemnější stín. Název umělce pod razítkem je čitelný a razítko je přesto jasně viditelné, v tmavém i světlém režimu.
- Cache gigradar-v31. Balíček má soubory přímo v kořenu zipu.
- Jean na GitHub nahrává index.html a sw.js.

## Oprava hledání kapely – 16. 12. 2026 večer
- Jean: napsal JAR a zobrazil se Dalibor Janda, hledání jako by nevyhledávalo.
- Příčina: dotaz se dělil na slova a každé stačilo najít kdekoliv jako kousek jiného slova, takže „JA R“ našlo Jandu (JA v Janda, R v Dalibor). Samotné „JAR“ Jandu nenajde ani na živém webu (cache v30, stejná logika hledání).
- Oprava: hledá se souvislý text v názvu kapely/akce; slovo omylem rozdělené mezerou („JA R“) se najde taky. Víceslovný dotaz dál funguje i v jiném pořadí slov, ale každé slovo musí být začátkem některého slova názvu (jednopísmenné slovo musí být celé slovo názvu).
- Test na živých datech (383 akcí): JAR i JA R = 5 (Jarek Nohavica 2×, Jean-Michel Jarre 2×, Meshuggah s Vildhjartou), Janda mezi nimi není; Sabaton = 1; Dalibor Janda i Janda Dalibor = 1; ac dc = 0 (AC/DC v datech teď není, syntetický test AC/DC prochází); rybicky 48 = 1; Death Punch Five = 4.
- Cache gigradar-v32. Balíček má soubory přímo v kořenu zipu.
- Jean na GitHub nahrává index.html a sw.js.

## Hledání zkratek s tečkami (J.A.R.) – 16. 12. 2026 večer
- Jean: napsal J.A.R. a hledání nic nenašlo, ukazovaly se Novinky s Daliborem Jandou.
- Příčina: na živém webu byla ještě stará logika, která dotaz dělila na jednotlivá písmena a každé hledala kdekoliv v názvu, takže Janda prošel (j, a i r se v jeho jménu vyskytují).
- Oprava: zkratky s tečkami nebo mezerami se sjednocují na souvislý tvar – „J.A.R.“, „J A R“, „JAR“ i „jar“ jsou pro hledání totéž a stejně se sjednotí i název kapely „J.A.R.“ v datech, až se objeví.
- Test na živých datech (383 akcí): J.A.R. = J A R = JAR = jar = 5 (Jarek Nohavica 2×, Jean-Michel Jarre 2×, Meshuggah s Vildhjartou), Dalibor Janda mezi nimi není; Sabaton = 1; Dalibor Janda = 1. Syntetický test: kapela J.A.R. se najde, Dalibor Janda ne.
- Cache gigradar-v33. Balíček má soubory přímo v kořenu zipu.
- Jean na GitHub nahrává index.html a sw.js.

## Hláška při nenalezení kapely – 16. 12. 2026 večer
- Jean: když hledání nic nenajde, má tam být napsané jméno hledané kapely a že nemá ohlášený koncert, například „J.A.R. nemá ohlášený koncert.“
- Oprava: hláška searchNoResultsFmt ve všech 5 jazycích dosazuje jméno přesně tak, jak ho uživatel napsal (jen oříznuté mezery na krajích): cs „{q} nemá ohlášený koncert.“, sk „{q} nemá ohlásený koncert.“, en „{q} has no announced concert.“, de „{q} hat kein angekündigtes Konzert.“, pl „{q} nie ma zapowiedzianego koncertu.“ Text se při vykreslení escapuje. Tlačítko Zrušit hledání zůstává.
- Cache gigradar-v34. Balíček má soubory přímo v kořenu zipu.
- Jean na GitHub nahrává index.html a sw.js.

## Úprava hlášky při nenalezení kapely – 16. 12. 2026 večer
- Jean: místo „J.A.R. nemá ohlášený koncert.“ má být „Pro J.A.R. nebyl nalezen žádný ohlášený koncert.“
- Oprava: hláška searchNoResultsFmt ve všech 5 jazycích, jméno přesně jak ho uživatel napsal: cs „Pro {q} nebyl nalezen žádný ohlášený koncert.“, sk „Pre {q} nebol nájdený žiadny ohlásený koncert.“, en „No announced concert was found for {q}.“, de „Für {q} wurde kein angekündigtes Konzert gefunden.“, pl „Dla {q} nie znaleziono żadnego zapowiedzianego koncertu.“
- Cache gigradar-v35. Balíček má soubory přímo v kořenu zipu.
- Jean na GitHub nahrává index.html a sw.js.

## Tečky v hledání a razítko pod plakátem – 16. 12. 2026 večer
- Jean: hledání musí rozlišovat tečky, kapela J.A.R. se píše s tečkami, takže „J.A.R.“ nesmí najít Jarka Nohavicu. Razítko PŘESUNUTO dát pod fotku, protože přes název umělce pod ním pořád nejde přečíst, i když je poloprůhledné.
- Oprava hledání: zkratka psaná s tečkami („J.A.R.“, „U.S.A.“) se hledá přesně včetně teček v názvu kapely/akce; zbytek dotazu (např. „J.A.R. Praha“) se hledá jako dřív. Bez teček „JAR“ dál hledá souvislý text a najde Jarka Nohavicu i Jean-Michela Jarreho.
- Test na živých datech (383 akcí): J.A.R. i J.A.R = 0, ukáže se hláška „Pro J.A.R. nebyl nalezen žádný ohlášený koncert.“; JAR = 5 (Jarek Nohavica 2×, Jean-Michel Jarre 2×, Meshuggah s Vildhjartou); Sabaton = 1; Dalibor Janda = 1. Syntetický test: kapela J.A.R. se dotazem J.A.R. najde, Jarek Nohavica ne.
- Razítka ZRUŠENO i PŘESUNUTO jsou nově v levém sloupci pod plakátem/fotkou, ne přes název umělce; poloprůhlednost zůstává a písmo je menší, aby se vešlo pod plakát i na úzkém telefonu a ve všech jazycích.
- Cache gigradar-v36. Balíček má soubory přímo v kořenu zipu.
- Jean na GitHub nahrává index.html a sw.js.

## Neúplné tečky v hledání zkratky – 16. 12. 2026 večer
- Jean: i po nahrání verze s rozlišením teček (živý web cache gigradar-v36, index.html totožný s lokálním) mu hledání J.A.R. pořád ukazovalo Jarka Nohavicu.
- Kontrola skutečné funkce z živého webu na živých datech: plné „J.A.R.“, „J.A.R“, „J. A. R.“ i „J. A. R“ Jarka správně nenajdou (0 výsledků). Díra byla v neúplných tečkách, jak je napíše klávesnice v mobilu – „J a.r“, „J.AR“, „JA.R“ a „J.A R“ se braly jako obyčejné „jar“ a našly Jarka Nohavicu i Jean-Michela Jarreho.
- Oprava: za zkratku s tečkami se bere každá posloupnost krátkých kousků (1–2 písmena) oddělených tečkami nebo mezerami, ve které je aspoň jedna tečka; taková zkratka se hledá přesně včetně teček a nic jiného neprojde. Bez tečky („jar“) se hledá jako dřív.
- Test na živých datech (383 akcí): J.A.R. = J.A.R = J. A. R. = J a.r = J.AR = JA.R = J.A R = 0; jar = 5 (Jarek Nohavica 2×, Jean-Michel Jarre 2×, Meshuggah s Vildhjartou); Sabaton = 1; Dalibor Janda = 1; rybicky 48 = 1. Syntetický test: kapela J.A.R. se najde dotazem J.A.R. i J a.r, Jarek Nohavica ne; ac dc najde AC/DC.
- Cache gigradar-v37. Balíček má soubory přímo v kořenu zipu.
- Jean na GitHub nahrává index.html a sw.js.

## HammerFall, programy českých festivalů a počty zemí – 16. 12. 2026 večer
- Jean: hledal HammerFall, GigRadar nic nenašel, i když hrají v létě na festivalu v Moravském Krumlově. Ověřeno: Rock Castle Openair 12.–14. 8. 2027, zámecký park Moravský Krumlov, vstupenky prodává Pragokoncert jen na rockcastle.cz (e-shop). Příčina: chyběl zdroj festivalů Pragokoncertu (žádný dosavadní prodejce je neměl), filtr ani název kapely problém nebyl.
- Nový zdroj Pragokoncert festivaly (aktuality rockcastle.cz / mastersofrock.cz / metalfest.cz): Rock Castle, Masters of Rock, Metalfest a Ostrava v plamenech. Test: 14 koncertů, z toho HammerFall 12. 8. 2027 Moravský Krumlov s odkazem na rockcastle.cz/cs/e-shop.
- Jean: přidat programy všech známých českých festivalů, brát potvrzené/přidané kapely a u takové kapely musí být označení, že jde o festival. Nový zdroj České festivaly čte programy: Brutal Assault (Pevnost Josefov, Jaroměř), Rock for People (Park 360, Hradec Králové, den vystoupení z programu), Basinfirefest (Spálené Poříčí), Mighty Sounds (letiště Tábor), Colours of Ostrava (Dolní Vítkovice, den z programu), Czech Death Fest (autokemp Brodský, Červený Kostelec). Berou se potvrzené známé kapely (střední přísnost dál platí), každá má pole festival + isFestival a na kartě odznak 🎪 Festival; nově přidaná známá kapela do programu se objeví jako novinka. Test: 92 kapel (Brutal Assault 17, Rock for People 25, Basinfirefest 23, Mighty Sounds 11, Colours of Ostrava 8, Czech Death Fest 8), všechny procházejí filtrem a mají festivalový odznak. Festivalové zdroje jedou v ranní hluboké kontrole (7:00) a ručním běhu, mezitím data drží pojistka.
- Jean: na Slovensku jen jeden koncert, v Rakousku jen dva. Živá data 16. 12. 2026 18:35 (383 akcí): CZ 183, PL 90, DE 71, AT 37, SK 2. Slovensko bylo opravdu slabé (jen GoOut Bratislava) a slovenský zdroj Ticketportal.sk z předchozího balíčku ještě nebyl v živých datech, protože hlidac.py nebyl nahraný/spuštěný. Rakousko má v datech 37 akcí – dva koncerty odpovídají pohledu přes Novinky/filtry, ne celému seznamu Koncerty.
- Opravy zdrojů zemí: Ticketportal.sk posílený (známá slovenská jména Fragile, Robo Opatovský, Kandráčovci, Thomas Anders, Enrique Iglesias; střední sály; víc detailů; test 11–15 SK koncertů po filtru místo 2), Ticketmaster přidaný i pro Německo (ticketmaster.de, ověřeno čitelné; strop stránek), GoOut Krakov, Live Nation What's new DE/AT čte víc umělců, známé kapely a střední sály pro AT (Thirty Seconds to Mars, Roxette, Chase Atlantic, Halle D/F, Gasometer aj.), VIP/premium balíčky a tribute z Ticketmasteru ven, žánr i světová hvězda jen jako celé jméno („ego“ ve Spreegold už kapelu nedělá).
- Návod ve všech 5 jazycích doplněný o programy českých festivalů, festivalový odznak a slovenský Ticketportal.sk. Cache gigradar-v38. Balíček má soubory přímo v kořenu zipu.
- Jean na GitHub nahrává hlidac.py, index.html a sw.js. Po nahrání hlidac.py je potřeba běh hlídače (ruční/full nebo ranní 7:00), aby se HammerFall, festivalové kapely a slovenské koncerty objevily v datech.

## Tlačítko Zástupce na plochu v Návodu – 16. 12. 2026 večer
- Jean: GigRadar se zobrazuje přes celou obrazovku a nikde není menu prohlížeče ani tři tečky, takže si nemůže vytvořit zástupce na ploše; chce tlačítko přímo v aplikaci.
- Oprava: v Návodu ve všech 5 jazycích je oranžové tlačítko Zástupce na plochu (sk Zástupca na plochu, en Add to home screen, de Zum Startbildschirm, pl Skrót na ekranie głównym) ve stejném stylu jako ostatní tlačítka. Používá beforeinstallprompt – po klepnutí nabídne instalaci; když instalace není dostupná, byla odmítnutá, nebo už je nainstalováno (standalone/appinstalled), ukáže se krátký návod pro Chrome na Androidu (tři tečky ⋮ → Instalovat aplikaci / Přidat na plochu; bez tří teček přes celou obrazovku = už nainstalováno, ikona na ploše nebo v seznamu aplikací) a pro iPhone v Safari (Sdílet → Přidat na plochu). Starý odstavec o přidání ikony v Návodu nahrazený touto sekcí.
- Cache gigradar-v39. Balíček má soubory přímo v kořenu zipu.
- Jean na GitHub nahrává index.html a sw.js.

## Malé nýty uprostřed stran obdélníků – 17. 12. 2026
- Jean: nýty udělat z malých a dát je jen doprostřed – na velkém čtverci čtyři v každém rohu a na obdélníčcích jenom na každé straně jeden uprostřed, na světlém i tmavém pozadí.
- Oprava: velké panely, karty, hlavička a modální okno mají malé 14px nýty ve čtyřech rozích; úzký proužek Filtry a spodní navigace mají 12px nýt uprostřed každé strany; horní záložky mají 10px nýt uprostřed každé strany a větší výšku/odsazení, aby se nýty nedotýkaly ikon ani textů. Plakátové rohové plechy mají 12px nýt. Tmavý režim tmavé nýty, světlý režim světlé nýty, stejné umístění.
- Cache gigradar-v40. Balíček má soubory přímo v kořenu zipu.
- Jean na GitHub nahrává index.html a sw.js.

## Nýty na malých obdélníčcích jen vlevo a vpravo – 17. 12. 2026
- Jean upřesnil: velikost nýtů nechat tak, jak je. Jen na malých obdélníčcích jsou na každé straně dva nýty, má tam být jen jeden uprostřed, nalevo a napravo.
- Oprava: proužek Filtry, horní záložky a spodní navigace mají nově jen jeden nýt uprostřed levé strany a jeden uprostřed pravé strany (horní a dolní nýt uprostřed odstraněný), velikosti beze změny (12 px, záložky 10 px). Velké panely, karty, hlavička a modální okno dál čtyři nýty v rozích. Tmavý i světlý režim.
- Cache gigradar-v41. Balíček má soubory přímo v kořenu zipu.
- Jean na GitHub nahrává index.html a sw.js.

## Nýty zpět v původní velikosti – 17. 12. 2026
- Jean: nýty byly zmenšené, mají být v původní velikosti jako před dnešními úpravami zmenšování. V proužku Filtry je jeden nýt na každou stranu správně, ale ve vyhledávacím poli pod ním byly pořád dva na každé straně.
- Oprava: nýty vrácené do původní velikosti (velké panely, karty, hlavička a modální okno 24 px, ve světlém režimu 27 px; horní záložky 19 px; plakátové rohy 22 px; spodní navigace 17 px). Velké čtverce mají čtyři nýty v rozích. Vyhledávací pole má nově jen jeden nýt uprostřed levé strany a jeden uprostřed pravé strany, stejně jako proužek Filtry. Tmavý i světlý režim.
- Cache gigradar-v42. Balíček má soubory přímo v kořenu zipu.
- Jean na GitHub nahrává index.html a sw.js.

## Světlý vzhled jako staré noviny – 17. 12. 2026
- Jean: bílý vzhled je večer moc zářivý, světlý režim má být jako staré zašlé noviny – žlutohnědý papír, fleky od sluníčka a vody, vyšisované skvrny nepravidelně, jemná struktura papíru. Schválil návrh se světlým odstínem a flekatým efektem.
- Oprava: nová textura noviny.jpg (zašlý novinový papír) použitá ve světlém režimu na pozadí, panely, karty, záložky, spodní navigaci a modální okno, s krémovým překrytím pro čitelnost. Text tmavě hnědý, oranžové akcenty a červené Filtry zůstávají, světlé nýty zůstávají. Tmavý režim beze změny. Barva lišty prohlížeče ve světlém režimu #ead9b0.
- Cache gigradar-v43. Balíček má soubory přímo v kořenu zipu.
- Jean na GitHub nahrává index.html, sw.js a noviny.jpg.

## Světlý vzhled jako westernový papír WANTED – 17. 12. 2026
- Jean: efekt starých stránek nebyl skoro vidět, musí být hodně výrazný. Poslal fotku starého westernového papíru (plakát WANTED) – ten styl se mu líbí. Fleky nemusí být jen při okrajích, můžou být různě po ploše, jako politý od něčeho.
- Oprava: nová výrazná textura noviny.jpg (900×1200) podle fotky – zašlý žlutohnědý papír, tmavě hnědé opálené okraje a rohy, vodní mapy s tmavou hranou, cákance a kroužek od hrnku různě po ploše, světlý střed pro čitelnost. Krémové překrytí v CSS zeslabené (z .5–.66 na .14–.22), aby efekt neředilo, a textura se roztahuje přes celý prvek (112 % × 112 %), aby byly na kartách a panelech vidět i tmavé okraje. Oranžové akcenty, červené Filtry i světlé nýty zůstávají. Tmavý režim beze změny.
- Cache gigradar-v44. Balíček má soubory přímo v kořenu zipu.
- Jean na GitHub nahrává index.html, sw.js a noviny.jpg.

## Daleko výraznější fleky a dřevěné kolíky – 17. 12. 2026
- Jean: fleky na světlém vzhledu pořád nejsou dost výrazné, chce je daleko, daleko výraznější, jako na fotce westernového papíru WANTED. A na světlém vzhledu oddělat bílé nýtky a dát místo nich dřevěné kolíky.
- Oprava: textura noviny.jpg zesílená (kontrast, sytost, ztmavené středy, tmavší opálené okraje) – tmavě hnědé opálené a vodní fleky různě po ploše se silným kontrastem, střed dost světlý pro čitelnost. Krémové překrytí v CSS úplně odstraněné, textura se roztahuje přes celý prvek (100 % × 100 %), aby na každé kartě, panelu i záložce byly vidět tmavé okraje a fleky. Bílé nýtky ve světlém režimu nahrazené dřevěnými kolíky (kulatý konec kolíku s letokruhy, stejná velikost i umístění). Tmavý režim beze změny.
- Cache gigradar-v45. Balíček má soubory přímo v kořenu zipu.
- Jean na GitHub nahrává index.html, sw.js a noviny.jpg.

## Hrubé dřevěné hřebíky a daleko větší kontrast fleků – 17. 12. 2026
- Jean: kolíčky ve světlém vzhledu si představoval jinak – jako hrubě opracované tmavě hnědé kusy dřeva, dřevěné hřebíky nahrubo vysekané nožem nebo sekerou, ne leštěné puntíčky. A novinový papír je pořád málo flekatý, rozdíl světlá/tmavá je malý, chce daleko, daleko větší kontrast jako na fotce WANTED, kterou poslal. Nic jiného neměnit, počítačový vzhled zatím neměnit.
- Oprava: kolíčky ve světlém režimu nahrazené hrubými dřevěnými hřebíky (nepravidelný vysekaný tvar, tmavě hnědé hrubé plochy, praskliny a vlákna dřeva, žádný leštěný puntíček s letokruhy), stejná velikost i umístění. Textura noviny.jpg zesílená silnou S-křivkou a staženou sytostí: tmavě hnědé až skoro černé opálené a vodní fleky a okraje proti světlému krémovému středu, kontrast jako na fotce WANTED, text zůstává čitelný. Tmavý režim i počítačové zobrazení beze změny.
- Cache gigradar-v46. Balíček má soubory přímo v kořenu zipu.
- Jean na GitHub nahrává index.html, sw.js a noviny.jpg.

## Poloviční kontrast fleků, víc do hněda – 17. 12. 2026
- Jean: současný kontrast fleků na světlém vzhledu je moc silný a moc dočervena. Chce poloviční kontrast a víc do hněda, ne do tmavohněda ani červena. Dřevěné kolíky jsou dobré, neměnit. Nic jiného neměnit.
- Oprava: textura noviny.jpg zjemněná na poloviční kontrast vůči světlému papírovému základu, červená složka stažená a sytost snížená, takže fleky jsou hnědé, ne červené ani tmavohnědé. Kolíky, tmavý režim i vše ostatní beze změny.
- Cache gigradar-v47. Balíček má soubory přímo v kořenu zipu.
- Jean na GitHub nahrává index.html, sw.js a noviny.jpg.

## Vrácení pozadí před polovičním kontrastem – 17. 12. 2026
- Jean: poslední verzi novinového pozadí (poloviční kontrast, v47) úplně pryč, žádnou novou nedělat. Vrátit předchozí verzi pozadí před úpravou polovičního kontrastu a do ní dát jen dobré hrubé dřevěné kolíky. Nic jiného neměnit.
- Oprava: textura noviny.jpg vrácená na verzi před polovičním kontrastem (silný kontrast fleků, tmavě hnědé opálené a vodní fleky proti světlému krémovému středu). Hrubé dřevěné kolíky ve světlém režimu zůstávají, tmavý režim i vše ostatní beze změny.
- Cache gigradar-v48. Balíček má soubory přímo v kořenu zipu.
- Jean na GitHub nahrává index.html, sw.js a noviny.jpg.

## Vrácení jemného světlého pozadí – 17. 12. 2026
- Jean: na telefonu má pořád tmavé dočervena fleky. Chce vrátit světlé pozadí, které tam bylo předtím, než chtěl větší kontrast – jemné staré noviny z verze před silným kontrastem. Dřevěné kolíky nechat, nic jiného neměnit.
- Oprava: textura noviny.jpg vrácená na jemné staré noviny – světlý žlutohnědý zašlý papír, jemné fleky od sluníčka a vody, žádné tmavé dočervena fleky ani silný kontrast. Hrubé dřevěné kolíky ve světlém režimu zůstávají, tmavý režim i vše ostatní beze změny.
- Cache gigradar-v49. Balíček má soubory přímo v kořenu zipu.
- Jean na GitHub nahrává index.html, sw.js a noviny.jpg.

## Pozadí o tři barevné úpravy zpět – 17. 12. 2026
- Jean: světlé pozadí má pořád špatné, tmavé dočervena, i z odkazu. Barevné úpravy vrátit o tři kroky zpět, před krok, kdy říkal, že je to málo kontrastní; současný obrázek tam nechce. Dřevěné kolíky nechat, nic jiného neměnit.
- Oprava: textura noviny.jpg vrácená na světlý jemný papír před zesilováním kontrastu (v43 vzhled) – světlý krémový zašlý papír, jen jemné fleky, žádné tmavé dočervena fleky; přesný původní soubor v43 nebyl uložený, vzhled je obnovený zjemněním textury a návratem krémového překrytí v CSS (.52–.62) a zeslabením tmavé vinětace pozadí. Hrubé dřevěné kolíky ve světlém režimu zůstávají, tmavý režim i vše ostatní beze změny.
- Cache gigradar-v50. Balíček má soubory přímo v kořenu zipu.
- Jean na GitHub nahrává index.html, sw.js a noviny.jpg.

## Fleky méně kontrastní, papír nezesvětlený celý – 17. 12. 2026
- Jean: tmavé fleky na světlém pozadí tam pořád jsou, jen se celé pozadí zesvětlilo. Chtěl odstranit kontrast tmavých fleků – fleky mají zůstat, ale méně kontrastní, ne zesvětlit celé pozadí. Dřevěné kolíky nechat, nic jiného neměnit.
- Oprava: textura noviny.jpg přepracovaná tak, že základní zašlý žlutohnědý papír zůstává v původním teplém odstínu a fleky (vodní mapy, kroužek, cákance) jsou jen jemně hnědé, málo kontrastní, bez tmavých dočervena hran. Krémové překrytí v CSS, které zesvětlovalo celé pozadí, je odstraněné, takže se nezesvětluje papír, jen fleky ztratily kontrast. Hrubé dřevěné kolíky ve světlém režimu zůstávají, tmavý režim i vše ostatní beze změny.
- Cache gigradar-v51. Balíček má soubory přímo v kořenu zipu.
- Jean na GitHub nahrává index.html, sw.js a noviny.jpg.

## Tlačítka NOVÉ AKCE a ZKONTROLOVAT vedle sebe – 17. 12. 2026
- Jean: po novém načtení GigRadaru se tlačítka NOVÉ AKCE a ZKONTROLOVAT dala pod sebe místo vedle sebe (poslal fotku, NOVÉ AKCE (111)).
- Oprava: obě tlačítka v hlavičce se nově o řádek dělí (flex: 1 1 0, min-width: 0) a písmo se podle šířky telefonu zmenšuje, takže zůstávají vedle sebe v jednom řádku i s trojciferným počtem nových akcí. Nic jiného se neměnilo, mobilní definitivní vzhled zůstává.
- Cache gigradar-v52. Balíček má soubory přímo v kořenu zipu.
- Jean na GitHub nahrává index.html a sw.js.

## Současná fotka Manowar bez Karla Logana – 17. 12. 2026
- Jean: GoOut fotku Manowar s Karlem Loganem už zřejmě opravil, tak do GigRadaru nahrát nějaké současné fotky Manowar.
- Oprava: v hlidac.py má Manowar v PLAKAT_OVERRIDE současnou koncertní fotku kapely z roku 2025 (Joey DeMaio, Eric Adams a Michael Angelo Batio) místo dosavadního prázdného plakátu. Karl Logan na fotce není – ověřeno vizuálně; současným kytaristou je Michael Angelo Batio, Logan v kapele skončil v roce 2018. Staré obrázky z GoOutu a Songkiku zůstávají blokované, takže se stará fotka nemůže vrátit. Nic jiného se neměnilo.
- Fotka: https://cdn-p.smehost.net/sites/7f9737f2506941499994d771a29ad47a/wp-content/uploads/2025/10/Manowar-2025-600x600.jpg
- Balíček má soubory přímo v kořenu zipu.
- Jean na GitHub nahrává hlidac.py. Nová fotka se u koncertů Manowar objeví po dalším běhu hlídače.

## Jiří Korn není Mega koncert – 18. 12. 2026
- Jean: koncert Jiřího Korna se objevuje jako Mega koncert, zřejmě záměna se skupinou Korn.
- Oprava: v hlidac.py se jméno „korn“ u Jiřího Korna nepočítá ani pro Mega odznak, ani pro úroveň světové hvězdy. Žánr Jiřího Korna zůstává Pop, ne Metal. Skutečná kapela Korn zůstává Mega, světová hvězda a Metal. Nic jiného se neměnilo.
- Balíček má soubory přímo v kořenu zipu.
- Jean na GitHub nahrává hlidac.py. Oprava se v datech objeví po dalším běhu hlídače.

## Přísnější označení hvězd – 18. 12. 2026
- Jean: označení hvězd bylo moc štědré – neznámé jméno v klubu na Strahově bylo označené jako světová hvězda / velké stadiony a slovenští Desmod jako domácí hvězda. Domácí hvězda má být třeba Škwor, ne Desmod. Robbie Williams je světová hvězda a má zůstat. Z každé kategorie asi 10 nejlepších jmen.
- Oprava: odznak světové hvězdy má nově jen asi 10 nejlepších jmen z každého žánru (rock, metal, pop, rap/hip hop), Robbie Williams v popu zůstává. Odznak domácí hvězdy má jen 15 českých jmen celkem – šetřit s označením, většinu neoznačovat vůbec. Škwor zůstává, Jarek Nohavica je hvězda taky, Desmod už domácí hvězda není. Klub 007 Strahov už není velká hala (je to malý klub, ne strahovský stadion), takže koncert tam nedostane odznak světové hvězdy / velké haly jen kvůli názvu Strahov. Široké seznamy známých kapel zůstávají jen pro poznání známé kapely, aby koncerty menších známých jmen (třeba Desmod) z GigRadaru nezmizely – jen už nedostanou odznak hvězdy. Nic jiného se neměnilo.
- Balíček má soubory přímo v kořenu zipu.
- Jean na GitHub nahrává hlidac.py. Nové označení se v datech objeví po dalším běhu hlídače.

## Škwor v Novinkách, fotka Dalibora, datum a hořící mega – 18. 12. 2026
- Jean: přes noc přišly 3 ntfy notifikace, mezi nimi Škwor, ale Škwor nebyl ani v Novinkách, ani v Koncertech. Dlouhý název akce vytlačí datum nahoře a datum chybí – datum musí být vidět vždy, název se má zkrátit na konci. Velká fotka zasahovala do názvu a chyběla první dvě písmena. Dalibor Janda včera fotku měl a dnes ne. Označení domácí hvězda a ostatní úplně odstranit, nechat jen megahvězdu jako Robbie Williams: nápis má pulzovat/hořet plamínky, ikona plamínku pryč, hoří pozadí za nápisem. Do rámečku po světové hvězdě dát místo konání se špendlíkem (hala/aréna), označení oblíbené kapely nechat.
- Příčina Škworu: v živých datech Škwor byl jako slovenské termíny turné přidané 17. 12. bez označení novinky z posledního běhu; při zvoleném Česku ho v Novinkách i Koncertech skryl filtr země, takže po notifikaci nešel najít.
- Oprava v index.html: čerstvé koncerty (14 dní od přidání) se v Novinkách ukazují ze všech zemí a měst, takže ohlášený koncert tam jde vždy najít; označení čerstvosti drží celých 14 dní, ne jen do dalšího běhu hlídače. Datum na kartě se nikdy nemačká, dlouhý název kapely se zkrátí na konci (dvě řádky, tři tečky, celý název v titulku), fotka je uzavřená ve svém sloupci a rámečku a do názvu nezasahuje. Označení domácí/světová hvězda je pryč včetně hvězdičky u názvu; zůstává jen mega koncert s hořícím a pulzujícím pozadím bez ikony plamínku, v rámečku po světové hvězdě je 📍 místo konání (hala/aréna), oblíbená kapela a festival zůstávají. Město je na kartě zvlášť, hala se neopakuje. Návod upravený ve všech 5 jazycích. Mobilní vzhled v51 jinak beze změny.
- Oprava v hlidac.py: při hromadném importu jsou prioritní novinky i domácí/světové hvězdy (Škwor) a řadí se přednostně, aby je strop 30 novinek nevytlačil; co odejde přes ntfy, zůstává označené jako novinka. Chybějící plakát se převezme i z jiného termínu téže kapely pod delším názvem (Dalibor Janda vs „DALIBOR JANDA s kapelou Prototyp na zámku“) a fotka, kterou zdroj přestal dodávat, se nemaže – včerejší plakát zůstává.
- Cache gigradar-v53. Balíček má soubory přímo v kořenu zipu.
- Jean na GitHub nahrává index.html, sw.js a hlidac.py. Škwor se v Novinkách objeví hned po nahrání index.html (data už ho mají), fotka Dalibora a ostatní změny z hlidac.py po dalším běhu hlídače.

## Skutečná animace ohně u Mega koncertu – 18. 12. 2026
- Jean: označení megakoncertu je úplně statické, chtěl animaci ohně.
- Příčina: předchozí verze jen pomalu (1,6 s) posouvala jemné pozadí, na telefonu to vypadalo staticky; navíc ji vypínalo nastavení omezeného pohybu.
- Oprava v index.html: dvě vrstvy plamenů za nápisem Mega koncert rychle šlehají nahoru (zadní oranžovo-červené jazyky, přední jasně žluté špičky a jiskry, v protifázi) a celý rámeček pulzuje září. Ikona plamínku zůstává pryč. Nic jiného se neměnilo.
- Cache gigradar-v54. Balíček má soubory přímo v kořenu zipu.
- Jean na GitHub nahrává index.html a sw.js.

## Oheň přes celý rámeček Mega koncertu jako na videu – 18. 12. 2026
- Jean: poslal video skutečného ohně a potvrdil, že označení Mega koncertu má být animace ohně co nejvíc podobná videu – plameny přes celý rámeček. Předchozí verze mu připadala statická.
- Příčina: plameny byly za neprůhledným pozadím odznaku (z-index: -1) a clip-path vlajky je ořezal, takže nebyly vidět; ve světlém režimu navíc pozadí odznaku přebíjela krémová barva běžných odznaků.
- Oprava v index.html: dvě vrstvy plamenů jsou uvnitř rámečku nad tmavým pozadím a pod nápisem (nápis obalený v .mega-label). Velké oranžovo-červené jazyky a jasně žlutobílé špičky s jiskrami rychle stoupají přes celý rámeček (plynulá smyčka posunem pozadí o výšku dlaždice) a rychle se mihotají v protifázi, celý rámeček pulzuje září. Nápis je bílý s tmavým obrysem, aby zůstal čitelný. Ikona plamínku zůstává pryč. Světlý režim hořící rámeček nepřebarvuje. Nic jiného se neměnilo.
- Cache gigradar-v55. Balíček má soubory přímo v kořenu zipu.
- Jean na GitHub nahrává index.html a sw.js.

## Skutečný oheň z Jeanova videa u Mega koncertu – 18. 12. 2026
- Jean: kreslená CSS animace ohně není hezká a nepodobá se videu, které poslal.
- Oprava: z Jeanova videa je vyříznutý pruh skutečných plamenů (bez vodoznaku a okolí monitoru) a udělaná malá smyčka ohen.webp (380×70, 57 snímků, asi 98 kB, plynulá smyčka tam a zpět). Rámeček Mega koncert má tuhle smyčku jako pozadí přes celý rámeček, kreslené CSS plameny jsou pryč. Nápis Mega koncert je bílý s tmavým závojem a stínem, aby zůstal čitelný, ikona plamínku zůstává pryč. Funguje na GitHub Pages jako obyčejný soubor vedle index.html. Nic jiného se neměnilo.
- Cache gigradar-v56, ohen.webp je v seznamu souborů service workeru. Balíček má soubory přímo v kořenu zipu.
- Jean na GitHub nahrává index.html, sw.js a ohen.webp.

## Jiří Korn není megakapela Korn, mega má policejní maják – 18. 12. 2026
- Jean: Jiří Korn je pořád jako megakoncert. Jiřího Korna označit tak, aby bylo jasné, že to není megakapela Korn – Jiří Korn je úplně něco jiného než Korn. Animace ohně se mu nelíbí, místo ohně dát u Mega koncertu maják jako policejní, červený nebo modrý blikající, nápis čitelný.
- Příčina: v živých datech byl záznam „Jíří Korn - KORNCEPT“ (Bratislava 15. 10. 2027) pořád s isMega a isBigStar z dřívějšího běhu, takže aplikace mega odznak ukázala, i když hlidac.py už Jiřího Korna z mega vyřazoval.
- Oprava v hlidac.py: pomocná funkce je_jiri_korn pozná celá slova „jiri“ + „korn“ bez diakritiky, i zápisy Jíří/Jiri a obrácené pořadí; samotné „Korn“ ani „KORNCEPT“ nestačí. Jiří Korn nemá mega ani světovou hvězdu a žánr má Pop, a to i u starého zachovaného záznamu v dopln_pole. Skutečná kapela Korn mega, světová hvězda a Metal zůstává.
- Oprava v index.html: při načtení dat se Jiří Korn opraví i ze starých dat (isMega/isBigStar pryč, žánr Pop), takže mega odznak zmizí hned po nahrání index.html, bez čekání na další běh hlídače. Místo mega má Jiří Korn vlastní klidné označení „🎤 Český pop“ (ve všech 5 jazycích), aby bylo na první pohled jasné, že nejde o megakapelu Korn.
- Mega koncert má místo ohně blikající červeno-modrý policejní maják 🚨: červená a modrá strana se střídavě rozsvěcují a záře rámečku pulzuje v obou barvách, nápis je bílý s tmavým stínem a zůstává čitelný. Soubor ohen.webp je z balíčku i ze service workeru pryč, návod ve všech 5 jazycích mluví o blikajícím majáku místo hořícího pozadí. Nic jiného se neměnilo.
- Do budoucna je v hlidac.py i poslední pojistka těsně před zápisem dat: Jiří Korn se nikdy nenačte jako megakapela, ať záznam přijde z kteréhokoli zdroje nebo ze starých dat. V aplikaci se totéž opravuje při každém načtení dat.
- Cache gigradar-v57. Balíček má soubory přímo v kořenu zipu.
- Jean na GitHub nahrává index.html, sw.js a hlidac.py.

## Mega koncert zpátky na tlačítkovém pozadí, maják vedle nápisu – 18. 12. 2026
- Jean: místo animace plameny odstranit a dát tam pozadí, co všude patří na knoflíky, tak jak tam bylo; vedle toho maják ve výšce rámečku, který bliká červeno-modře jako policejní maják.
- Oprava v index.html: rámeček Mega koncert má zpátky oranžovou texturu oranzova.jpg, stejnou jako tlačítka VSTUPENKY, Vyhledat a aktivní záložky, a tmavý nápis jako na oranžových knoflících, aby zůstal čitelný. Celoplošné červeno-modré pozadí i emoji 🚨 jsou pryč. Vedle nápisu je kreslený policejní maják skoro přes celou výšku rámečku – kopule napůl červená a napůl modrá na tmavé základně, strany se střídavě rozsvěcují a září do stran. Návod ve všech 5 jazycích říká, že maják bliká vedle nápisu. Nic jiného se neměnilo.
- Cache gigradar-v58. Balíček má soubory přímo v kořenu zipu.
- Jean na GitHub nahrává index.html a sw.js.

## Novinky se samy mažou po 5 zapnutích aplikace – 18. 12. 2026
- Jean: novinky se po pěti výskytech samy smažou z Novinek a zůstanou jen v Koncertech ve filtrovaném seznamu; v Novinkách jich je 35 a roste to. Výskytem myslí zapnutí aplikace – po startu skočí Novinky, co tam byly popáté, pošesté už se nezobrazí. Přepínání stránek se nepočítá.
- Oprava v index.html: aplikace si v prohlížeči (state.newsViews) pamatuje u každé novinky počet zapnutí aplikace, při kterých byla v Novinkách vidět. Počítá se jednou za start, po prvním vykreslení Novinek s načtenými daty (aplikace startuje na Novinkách); přepínání stránek, další překreslení ani hledání kapely se nepočítá. Novinka zobrazená při pátém startu zůstává vidět celé to zapnutí, při šestém startu už v Novinkách není a koncert zůstává jen v Koncertech. Tlačítko Beru na vědomí funguje dál jako dřív. Návod upravený ve všech 5 jazycích. Nic jiného se neměnilo.
- Cache gigradar-v59. Balíček má soubory přímo v kořenu zipu.
- Jean na GitHub nahrává index.html a sw.js. Počítání začíná touhle verzí, takže současné novinky zmizí po pěti zapnutích aplikace s novou verzí.

## Věta o mizení novinek v nápovědě – 18. 12. 2026
- Jean: do nápovědy k Novinkám napsat, že pokud sám nezmáčkne tlačítko Beru na vědomí, po pěti výskytech novinka mizí.
- Oprava v index.html: v nápovědě je ve všech 5 jazycích výslovně napsáno, že pokud sám nezmáčkneš tlačítko Beru na vědomí, po pěti výskytech (zapnutích aplikace) novinka mizí z Novinek a zůstává jen v Koncertech. Nic jiného se neměnilo.
- Cache gigradar-v60. Balíček má soubory přímo v kořenu zipu.
- Jean na GitHub nahrává index.html a sw.js.

## Novinky jen ze zvolené země, megakoncerty zůstávají – 18. 12. 2026
- Jean: když je zvolená čeština/Česko, v Novinkách jen české koncerty a megakoncerty, slovenské ne. Obecně podle zvolené země, megakoncerty ze všech zemí zůstávají. Škwor český zůstane vidět.
- Oprava v index.html: Novinky nově filtrují čerstvé koncerty podle zvolené země (při Česku jen CZ, slovenské termíny v Novinkách nejsou), megakoncerty ze všech zemí v Novinkách zůstávají. Město Novinky nezužuje, rozhoduje zvolená země, takže český Škwor vidět zůstane. Jiří Korn se ani ze starých dat nepočítá jako megakoncert. Počet na tlačítku Nové akce odpovídá počtu viditelných Novinek. Návod upravený ve všech 5 jazycích. Nic jiného se neměnilo.
- Cache gigradar-v61. Balíček má soubory přímo v kořenu zipu.
- Jean na GitHub nahrává index.html a sw.js.

## 18. 12. 2026 – datum vždy vidět + detail karty (v62)
- Příčina Olympicu: článek Musicserveru nemá datum koncertu (`date` prázdné), karta ukazovala jen „—“ a dlouhý název datum vytlačil.
- Datum je na kartě vždy nahoře a vidět; dlouhý název se zkracuje na konci (max 2 řádky). U článku bez data koncertu je na kartě 📰 datum novinky.
- Kliknutí na kartu otevře detail s celým názvem, datem (nebo „datum koncertu není uvedené“ + datum novinky), místem a odkazem na vstupenky/článek. Tlačítka na kartě detail neotevírají.
- Návod upraven v 5 jazycích, cache gigradar-v62. Jean nahrává index.html a sw.js.

## Tom Jones je megahvězda – 18. 12. 2026
- Jean: Tom Jones 14. června v Enteria areně Pardubice je megahvězda a v GigRadaru o něm není ani slovo.
- Příčina: koncert v živých datech byl (Ticketmaster, 14. 6. 2027 Pardubice), ale Tom Jones nebyl v seznamu mega ani světových hvězd, takže neměl odznak Mega koncert a v Koncertech ho při zvoleném městě skryl filtr města. Oznámený byl už koncem listopadu 2026 (předprodej 1.–3. 12.), takže v Novinkách jako čerstvý nebyl. Ve výpisu Ticketmasteru řazeném podle data leží až na 16. stránce, rychlý režim četl jen 3 stránky, takže záznam visel v datech jen jako starý (stale) bez fotky.
- Oprava v hlidac.py: „tom jones“ přidaný do MEGA_HVEZDY i SVETOVE_HVEZDY (pop), takže koncert dostane odznak Mega koncert a v Koncertech se ukáže bez ohledu na zvolené město. Rychlý režim zdroje Ticketmaster u Česka nově čte 20 stránek výpisu (zhruba rok dopředu) místo 3, aby čerstvě oznámené koncerty půl roku dopředu nechyběly a objevily se hned, ne až po ranním full běhu. Nic jiného se neměnilo.
- Jean na GitHub nahrává jen hlidac.py. Odznak Mega koncert se u Toma Jonese objeví po dalším běhu hlídače.

## Olympic v Novinkách – datum novinky vždy vidět – 18. 12. 2026
- Jean chválí dlaždice a zkrácení nadpisu, ale Olympic v Novinkách pořád nemá datum.
- Kontrola živých dat: článek Musicserveru „Olympic se chystá na poslední halové turné…“ nemá datum koncertu (`date` prázdné), ale má `addedAt` 2026-12-18 a `isNew` true.
- Oprava v index.html: u článku bez data koncertu je nahoře na kartě krátce a celé 📰 18. 12. 2026 (datum novinky bez dne v týdnu, aby se na úzké kartě neořízlo); štítek s datem je vždy viditelný blok a text se může zalomit místo oříznutí. Dlaždice ani zkrácení nadpisu se neměnily, nic jiného se neměnilo.
- Cache gigradar-v63. Balíček má soubory přímo v kořenu zipu.
- Jean na GitHub nahrává index.html a sw.js.

## Udo / U.D.O. je megahvězda – 18. 12. 2026
- Jean: Udo je megahvězda, dřív byl označený a teď není; koncert v Sono Brno vidí v Koncertech na živém webu.
- Kontrola živých dat (18. 12. 2026 14:40): „U.D.O. Triple Anniversary Tour Europe 2027“, 9. 2. 2027, Sono Centrum Brno, v datech je, ale s isMega false, isBigStar false a tier other. Druhý termín U.D.O. 14. 2. 2027 Varšava totéž.
- Příčina: U.D.O. byl jen v širokém seznamu známých kapel (ZNAME_SVETOVE_KAPELY) a v žánrovém seznamu Metal, takže koncert z GigRadaru nezmizel. Po zpřísnění označení hvězd 18. 12. 2026 ale odznak světové hvězdy dávají jen úzké seznamy SVETOVE_HVEZDY a mega odznak jen MEGA_HVEZDY – a v těch Udo chyběl, takže označení ztratil. Proto jednou označený byl a jednou ne.
- Oprava v hlidac.py: „u.d.o.“, „udo dirkschneider“ i „udo“ přidané do MEGA_HVEZDY i SVETOVE_HVEZDY (metal), stejně jako předtím Tom Jones. Udo tak bude vždy mega i světová hvězda, ať záznam přijde z kteréhokoli zdroje a v jakémkoli zápisu jména. Tribute označení dál nedostane. Nic jiného se neměnilo, mobilních souborů jsem se nedotkl.
- Ověření: py_compile OK, funkční test – U.D.O. Triple Anniversary Tour / U.D.O. / UDO / Udo / Udo Dirkschneider mega True a tier star, i přes dopln_pole na živém záznamu z Brna i Varšavy; Jiří Korn mega False, Korn, Tom Jones a Robbie Williams mega zůstávají, Desmod domácí hvězda není, Škwor domácí ano.
- Balíček má soubory přímo v kořenu zipu.
- Jean na GitHub nahrává jen hlidac.py. Odznak Mega koncert se u Uda objeví po dalším běhu hlídače, protože odznaky se do dat zapisují při běhu.

## Obnovení přetažením se nepočítá jako zapnutí – 18. 12. 2026
- Jean: aktualizoval přetažením prstem shora dolů a zmizely mu Novinky; ptal se, jestli se aktualizace počítá jako nové zapnutí.
- Příčina: ano, počítala se. Pull-to-refresh znovu načte stránku, počítadlo startů běželo znovu a novinky s počítadlem na 5 po obnovení zmizely, protože seznam novinek zobrazených při tomto zapnutí byl po reloadu prázdný.
- Oprava v index.html: skutečné zapnutí aplikace se pozná podle typu navigace prohlížeče („navigate“), obnovení stránky je „reload“ (včetně přetažení shora dolů) a do pravidla 5 výskytů se nepočítá. Novinky zobrazené při tomto zapnutí se ukládají do sessionStorage, takže po obnovení během téhož zapnutí nezmizí ani ty s počítadlem na 5; při dalším skutečném zapnutí už v Novinkách nejsou a zůstávají jen v Koncertech. Návod upravený ve všech 5 jazycích. Nic jiného se neměnilo.
- Cache gigradar-v64. Balíček má soubory přímo v kořenu zipu.
- Jean na GitHub nahrává index.html a sw.js.

## První balíček: vynulování počítadla Novinek – 18. 12. 2026
- Jean: v Novinkách nemá žádné novinky, protože počítadlo 5 výskytů doběhlo aktualizacemi přetažením. Chce první balíček, aby se mu novinky zase načetly; druhý balíček bude až řekne.
- Oprava v index.html: tahle verze jednou vynuluje počítadlo zobrazení novinek (state.newsViews) a současné novinky se zase zobrazí. Značka state.newsViewsReset = "2026-12-18-v65" v uloženém stavu zajistí, že se vynulování neopakuje při každém zapnutí. Zároveň se maže seznam novinek zobrazených při tomto zapnutí ze sessionStorage.
- Pravidlo 5 skutečných zapnutí aplikace (ne aktualizací přetažením) i tlačítko Beru na vědomí zůstávají beze změny; novinky odkliknuté tlačítkem Beru na vědomí se nevracejí. Nic jiného se neměnilo.
- Cache gigradar-v65. Balíček má soubory přímo v kořenu zipu.
- Jean na GitHub nahrává index.html a sw.js.

## Druhý balíček: Bruno Mars a mizení Novinek po 5 spuštěních – 18. 12. 2026
- Jean: Novinky se po prvním balíčku načetly. Bruno Mars má místo fotky plán sedadel v hale. Druhý balíček má zajistit, aby se Novinky po pěti spuštěních aplikace neukazovaly; aktualizace přetažením shora dolů Novinky odebírat nemá. Tlačítko Beru na vědomí zůstává.
- Kontrola živých dat: oba termíny Bruno Mars (Varšava 21. a 23. 7. 2027) měly obrázky z Ticketmasteru, které jsou skutečně plánem sedadel ORLEN Narodowy, ne fotkou interpreta.
- Oprava v hlidac.py: Bruno Mars má v PLAKAT_OVERRIDE náhradní plakát The Romantic Tour s Brunem Marsem místo obrázku ze zdroje, takže plán sedadel se u něj už neukáže. Náhradní obrázek byl ověřen vizuálně a s cizím refererem vrací 200 a JPEG: https://thumb.wikimedia.org/wikipedia/en/thumb/0/01/Bruno_Mars_%E2%80%93_The_Romantic_Tour.jpg/500px-Bruno_Mars_%E2%80%93_The_Romantic_Tour.jpg
- Novinky: pravidlo zůstává přesně podle Jeanova přání – novinka je vidět při 1.–5. skutečném spuštění aplikace, při šestém už v Novinkách není a zůstává jen v Koncertech. Obnovení stránky přetažením shora dolů (reload) se jako spuštění nepočítá a novinky zobrazené při daném spuštění po obnovení nezmizí. Tlačítko Beru na vědomí funguje dál. Značka jednorázového vynulování z prvního balíčku se záměrně nemění, takže druhý balíček počítadlo znovu nevynuluje.
- Návod ve všech 5 jazycích byl zkontrolován a tohle pravidlo včetně přetažení a tlačítka Beru na vědomí výslovně uvádí. Nic jiného se neměnilo.
- Cache gigradar-v66. Balíček má soubory přímo v kořenu zipu.
- Jean na GitHub nahrává index.html, sw.js a hlidac.py. Fotka Bruna Marse se v datech objeví po dalším běhu hlídače.

## Jennifer Lopez je megahvězda – 18. 12. 2026
- Jean: Jennifer Lopez se označovala jako megakoncert a už se neoznačuje; je to světová hvězda.
- Kontrola živých dat (18. 12. 2026 16:30): Jennifer Lopez, 8. 6. 2027, O2 arena Praha, v datech je, ale s isMega false. Tier star a isBigStar true měla jen díky velké hale O2 arena, ne kvůli jménu.
- Příčina: Jennifer Lopez byla jen v žánrovém seznamu Pop (známí interpreti podle žánru), takže koncert z GigRadaru nezmizel a žánr měl Pop. Po zpřísnění označení hvězd 18. 12. 2026 ale odznak světové hvězdy dávají jen úzké seznamy SVETOVE_HVEZDY a mega odznak jen MEGA_HVEZDY – a v těch Jennifer Lopez chyběla, takže mega označení ztratila. Stejný případ jako předtím Tom Jones a Udo.
- Oprava v hlidac.py: „jennifer lopez“ přidaná do MEGA_HVEZDY i SVETOVE_HVEZDY (pop). Jennifer Lopez tak bude vždy mega i světová hvězda, ať záznam přijde z kteréhokoli zdroje. Tribute označení dál nedostane. Nic jiného se neměnilo, mobilních souborů jsem se nedotkl.
- Ověření: py_compile OK, funkční test – Jennifer Lopez / JENNIFER LOPEZ / Jennifer Lopez - Up All Night mega True a tier star i mimo velkou halu, i přes dopln_pole na starém záznamu z živých dat; Jiří Korn mega False, Korn, Tom Jones, U.D.O. a Robbie Williams mega zůstávají, Desmod domácí hvězda není.
- Balíček má soubory přímo v kořenu zipu.
- Jean na GitHub nahrává jen hlidac.py. Odznak Mega koncert se u Jennifer Lopez objeví po dalším běhu hlídače, protože odznaky se do dat zapisují při běhu.

## Počítadlo návštěv u autora – 18. 12. 2026
- Jean: pokud nemusí nic platit, přidat malé počítadlo návštěv dole na poslední stránce (Návod) u autora Bubla, jen malé číselko počet návštěv, aby měl představu, kolik lidí GigRadar používá.
- Služba: Abacus (abacus.jasoncameron.dev), úplně zdarma, bez registrace a bez API klíče, CORS zapnuté, funguje na GitHub Pages. Ověřeno živě 18. 12. 2026: endpoint odpovídá a posílá Access-Control-Allow-Origin: *. Počítadlo, které 6 měsíců nikdo neotevře, vyprší; na živém webu se to nestane. Číslo může přičíst kdokoli, kdo zná adresu počítadla, takže je to orientační číslo, ne přesná statistika.
- Oprava v index.html: dole v patičce Návodu pod „© 2026 GigRadar · Autor: Bubla“ je malé číselko „Počet návštěv: N“. Z jednoho zařízení se započítá nejvýš jedna návštěva denně (datum v localStorage), další otevření téhož dne číslo jen přečtou, takže číslo přibližně odpovídá počtu lidí/zařízení, ne počtu kliknutí. Aplikace do služby neposílá jméno ani jiné osobní údaje, jen žádost o přičtení návštěvy. Když služba neodpoví, číselko se neukáže a aplikace běží dál. Návod upravený ve všech 5 jazycích. Nic jiného se neměnilo.
- Cache gigradar-v67. Balíček má soubory přímo v kořenu zipu.
- Jean na GitHub nahrává index.html a sw.js. Registrace ani platba nejsou potřeba, počítadlo začne od nuly prvním otevřením nové verze.

## Odstranění popisu počítadla návštěv z návodu – 18. 12. 2026
- Jean: popis počítadla návštěv v návodu není potřeba, oddělat ho celý.
- Oprava v index.html: celý odstavec o počítadle návštěv (guideVisitsHtml) odstraněný z návodu ve všech 5 jazycích včetně připojování k obsahu návodu. Malé číselko „Počet návštěv: N“ dole v patičce Návodu u autora Bubla zůstává beze změny, stejně jako počítání přes bezplatnou službu Abacus. Nic jiného se neměnilo.
- Cache gigradar-v68. Balíček má soubory přímo v kořenu zipu.
- Jean na GitHub nahrává index.html a sw.js.

## Dead Daisies a Palác Akropolis – 19. 12. 2026
- Jean: v Praze bývaly koncerty v Ledárnách Braník, máme je ve zdrojích? A koncert Dead Daisies je kde, máme ten zdroj?
- Kontrola: Ledárny Braník v seznamu středních sálů jsou, koncerty odtud GigRadar bere přes prodejce. Dead Daisies hrají 19. 3. 2027 v Paláci Akropolis v Praze (Ticketmaster i GoOut), ale v živých datech GigRadaru (18. 12. 2026 20:30) koncert chyběl.
- Příčina: zdroje Ticketmaster a GoOut v GigRadaru máme, ale Dead Daisies nebyli v seznamu známých kapel a Palác Akropolis nebyl mezi středními sály, takže koncert neprošel filtrem střední přísnosti (střední sál jen pro známou kapelu, malý/neznámý sál ven).
- Oprava v hlidac.py: „dead daisies“ přidaní do známých světových kapel i do žánrového seznamu Rock a „palac akropolis“ do středních sálů (CZ). Koncert tak projde filtrem a žánr bude Rock. Nic jiného se neměnilo, mobilních souborů jsem se nedotkl.
- Ověření: py_compile OK, funkční test – THE DEAD DAISIES (FEAT. KELLY HANSEN) v Paláci Akropolis je známá kapela, střední sál i s diakritikou i bez ní, projde filtrem, žánr Rock, mega není; Jiří Korn mega False, Korn mega True, Desmod domácí hvězda není.
- Balíček má soubory přímo v kořenu zipu.
- Jean na GitHub nahrává jen hlidac.py. Koncert Dead Daisies se v datech objeví po dalším běhu hlídače.

## Deathstars a MeetFactory – 19. 12. 2026
- Jean: oznámený koncert Deathstars v Praze – kde je? A MeetFactory máme v seznamu sálů?
- Kontrola: nový koncert Deathstars v Praze oznámený není (naposledy měli hrát 28. 3. 2023 v MeetFactory, turné bylo zrušeno) a MeetFactory v seznamu sálů chyběla.
- Oprava v hlidac.py: „meetfactory“ přidaná do středních sálů (CZ) a „deathstars“ do známých světových kapel, takže případný koncert Deathstars v MeetFactory projde filtrem střední přísnosti. Nic jiného se neměnilo, mobilních souborů jsem se nedotkl.
- Ověření: py_compile OK, funkční test – Deathstars je známá kapela, MeetFactory je střední sál (i jako „MeetFactory, Praha“), koncert projde filtrem, mega není; Jiří Korn mega False, Korn mega True, Desmod domácí hvězda není.
- Balíček má soubory přímo v kořenu zipu.
- Jean na GitHub nahrává jen hlidac.py.

## Větší kluby a sály ve všech městech ve volbách CZ/SK/AT/PL/DE – 19. 12. 2026
- Jean: nemůže pořád zjišťovat, kde v Praze jsou koncerty (MeetFactory, Ledárny Braník a podobné větší kluby). Prohledat všechny země CZ SK AT PL DE a ve všech městech ve volbách větší kluby, kde se odehrávají větší koncerty, i když to není největší hala ve městě. Poctivě a precizně.
- Města ve volbách (8 na zemi): CZ Praha, Brno, Ostrava, Plzeň, Olomouc, Hradec Králové, Pardubice, Jihlava; SK Bratislava, Košice, Prešov, Žilina, Nitra, Banská Bystrica, Trnava, Trenčín; AT Vídeň, Štýrský Hradec, Linec, Salcburk, Innsbruck, Klagenfurt, Sankt Pölten, Bregenz; PL Varšava, Krakov, Vratislav, Lodž, Poznaň, Gdaňsk, Štětín, Katovice; DE Berlín, Hamburk, Mnichov, Kolín nad Rýnem, Frankfurt, Lipsko, Drážďany, Norimberk.
- Oprava jen v hlidac.py: do STREDNI_SALY přibyly větší kluby a sály zhruba od 500 míst (u hlavního touring klubu města i hraničně níž, např. MeetFactory, Randal Club, Rockhouse Salzburg, Beatpol) a do VELKE_HALY chybějící arény, stadiony a open-air areály 5000+ včetně přejmenovaných (Mustang Aréna Ostrava, TIPOSBET ARENA Košice, PSD Bank Nürnberg ARENA, Enea/Netto Arena Štětín, Stadion Graz-Liebenau, 28 Black Arena Klagenfurt). Celkem je v seznamech 215 velkých hal a 326 středních sálů. Malé bary pod ~400 a Kabinet Múz (Jean: úplně ven) přidané nejsou; Klub 007 Strahov dál není velká hala ani střední sál.
- Příklady přidaných středních sálů: Praha Archa+, Kongresové centrum Praha, Futurum, Cargo Gallery, Storm Club, Lucerna, Kasárna Karlín, Hala Královka; Brno Fléda, Semilasso, Melodka, Bobyhall, Špilberk, BVV; Ostrava Gong, Barrák, Akord, Poklad, Trojhalí; Plzeň DEPO2015, Parkhotel, Šeříkovka; Olomouc S-klub, Výstaviště Flora; Hradec Aldis, Střelnice; Pardubice Ideon, Hronovická, Žlutý pes; Jihlava DKO, Dělnický dům. Slovensko např. V klub, Nová Cvernovka, Ateliér Babylon, Collosseum, Tabačka, Kulturpark, Tatran Handball Arena, Smer Klub 77, Hidepark, PKO Nitra, Ministry of Fun, Piano Club. Rakousko např. Flex, Arena Wien, Globe Wien, Helmut List Halle, Seifenfabrik, Orpheum Graz, Posthof, Tabakfabrik, Szene/Rockhouse Salzburg, Music Hall Innsbruck, Warehouse St. Pölten, Conrad Sohm (Dornbirn u Bregenzu). Polsko např. VooDoo Club, Proxima, Hybrydy, Klub Studio, Kwadrat, Hype Park, A2, Zaklęte Rewiry, Wytwórnia, Scenografia, B17, Tama, Sala Ziemi, B90, Stary Maneż, Słowianin, Kosmos, P23, Królestwo, NOSPR. Německo např. SO36, Lido, Columbia Theater, Festsaal Kreuzberg, Astra, Huxleys, Admiralspalast, Tempodrom, Knust, Mojo, Gruenspan, Markthalle, Fabrik, Docks, Backstage, Gebäude 9, Luxor, Essigfabrik, Gloria, Live Music Hall, Carlswerk Victoria, Batschkapp, ZOOM, Jahrhunderthalle, Conne Island, Täubchenthal, Werk 2, Felsenkeller, Beatpol, Tante JU, Stromwerk, Alter Schlachthof, Der Hirsch, Z-Bau, Löwensaal, Meistersingerhalle, Kia Metropol Arena.
- Příklady přidaných velkých hal: PVA EXPO Praha, Mustang Aréna, ČPP Aréna Hradec, Horácká aréna Jihlava, LogSpeed Aréna Plzeň; Incheba Expo Arena, Štadión Pasienky, letisko Vajnory, TIPOSBET ARENA Košice, amfiteátry Košice/Nitra/Banská Bystrica, Niké aréna Žilina, štadióny pod Dubňom a pod Zoborom, Štadión Antona Malatinského; Marx Halle, METAStadt, Stadion Graz-Liebenau, Raiffeisen Arena Linz, Donaulände, Red Bull Arena a Salzburgarena, Tivoli a Olympiahalle Innsbruck, Wörthersee Stadion, VAZ St. Pölten, Seebühne Bregenz; Letnia Scena Progresji, Służewiec, Hala Arena a Hala 5 MTP Poznaň, Hala Olivia, Opera Leśna Sopot, Enea/Netto Arena Štětín, Spodek a MCK Katovice; Tempelhof, Alsterdorfer Sporthalle, Zenith Mnichov, Tanzbrunnen Open Air, Filmnächte am Elbufer, Messe a Rinne Drážďany, Frankenhalle a PSD Bank Nürnberg ARENA, Max-Morlock-Stadion, Zeppelinfeld.
- Přesnost zařazení: Wiener Stadthalle Halle D je hlavní velká hala (dřívější poznámka o středním sálu byla špatně), Halle B/E/F jsou střední; Kleine Olympiahalle Mnichov je střední, ne velká Olympiahalle; TIPOSBET Aréna Nitra a zimné štadióny Prešov/Trnava jsou střední, velká je TIPOSBET ARENA Košice. Klíč „tipos“ v KNOWN_VENUES zúžen na TIPOS Arénu Bratislava (Ondreja Nepelu), aby se košická/nitranská Tiposbet aréna z oznámení nepřiřadila Bratislavě.
- Ověření: py_compile OK, funkční test 78 sálů ze všech pěti zemí (velká/střední) bez jediné chyby; známá kapela v novém středním sálu projde filtrem, neznámá kapela v MeetFactory neprojde a ve velké hale projde; Jiří Korn mega False, Korn mega True. Mobilních souborů jsem se nedotkl, nic jiného se neměnilo.
- Balíček má soubory přímo v kořenu zipu. Jean na GitHub nahrává jen hlidac.py. Nové sály se v datech projeví po dalším běhu hlídače.

## Interpreti z Jeanových playlistů YouTube Music (Takeout) – 19. 12. 2026
- Jean: seznam kapel z jeho playlistu na YouTube Music (přes 400 písniček, sdílení padalo na chybě 400) dostat do GigRadaru, aby koncerty známých kapel neunikly ani v menších sálech. Playlisty přišly přes Google Takeout (dva zipy na Disku ve složce Takeout).
- Kontrola: v Takeoutu je 25 hudebních playlistů (mimo jiné Favorite Songs, Heavy Metal, Best rock.N1 for me, České pecky, Super 80s, Moje 80ky, Pallas, Pendragon, UDO & THE OLD GANG, radio Camel, Your Top Songs 2020), celkem 1 392 záznamů a 1 165 unikátních videí. CSV z Takeoutu obsahují jen ID videí, interpreti se dohledali přes YouTube oEmbed (1 123 videí rozluštěno, 42 nedostupných/smazaných). Z toho 375 interpretů z „- Topic“ kanálů a další z názvů videí, dohromady zhruba 507 jmen po sloučení variant.
- Oprava jen v hlidac.py: do známých světových kapel přibylo 174 chybějících interpretů z playlistů (např. Pallas, Pendragon, Rush, Status Quo, Marillion, ZZ Top, Van Halen, Bee Gees, Stevie Wonder, Kool & The Gang, Led Zeppelin, Dire Straits, Avatar, In This Moment, Diamond Head, Queensrÿche, Iced Earth, Firewind, Candlemass, Black Label Society, Alien Weaponry, Twisted Sister, The Who, The Doors, Radiohead, Ramones, Rainbow, Journey, Eagles, Kings of Leon, King Diamond, Hatebreed, Amaranthe, Annihilator, Run DMC) a do známých domácích kapel 38 českých/slovenských interpretů (např. Wanastowi Vjecy, Zrní, Mandrage, Katapult, Krucipüsk, Daniel Landa, Blue Effect, Progres 2, Flamengo, Buty, Ready Kirken, Cocotte Minute, Gaia Mesiah, Aneta Langerová, Aleš Brichta, Václav Neckář, Ivan Mládek, Jiří Suchý, Marta Kubišová, Jaromír Nohavica). Celkem 212 nově přidaných interpretů. K nim přibyly i žánry do seznamů Metal/Rock/Pop/Hip hop, kde je žánr jasný, aby koncerty prošly i žánrovým filtrem.
- Vynechaní jsou zemřelí/historičtí interpreti (Karel Gott, Waldemar Matuška, Karel Kryl, Michael Jackson, Prince, David Bowie a podobní), doprovodné orchestry a sbory (Karel Vlach, Sbor Lubomíra Pánka) a odpadní Topic kanály („Release“ se 20 nesouvisejícími skladbami, „Shut Up“, „etc.“). Michael Schenker a Petr Spálený už v seznamech byli.
- Ověření: py_compile OK, funkční test – Pallas a Pendragon v MeetFactory projdou filtrem, Wanastowi Vjecy na Flédě a Krucipüsk v Melodce taky, neznámá kapela v MeetFactory dál neprojde, Dead Daisies v Paláci Akropolis a Deathstars v MeetFactory projdou, žánry Pallas/Pendragon/Status Quo Rock, Krucipüsk Metal, Bee Gees Pop, Run DMC Hip hop; Jiří Korn mega False, Korn mega True, Desmod domácí hvězda není. Mobilních souborů jsem se nedotkl, nic jiného se neměnilo.
- Balíček má soubory přímo v kořenu zipu. Jean na GitHub nahrává jen hlidac.py. Noví interpreti se v datech projeví po dalším běhu hlídače.

## Jen živé, koncertující kapely z playlistů – 19. 12. 2026
- Jean: v seznamu známých kapel z playlistů nechat jen živé kapely, které opravdu koncertují (Led Zeppelin, Rainbow a podobní už nehrají), ať seznam není zbytečně nafouklý.
- Oprava jen v hlidac.py: z nově přidaných interpretů z Recapů 2026/2024 a z Takeout playlistů odstraněno 72 interpretů, kteří už neexistují, nekoncertují nebo jsou po smrti klíčového člena skončení – např. Led Zeppelin, Rainbow, Motörhead, The Beatles, Genesis, The Police, Fleetwood Mac, Electric Light Orchestra, Supertramp, The Clash, Eurythmics, Camel, Pallas, Hall & Oates, Bee Gees, Status Quo, Van Halen, Wham!, Jackson 5, White Zombie, Stone Sour, Phil Collins, Iced Earth, Gentle Giant, Donna Summer, Dio, Blondie, Tom Petty, The Doors, Talking Heads, Ramones, Run DMC, Dire Straits, Dead or Alive, Falconer, Fates Warning a z domácích Mandrage, Blue Effect, Marta Kubišová, Nightwork a Petr Rezek. Odstranění jsou i z žánrových seznamů, kam byli přidaní spolu s playlisty (starší žánrové záznamy mimo playlisty, např. Led Zeppelin/Dire Straits/Mandrage v žánru Rock, zůstaly nedotčené).
- Zůstávají ti, kteří dál koncertují i v jiné sestavě nebo sporadicky – např. Foreigner, Yes, Twisted Sister (po odchodu Dee Snidera se Sebastianem Bachem; sám Dee Snider už nevystupuje, takže je pryč), The Jacksons, Pendragon, Wanastowi Vjecy, Krucipüsk. Rush zůstává taky: Jean myslel, že už nehraje, ale Rush se vrátili a v letech 2026–2027 koncertují na turné Fifty Something (s Anikou Nilles místo Neila Pearta).
- Ověření: py_compile OK, funkční test – Led Zeppelin, Rainbow, Motörhead, The Beatles, Dire Straits, Mandrage a Marta Kubišová už nejsou známá kapela; Rush, Pendragon, Twisted Sister, Foreigner, Yes, Wanastowi Vjecy, Krucipüsk, Dead Daisies i Deathstars známá kapela zůstávají; Jiří Korn žánr Pop, Korn Metal. Mobilních souborů jsem se nedotkl, nic jiného se neměnilo.
- Balíček má soubory přímo v kořenu zipu. Jean na GitHub nahrává jen hlidac.py. Pročištění se v datech projeví po dalším běhu hlídače.

## Kapely z velkých českých akcí za posledních deset let – 19. 12. 2026
- Jean: nahrát balíček s aktualizovanými kapelami na GitHub a navíc se podívat na kapely, které v České republice hrály za posledních deset let; pokud některou v seznamu známých kapel nemáme, přidat ji. Upřesnil: opravdu ve větších halách, na letištích, stadionech a podobně, ne malé kluby. Jen živé kapely, které opravdu koncertují, rock/metal/pop/rap/hip hop.
- Kontrola: prošly se velké akce 2016–2026 – O2 arena, Letiště Letňany, stadion Eden, Sportovní hala Fortuna, Forum Karlín/O2 universum jako spodní hranice a headline jména festivalů Rock for People, Colours of Ostrava, Masters of Rock, Brutal Assault, Metalfest, Rock Castle a Basinfirefest (Live Nation CZ, Ticketmaster CZ, Pragokoncert, Obscure Promotion). Chybějící jména se porovnala se všemi seznamy v hlidac.py včetně ZNAME_KAPELY, aby nevznikaly duplicity.
- Oprava jen v hlidac.py: přidáno 147 interpretů – 128 světových do známých světových kapel a 19 českých/slovenských do známých domácích kapel. Příklady: The Cure, Marilyn Manson, Apocalyptica, Dimmu Borgir, Skillet, Body Count, The Prodigy, Franz Ferdinand, Biffy Clyro, Weezer, The Killers, Florence + The Machine, Nick Cave & The Bad Seeds, My Chemical Romance, Gorillaz, The Weeknd, Ariana Grande, Katy Perry, OneRepublic, Lewis Capaldi, Sam Smith, Zara Larsson, Avril Lavigne, Halsey, Lorde, Pitbull, Tyler, The Creator, Die Antwoord, Kneecap a z domácích Kontrafakt, Kapitán Demo, Ektor, Argema, Mikolas Josef, Adam Mišík, Barbora Poláková, Marika Gombitová, Leoš Mareš a Lunetic. K nim přibyly žánry (Metal 54, Rock 31, Pop 50, Rap 12), aby koncerty prošly i žánrovým filtrem.
- Vynechaní jsou rozpadlí/nekoncertující (Sum 41, Anti-Flag, You Me at Six, Refused, Shaka Ponk, Turisas), ti bez potvrzeného turné 2025–2027 (Paramore, George Ezra, The 1975, Måneskin na pauze) a folk (Faun, d'Artagnan). Pozor na pasti: Rage, The Hu a Kissin' Dynamite v seznamu opravdu chyběly (bylo tam jen „rage against“, „the human league“ a „kiss“), teď tam jsou jako celá jména.
- Ověření: py_compile OK, funkční test – The Cure, Marilyn Manson, Body Count, The Weeknd, Kontrafakt, Argema, Rage, The Hu, Kissin' Dynamite i Tyler, The Creator v MeetFactory/na Flédě projdou filtrem se správným žánrem; neznámá kapela v MeetFactory dál neprojde; Jiří Korn mega False a žánr Pop, Korn mega True, Dead Daisies a Deathstars projdou. Mobilních souborů jsem se nedotkl, nic jiného se neměnilo.
- Balíček má soubory přímo v kořenu zipu. Na GitHub se nahrává jen hlidac.py. Noví interpreti se v datech projeví po dalším běhu hlídače.

- 19. 12. 2026: z návodu ve všech pěti jazycích odstraněna část o zdrojích koncertů (Jean: není to důležité), verze gigradar-v69. Nahrává se index.html a sw.js.

## v70 – návod bez věty o nápadu/tipu (19. 12. 2026)
- Z návodu ve všech pěti jazycích odstraněna věta „Máš-li nápad nebo tip na vylepšení, napiš autorovi…“ pod odstavcem o zamítnutých kapelách; kontakt dole v panelu Kontakt a zpětná vazba i patička zůstávají.
- Verze zvýšena na gigradar-v70. Nahrávají se jen index.html a sw.js.

## Oprava odkazu na vstupenky Brutal Assault (19. 12. 2026)
- Odkaz https://brutalassault.cz/cs/vstupenky házel Chybu 500, opraveno na https://brutalassault.cz/cs/tickets (3 výskyty v hlidac.py). Nic jiného se neměnilo. Nahrává se jen hlidac.py.

## Pojistka odkazu Brutal Assault při zápisu dat (19. 12. 2026)
- V živých datech zůstal u 17 kapel Brutal Assaultu starý odkaz https://brutalassault.cz/cs/vstupenky (chyba 500), protože festivaly se v rychlém režimu znovu nenačítají a pojistka drží staré záznamy. Přidána pojistka před zápisem dat: starý odkaz se ve všech záznamech přepíše na https://brutalassault.cz/cs/tickets. Nic jiného se neměnilo. Nahrává se jen hlidac.py.

## 19. 12. 2026 – festivaly jen headlineři
Jean: na festivalech nezobrazovat všechny účinkující, stačí headlineři, z každého dne tři nejlepší kapely. hlidac.py: _jen_headlineri() pouští z festivalových zdrojů (Pragokoncert festivaly i České festivaly) nejvýš 3 kapely na festival a den, přednost mega, pak světové/domácí hvězdy, oblíbené a známé kapely, při shodě pořadí v programu. Stejný strop platí i v poslední pojistce před zápisem dat pro staré záznamy držené pojistkou. Pojistka odkazu Brutal Assault (cs/vstupenky -> cs/tickets) zachována.

## v71 – zelená tečka i u země/města (19. 12. 2026)
- Jean: když svítí zelená kontrolka na tlačítku Filtry, má svítit i u toho nastavení, kvůli kterému svítí. Zelená tečka je teď i u volby země, když zvolená země neodpovídá jazyku aplikace (např. Rakousko při češtině), a u volby města, když je zvolené konkrétní město místo celé země (např. Brno). Může svítit i obojí. Čeština + Česko + všechna města = nesvítí nic.
- Věta o tečce doplněna do návodu ve všech pěti jazycích. Nic jiného se neměnilo, mobilní vzhled jinak zachován.
- Verze zvýšena na gigradar-v71. Nahrávají se jen index.html a sw.js.

## v72 – tlačítko Program festivalu (19. 12. 2026)
- Jean: jen u festivalů tlačítko „Program festivalu“, které odkazuje na program festivalu, aby šlo vidět všechny kapely, ne jen headlinery.
- hlidac.py: ke každému festivalovému záznamu přibylo pole festivalProgramUrl s oficiálním programem festivalu (adresy ověřeny 19. 12. 2026): Brutal Assault brutalassault.cz/cs/line-up, Rock for People rockforpeople.cz/lineup/, Basinfirefest basin.cz/cs/line-up, Mighty Sounds mightysounds.cz/rocnik/<rok>, Colours of Ostrava colours.cz/ucinkujici/, Czech Death Fest mgcdf.cz/en/bands, Rock Castle rockcastle.cz/cs/program, Masters of Rock mastersofrock.cz/cs/program, Ostrava v plamenech ostravavplamenech.cz, Metalfest metalfest.cz/cs/program. Program se doplňuje i starým záznamům drženým pojistkou při zápisu dat; u neznámého festivalu bez ověřeného programu zůstává pole prázdné a tlačítko se nezobrazí.
- index.html: tlačítko 🎪 Program festivalu jen na kartách festivalů s odkazem, pod tlačítkem Vstupenky, vzhled jako ostatní tlačítka (kovový štítek, oranžový okraj, i ve světlém režimu), ve všech pěti jazycích. Věta o tlačítku doplněna do návodu ve všech pěti jazycích. Zelená tečka u země/města (v71) zachována, mobilní vzhled jinak beze změny.
- Verze zvýšena na gigradar-v72. Nahrávají se hlidac.py, index.html a sw.js.

## v73 – bez přepínače Mega ze zahraničí (19. 12. 2026)
- Jean: tlačítko/přepínač „Mega ze zahraničí“ v Koncertech odstranit, neví, k čemu tam je.
- index.html: přepínač odstraněn z filtrů, zmínky o něm odstraněny z návodu ve všech pěti jazycích (v odstavci o označení koncertů i o oblíbených kapelách). Dosavadní výchozí chování zachováno natvrdo: od každé mega kapely se v Koncertech ukáže jen jeden termín, přednostně ve zvolené zemi, jinak nejbližší z okolní země. Staré uložené nastavení megaAbroad v prohlížeči se už nepoužívá.
- Zelená tečka u země/města (v71) i tlačítko Program festivalu (v72) zachovány, mobilní vzhled jinak beze změny.
- Verze zvýšena na gigradar-v73. Nahrávají se jen index.html a sw.js.

## 19. 12. 2026 – návod: proč svítí kontrolka Filtry (v74)
- V návodu ve všech pěti jazycích srozumitelněji: když zelená kontrolka na tlačítku Filtry svítí a uživatel neví proč, zelené tečky u volby země a města ukazují přesně to nastavení, kvůli kterému svítí (tečka u města = vybrané jen jedno město, tečka u země = jiná země než jazyk aplikace).
- Odstranění tlačítka Mega ze zahraničí (v73) zachováno, verze zvýšena na gigradar-v74.

## v75 – hledání nesmí najít text přes hranici slov (19. 12. 2026)
- Jean vyhledal „Kaba“ a ukázala se Batushka (Basinfirefest, Spálené Poříčí): hledání spojovalo slova názvu bez mezer a „kaba“ vzniklo přes hranici Batushka+Basinfirefest.
- index.html: matchesNormalizedQuery už nehledá v textu spojeném bez mezer ani souvislý text přes hranici slov. Každé slovo dotazu musí být začátkem některého slova názvu kapely/akce; omylem rozdělené slovo („JA R“) se spojí a musí být začátkem jednoho slova názvu. Dál funguje Kabát bez diakritiky i „kaba“ jako začátek slova, J.A.R. s tečkami jen přesně (Jarka Nohavicu ani Jean-Michela Jarreho nenajde), více slov v libovolném pořadí a začátky slov.
- Ověření: funkční test 22 příkladů OK (kaba/Kabát/Batushka/J.A.R./Jarek a další), syntaxe JS OK.
- Verze zvýšena na gigradar-v75. Nahrávají se jen index.html a sw.js.

## v76 (19. 12. 2026)
- Prázdný výsledek hledání kapely nově říká „Skupina X nemá žádný ohlášený koncert.“ s názvem přesně jak ho uživatel napsal, ve všech pěti jazycích.

## v77 – hledání jen v názvu kapely (19. 12. 2026)
- Jean upřesnil: vyhledávání má vždy najít pouze a jenom tu kapelu, kterou napíše, u kohokoliv, ne jen u Kabátu.
- index.html: hledá se jen v názvu kapely (pole band), ne v názvu akce, festivalu, místě ani městě. Dotaz musí odpovídat začátku názvu kapely nebo začátkům slov názvu kapely; více slov názvu kapely v libovolném pořadí dál funguje, J.A.R. s tečkami dál jen přesně (Jarka Nohavicu nenajde). „kaba“ najde Kabát, ne Batushku; „batushka“ najde Batushku; „basin“ nenajde kapely z Basinfirefestu.
- Zpráva „Skupina X nemá žádný ohlášený koncert.“ zachována ve všech pěti jazycích, věta o hledání jen v názvu kapely doplněna do návodu ve všech pěti jazycích.
- Ověření: funkční test 19 příkladů OK, syntaxe JS OK.
- Verze zvýšena na gigradar-v77. Nahrávají se jen index.html a sw.js.

## 19. 12. 2026 – našeptávání kapel při hledání (v78)
- Už po dvou písmenech se pod vyhledávacím polem nabízejí jména kapel
  (známé kapely v aplikaci, oblíbené a kapely z dat koncertů), bez
  diakritiky, nejvýš 8 návrhů; klepnutí vyplní hledání a hned vyhledá.
- Hledání jen v názvu kapely (v77) zachováno, věta doplněna do návodu
  ve všech pěti jazycích, verze v sw.js gigradar-v78.

## 19. 12. 2026 – oranžové písmo v našeptávači (v79)
- Písmo návrhů kapel v našeptávači je teď oranžové jako tlačítka
  (tmavý režim --orange-bright, světlý režim --orange-dark kvůli
  čitelnosti na světlém pozadí). Nic jiného se neměnilo, verze
  v sw.js gigradar-v79. Nahrávají se jen index.html a sw.js.

- v80: jména v našeptávači kapel tučně a všechna stejně velká (1.15rem), oranžová zachována.

## 19. 12. 2026 – plakát Stratovarius místo loga Masters of Rock
- Jean: logo Masters of Rock u Stratovarius (Metalfest 2027) je
  v kartě úplně vyhozené, má to tam být pěkně. Zdroj dodával jen
  fallback logo og_mor_fallback.png.
- hlidac.py: jen tenhle fallback obrázek u Stratovarius se nahrazuje
  pěknou fotkou kapely se zlatým logem Stratovarius
  (rockhard.gr, JPEG 1080x630, ověřeno vizuálně i s cizím refererem,
  HTTP 200). Jiné plakáty Stratovarius ze zdrojů zůstávají beze změny.
- Nahrává se jen hlidac.py, projeví se při příštím běhu hlídače.

## 19. 12. 2026 – štít Masters of Rock místo fotky Stratovarius
- Jean upřesnil: u Stratovarius/Metalfestu má být hezké logo
  Masters of Rock, ten červený štít, klidně místo fotky kapely.
- hlidac.py: fallback og_mor_fallback.png i dřív přidaná fotka
  Stratovarius (rockhard.gr) se nahrazují obrázkem červeného štítu
  Masters of Rock (viberate CDN, JPEG 1173x1173, ověřeno vizuálně
  i načtení s cizím refererem, HTTP 200). Jiné plakáty Stratovarius
  ze zdrojů zůstávají beze změny.
- Nahrává se jen hlidac.py, projeví se při příštím běhu hlídače.

## v81 – webová verze: zrušený koncert, voliče, plechové pozadí (19. 12. 2026)
- Jean balík schválil s hlavní podmínkou nerozhodit mobilní verzi: všechny tři úpravy jsou jen v media query pro větší šířku (min-width 761 px), mobilní vzhled i chování beze změny.
- Zrušený koncert na webu: větší červené razítko i štítek ZRUŠENO (text z překladů, všech pět jazyků), silněji červeně přeškrtnutý nápis, datum i meta a velký červený kříž přes fotku. Přesunutý koncert se nemění.
- Voliče jazyka, země a města na počítači: nativní rozbalovací seznam dědil bílou barvu písma voliče na bílém pozadí seznamu, volby nebyly vidět. Volby mají tmavé písmo na světlém pozadí, volič je nad nýtovým překryvem panelu a bez clip-path.
- Pozadí webové verze: stejný černý nýtovaný plech pozadi.jpg jako v mobilu, opakovaný v původní velikosti 800 px místo roztažení přes širokou obrazovku, jiskrový překryv (žluté tečky) na desktopu vypnutý. Stejný plech je i pod kartami jednotlivých koncertů, hlavičkou a panely. Světlý režim (staré noviny) se nemění.
- Verze zvýšena na gigradar-v81. Nahrávají se jen index.html a sw.js.
- Příčina desktopových potíží: v CSS chyběla uzavírací závorka mobilní media query (max-width 430px), takže všechny následující styly (textury plechu pozadi/panel/karta, světlý režim, odsazení od šroubů, spodní navigace) platily jen na mobilu a na počítači vůbec; desktop měl jen základní gradient s jiskrami. Závorka doplněna – mobilu se nic nemění, styly tam platily už předtím, desktop je teď dostane taky.

## v82 – hledání kapely vedle Filtry / Řazení (19. 12. 2026)
- Jean: vyhledanou kapelu (např. Faith No More) nešlo na stránce
  Koncerty zrušit, křížek byl jen na Novinkách. Vyhledávací pole
  přesunuto z Novinek do proužku vedle tlačítka Filtry / Řazení,
  mezi něj a počet koncertů (počet zůstal). Proužek je vidět na
  Novinkách i Koncertech, takže hledání s červeným křížkem jde
  zrušit na obou stránkách. Na úzkém mobilu se pole zalomí na
  druhý řádek téhož proužku v plné šířce, na webu je v jednom
  řádku mezi Filtry a počtem.
- Našeptávač kapel přesunut s polem a dál funguje; psaní i
  tlačítko Vyhledat na Koncertech překreslí seznam Koncertů a
  počet, Enter/Vyhledat posune na aktuální seznam.
- Věta o hledání v návodu upravena ve všech pěti jazycích.
  Verze v sw.js gigradar-v82. Nahrávají se jen index.html a sw.js.

## v83 – kontrolka ve vyhledávání, všechny kontrolky problikávají (19. 12. 2026)
- Jean: vyhledávací pole s křížkem musí být na Novinkách i na
  Koncertech (v82 zachováno, na mobilu zalomení na další řádek
  proužku vedle Filtry / Řazení) a ve vyhledávacím poli má svítit
  kontrolka, dokud je vyhledaná kapela, aby bylo jasné, proč je
  vidět třeba jen jedna kapela. Křížkem ✕ hledání i kontrolka zmizí.
- Všechny kontrolky (Filtry, země, město, vyhledávání) plynule
  přecházejí zelená–žlutá a zpět (1,2 s), dokud je filtr zapnutý
  nebo jsou písmena ve vyhledávacím poli; po vymazání zhasnou. Při
  prefers-reduced-motion svítí klidně zeleně. Popisek pro čtečky
  doplněn do aria-label vyhledávacího pole ve všech pěti jazycích.
- Věta o problikávajících kontrolkách doplněna do návodu ve všech
  pěti jazycích (hledání kapely i odstavec o filtrech).
  Verze v sw.js gigradar-v83. Nahrávají se jen index.html a sw.js.

## v84 – návod: webová verze pro počítač (19. 12. 2026)
- Jean: do nápovědy přidat, že aplikaci je možné používat i ve
  webové verzi pro počítač. Věta doplněna do návodu ve všech pěti
  jazycích (odstavec Počítač před Zástupcem na plochu): stačí
  v prohlížeči otevřít stejnou adresu jako v mobilu, nic se
  neinstaluje a všechno funguje stejně.
- Vyhledávání na Novinkách i Koncertech a problikávající
  kontrolky (v83) zachovány. Verze v sw.js gigradar-v84.
  Nahrávají se jen index.html a sw.js.

## v85 – úklid komentářů (19. 12. 2026)
- Z kódu a tohoto souboru odstraněny zmínky o pomocníkovi jako
  tvůrci. Verze v sw.js
  gigradar-v85. Nahrávají se index.html, sw.js a OPRAVA.md.
