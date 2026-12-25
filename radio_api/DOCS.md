# matsob0123 Radio API | Home Assistant OS

## Jeden dodatek, wszystkie protokoły

Zainstaluj tylko jeden dodatek `radio_api`. Nie instaluj osobno Airable, Frontier ani vTuner. Wszystkie adaptery działają jednocześnie, korzystają z tej samej listy stacji, folderów, ulubionych i pamięci podręcznej. Nie trzeba wybierać protokołu w konfiguracji. Odbiornik wybiera go przez oryginalną domenę i ścieżkę żądania.

| Rodzina | Protokół | Port widziany przez radio | Funkcje |
| --- | --- | --- | --- |
| Frontier Smart / Airable | JSON | HTTPS 443 | Katalog, stacje, podcasty, odtwarzanie |
| Frontier Silicon / Nuvola | XML | HTTP 80 | Login, menu, stacje, presety i podcasty |
| vTuner | XML | HTTP 80 | Login, menu, wyszukiwanie, ulubione, statxml, odtwarzanie |
| Airable Assets | Obrazy | HTTPS 443 | Lokalny domyślny obraz i aliasy logo |
| Panel administracyjny | HTTP lub HTTPS | Lokalne porty według ustawień | Jeden katalog dla wszystkich |

Obsługa vTuner jest nowym adapterem zgodności podstawowego protokołu, nie pełną kopią usługi producenta. Nie wszystkie modele posługują się identycznymi żądaniami. Nie ma gwarancji zgodności z każdym firmware. Odbiorniki odtwarzają podane adresy strumieni bezpośrednio, bez proxy audio, transkodowania i bez wymuszania zmiany HTTPS na HTTP.

## 1. Instalacja lub aktualizacja

1. W Home Assistant wybierz Ustawienia > Aplikacje/Dodatki > Sklep > menu trzech kropek > Repozytoria.
2. Dodaj `https://github.com/matsob0123/radio-api` po umieszczeniu całego repozytorium na GitHub. Z ZIP możesz też skopiować folder `radio_api` do `/addons/radio_api` przez dostęp do udziału addons (np. Samba). Odśwież sklep i wybierz dodatek lokalny.
3. Zainstaluj **matsob0123 Radio API**. Jeżeli aktualizujesz, zrób pełną kopię dodatku. Slug dodatku i format stations.json nie uległy zmianie. Nie odinstalowuj starego dodatku przed wykonaniem kopii.
4. W zakładce Konfiguracja wpisz długi losowy token administratora (np. wygeneruj go lokalnie poleceniem `openssl rand -hex 32`).
5. Ustaw porty według jednego z wariantów poniżej. Uruchom dodatek, zajrzyj do logów i otwórz panel `/gui/`.
6. Dodaj stacje lub zaimportuj M3U. Zapisz zmiany. Pusty katalog po pierwszym uruchomieniu jest zamierzony.

## 2. Domeny DNS: dokładna lista

Dodaj tylko rekordy wymagane przez Twoje urządzenia. Wiele urządzeń w jednym domu może korzystać ze wszystkich rodzin równocześnie. Adres IP wskazuje serwer, który faktycznie odbierze porty 80/443: IP HAOS przy dostępie bezpośrednim, IP reverse proxy przy dostępie przez proxy.

| Urządzenie / rodzina | Domeny do przekierowania | Port |
| --- | --- | --- |
| Nowe Frontier / Airable (np. niektóre Majority) | airable.wifiradiofrontier.com, assets.wifiradiofrontier.com | 443 |
| Hama Frontier (starsze) | hama.wifiradiofrontier.com, hama2.wifiradiofrontier.com | 80 |
| Frontier: wspólne / zapasowe rekordy, jeśli radio o nie pyta | pri.wifiradiofrontier.com, sec.wifiradiofrontier.com, shim-pri.wifiradiofrontier.com, shim-sec.wifiradiofrontier.com | 80 |
| Inna marka Frontier XML | rzeczywista domena producenta w logu DNS, np. nazwa.wifiradiofrontier.com | 80 |
| Yamaha z vTuner | radioyamaha.vtuner.com, radioyamaha2.vtuner.com | 80 |
| Denon / Marantz z vTuner | denon.vtuner.com, denon2.vtuner.com | 80 |
| Starsze Denon (jeśli obserwowane) | radiodenon.com, www.radiodenon.com | 80 |
| Onkyo z vTuner | onkyo.vtuner.com, onkyo2.vtuner.com | 80 |
| Grundig z vTuner | grundig.vtuner.com, grundig2.vtuner.com, grundig.radiosetup.com, grundig2.radiosetup.com | 80 |
| Inna marka używająca vTuner | rzeczywista domena w domenie vtuner.com z logu DNS | 80 |

Nazwy domen nie potwierdzają zgodności każdego modelu. Frontier XML i vTuner mają podobne ścieżki setupapp, ale inne warianty odpowiedzi. Adapter wybiera vTuner na podstawie Host. Nie usuwaj ani nie zmieniaj oryginalnego Host w reverse proxy.

Nie przekierowuj `time.wifiradiofrontier.com` (NTP) ani `update.wifiradiofrontier.com` (firmware). Ten dodatek nie zastępuje NTP, aktualizacji firmware ani Spotify Connect. Nie stosuj globalnego wildcard DNS. Jeśli domena czasu nie działa, rozwiąż to oddzielnie za pomocą zaufanego NTP; sam HTTP nie jest NTP.

### AdGuard Home na HAOS lub osobnym serwerze

1. W AdGuard Home otwórz Filtry > Przekierowania DNS (DNS rewrites).
2. Dodaj każdą wymaganą nazwę oddzielnie, a jako IP wpisz np. 192.168.1.10 (proxy) lub 192.168.1.20 (HAOS bez proxy).
3. Dla Airable dodaj **obie** domeny. Jeżeli masz starszą Hama i Yamahę, dodaj także po dwie odpowiednie domeny XML/vTuner.
4. W konfiguracji sieci radia ustaw DNS na IP AdGuard Home, nie na port dodatku. Jeśli radio pozwala, drugi DNS ustaw na ten sam lokalny resolver lub inny resolver z identycznymi regułami; publiczny DNS może ominąć przekierowania.
5. Otwórz dziennik zapytań AdGuard, filtruj po IP radia. Sprawdź, czy zwracane są lokalne adresy IPv4, a nie publiczne. W razie potrzeby usuń cache DNS i uruchom radio ponownie.
6. Jeśli urządzenie dostaje publiczny adres przez IPv6 lub korzysta ze sztywnego publicznego DNS, popraw ustawienia DHCP/DNS w jego sieci. Nie przekierowuj ruchu całego Internetu do dodatku.

Pi-hole: użyj Local DNS > DNS Records z tymi samymi nazwami i IP. Możesz również wygenerować listę rekordów lokalnych poleceniem z repozytorium (na komputerze, nie w konsoli HA): `python scripts/dns_records.py 192.168.1.10 --profile all --format adguard`. Wybierz tylko potrzebne domeny z wyniku; skrypt nie zmienia konfiguracji serwera DNS. Sam dodatek nie uruchamia DNS na porcie 53, dzięki czemu nie koliduje z AdGuard Home.

## 3. Wariant A: dostęp bezpośredni, jeden HAOS

Zakładamy IP HAOS 192.168.1.20 i wolne porty 80 oraz 443. W Konfiguracja > Sieć ustaw:

| Port wewnętrzny dodatku | Port hosta HAOS |
| --- | --- |
| 8080/tcp | 80 |
| 8443/tcp | 443 |

Opcje dodatku:

```yaml
admin_token: "ZASTAP-DLUGIM-LOSOWYM-TOKENEM"
json_base_url: "https://airable.wifiradiofrontier.com"
xml_base_url: ""
radio_browser_enabled: true
history_enabled: true
allow_private_feeds: false
feed_refresh_seconds: 1800
ssl_enabled: true
ssl_auto: true
certfile: fullchain.pem
keyfile: privkey.pem
```

Skieruj wymagane domeny na 192.168.1.20. Przy pierwszym uruchomieniu dodatek sam tworzy certyfikat RSA 4096, SHA-256, ważny 3650 dni, z CN Airable i SAN dla airable oraz assets. Nie musisz uruchamiać openssl ręcznie. Para jest przechowywana w /data/tls i nie zmienia się po restarcie. To certyfikat lokalny, niepublicznie zaufany. Niektóre odbiorniki sprawdzają certyfikaty i mogą odmówić połączenia.

Panel: http://192.168.1.20/gui/. Jeśli port 80 lub 443 jest zajęty (np. przez Nginx Proxy Manager), nie zatrzymuj istniejących usług, tylko użyj wariantu B.

## 4. Wariant B: reverse proxy, dowolny port HAOS

Przykład: HAOS 192.168.1.20, proxy 192.168.1.10, port backendu 18080.

1. W dodatku ustaw `ssl_enabled: false`, pozostaw `ssl_auto: true`, `xml_base_url: ""` i standardowy `json_base_url`. TLS będzie kończył się na proxy.
2. W Konfiguracja > Sieć wpisz 18080 w polu 8080/tcp, a 8443/tcp pozostaw niewystawiony. Możesz użyć innego wolnego portu, np. 8095.
3. W Nginx Proxy Manager utwórz Proxy Host dla obu Airable domen i ustaw Scheme HTTP, Forward Hostname/IP 192.168.1.20, Forward Port 18080. W zakładce SSL wybierz lokalny certyfikat obejmujący obie domeny.
4. Utwórz drugi Proxy Host z domenami starszych Frontier, vTuner i innymi rzeczywiście używanymi przez radia. Ten sam backend HTTP 192.168.1.20:18080. Nie włączaj Force SSL, przekierowania do logowania ani Basic Auth.
5. Zachowaj oryginalny nagłówek Host, Authorization i pełną ścieżkę z query string. Nie dodawaj podścieżki /radio. Wszystkie domeny mogą wskazywać jeden backend.
6. Ogranicz dostęp do LAN/VLAN radia. Nie wystawiaj portów publicznie i nie włączaj przekierowań WAN.
7. DNS wszystkich używanych domen kieruj na 192.168.1.10 (proxy), NIE 192.168.1.20 (backend).

DNS nie przenosi portu. Odbiornik nadal łączy się na 80/443, pomimo portu 18080 w HAOS.

### Certyfikat dla reverse proxy

Jeśli TLS jest kończony w proxy, aplikacja nie może automatycznie wpisywać klucza do obcego kontenera. Możesz tymczasowo lub stale włączyć `ssl_enabled: true` i `ssl_auto: true`, zostawiając 8443 niewystawiony, aby wygenerować parę /data/tls/cert.pem oraz /data/tls/key.pem. Bezpiecznie skopiuj te dwa pliki z prywatnych danych dodatku i zaimportuj jako Custom Certificate w NPM. Alternatywnie użyj `examples/generate-cert.sh` na zaufanym komputerze. Nie umieszczaj klucza w publicznym repo, zwykłym katalogu www ani w logach. Certyfikat Let's Encrypt dla cudzej domeny nie jest możliwy bez kontroli jej DNS.

Przy własnym certyfikacie bezpośredniego HTTPS: `ssl_enabled: true`, `ssl_auto: false`, podaj nazwy plików w /ssl, np. fullchain.pem i privkey.pem. Dodatek montuje /ssl jedynie do odczytu. Przy zmianie certyfikatu automatycznego zatrzymaj dodatek, wykonaj bezpieczną kopię pary, usuń oba stare pliki i uruchom. Nigdy nie usuwaj tylko jednego pliku.

## 5. Pliki, zapisywanie i kopie

Przy starcie logi dodatku wypisują lokalizacje plików (bez tokenu i zawartości kluczy). Katalog /data jest prywatną przestrzenią tego dodatku, nie katalogiem /config Home Assistant.

| Ścieżka w kontenerze | Zawartość |
| --- | --- |
| /data/options.json | Opcje ustawione w HA, również token. Edytuj przez interfejs HA. |
| /data/stations.json | Wspólny katalog stacji i subskrypcji RSS |
| /data/stations.backup.json | Poprzedni zapis katalogu |
| /data/browser-cache.json | Cache stacji Radio Browser |
| /data/browser-queries.json | Cache zapytań Radio Browser |
| /data/feed-cache.json | Cache odcinków RSS |
| /data/history.json | Opcjonalna historia |
| /data/tls/cert.pem | Automatyczny certyfikat |
| /data/tls/key.pem | Prywatny klucz, nie udostępniaj |
| /ssl | Montowane certyfikaty użytkownika, tylko odczyt |
| /app | Kod w obrazie, zmiany dokonuj w repozytorium |

Pliki tworzą się w miarę użycia funkcji. W HAOS kopia dodatku powinna obejmować /data. Aby zobaczyć faktyczny katalog hosta, mając już uprawniony dostęp do Docker CLI w HAOS, znajdź nazwę kontenera `docker ps --format '{{.Names}}' | grep radio_api`, a potem `docker inspect NAZWA_KONTENERA --format '{{range .Mounts}}{{println .Source " -> " .Destination}}{{end}}'`. Nie zakładaj konkretnego prefiksu sluga repozytorium. Nie włączaj uprawnień privileged ani nie wyłączaj AppArmor tylko w celu odczytu. W panelu można wyeksportować katalog/backup bez dostępu do prywatnych plików.

## 6. Sprawdzenie działania wszystkich protokołów

Na komputerze w tej samej sieci (przykład z proxy):

```sh
nslookup airable.wifiradiofrontier.com
nslookup assets.wifiradiofrontier.com
nslookup denon.vtuner.com
curl http://192.168.1.20:18080/health
curl -H "Host: hama.wifiradiofrontier.com" "http://192.168.1.20:18080/setupapp/hama/asp/BrowseXML/loginXML.asp?token=0"
curl -H "Host: radioyamaha.vtuner.com" "http://192.168.1.20:18080/setupapp/Yamaha/asp/BrowseXML/loginXML.asp?token=0"
curl -H "Host: radioyamaha.vtuner.com" "http://192.168.1.20:18080/setupapp/Yamaha/asp/BrowseXML/loginXML.asp?mac=test"
curl --cacert cert.pem --resolve airable.wifiradiofrontier.com:443:192.168.1.10 https://airable.wifiradiofrontier.com/
curl --cacert cert.pem --resolve assets.wifiradiofrontier.com:443:192.168.1.10 https://assets.wifiradiofrontier.com/logos/default.png -o logo.png
```

Zastąp IP, port i ścieżkę certyfikatu swoimi wartościami. Frontier zwraca EncryptedToken i XML, vTuner zwraca własny EncryptedToken i ListOfItems, Airable zwraca JSON, assets zwraca obraz PNG. Testy z nagłówkiem Host sprawdzają backend niezależnie od DNS. Test z --resolve sprawdza SNI, certyfikat i proxy. Następnie sprawdź prawdziwe radio.

W panelu Diagnostyka znajdziesz listę protokołów, przykładowe domeny i ścieżkę danych. Logi żądań pokazują ścieżkę bez parametrów MAC/token.

## 7. Problemy i ochrona

| Problem | Rozwiązanie |
| --- | --- |
| Menu oryginalnego dostawcy | DNS radia nadal wskazuje oryginał. Sprawdź log zapytań i drugi DNS. |
| vTuner zwraca złe menu | Zachowaj oryginalny Host i sprawdź domeny rezerwowe. |
| Połączenie odrzucone | Proxy/HA nie nasłuchuje na 80/443 lub firewall blokuje. |
| Brak obrazków | Skontroluj assets, certyfikat i ścieżkę /logos/default.png. Zewnętrzne logo zależy od adresu stacji. |
| Nie odtwarza mimo listy | Starszy model może wymagać strumienia HTTP MP3/AAC; nie każdy obsługuje HTTPS, HLS lub playlisty. |
| Błąd startu | Sprawdź porty, AppArmor, opcje i certyfikaty. |
| Nieznany endpoint | Sprawdź logi dodatku i zgłoś zanonimizowane: model, firmware, Host i ścieżkę bez MAC/tokenów. |

AppArmor jest włączony. Profil pozwala na działanie Pythona, OpenSSL, sieć i zapis w /data. Nie potrzeba privileged ani host_network. Katalog radiowy jest dostępny bez uwierzytelnienia na zaufanym LAN, edycja wymaga tokenu. Radio Browser i RSS pobierają metadane; można wyłączyć zewnętrzne zapytania do katalogu i nie dodawać RSS.

## Źródła protokołów

- https://github.com/KIMB-technologies/Radio-API oraz https://github.com/kimbtech/WiFi-RadioAPI (Frontier XML i JSON)
- https://github.com/seife/frontier-airable oraz https://github.com/rhaamo/pyrable (Airable)
- https://github.com/milaq/YCast (vTuner: nazwy domen, struktura XML i mechanizmy nawigacji)
- https://github.com/wluberti/denonAVR-vTuner (wariant radiodenon.com; zgodność tego modelu niezweryfikowana)
- https://developers.home-assistant.io/docs/apps/configuration/ (opcje dodatku)

## Błędy HTTP i timeout (1.2.1)

Jeżeli TLS jest wyłączony, port backendu 8080/tcp przyjmuje wyłącznie HTTP. W Nginx Proxy Manager ustaw Forward Scheme: http, nawet jeśli klient używa HTTPS. Port hosta sprawdź w Konfiguracja > Sieć. Przy bezpośrednim TLS włącz ssl_enabled i wystaw 8443/tcp jako 443. Nie kieruj HTTPS na 8080. Błędne żądania są odrzucane bez wyjątku w loggerze; bezczynne połączenia są zamykane po 10 sekundach. Sprawdź /health po aktualizacji. Nie usuwaj dodatku ani danych /data.

## Debug i urządzenia (1.2.2)

W konfiguracji dodatku ustaw `log_level: DEBUG`, zapisz i uruchom ponownie. W panelu GUI zaloguj się tokenem administratora i wybierz **Debug / urządzenia**. Widok działa także przy INFO, przechowuje maksymalnie 500 zdarzeń w RAM i odświeża się co 3 sekundy. Filtruj po IP, domenie, User-Agent lub statusie. Eksport JSON zawiera metadane sieciowe, nie nagłówki Authorization ani parametry URL; przed udostępnieniem sprawdź IP i User-Agent. Restart usuwa bufor.

Przy Nginx Proxy Manager połączenia TCP i TLS radia kończą się w proxy. Radio API widzi wyłącznie połączenia przekazane do backendu. X-Forwarded-For jest informacją deklarowaną przez proxy, nie dowodem tożsamości. Sprawdź logi access/error Nginx i zapytania DNS AdGuard według IP radia. Zachowaj Host i X-Forwarded-For w proxy. Jeżeli nie ma żadnego żądania, sprawdź ruch na porcie 443 na hoście proxy, w tym TLS ClientHello, SNI i ewentualne alerty. Nie zmieniaj portu HTTP na HTTPS bez włączenia TLS. Przy bezpośrednim TLS aplikacja pokazuje wynik handshake, wersję TLS i szyfr.

Docker: ustaw `LOG_LEVEL=DEBUG` w `.env` i wykonaj `docker compose up -d`. Po diagnostyce wróć do INFO.


## 9. Tryb zgodności z pyrable / Philips FS2340 (wersja 1.2.3)

Projekt `rhaamo/pyrable` opisuje działający przykład dla Philips TAPR802 z firmware FS2340.
Nie instalujemy osobnego pyrable. Udostępniamy drugi wariant odpowiedzi JSON we wspólnym
serwerze z niezmienionym katalogiem stacji, Frontier XML, vTuner i panelem administratora.
To jest niezależnie napisana zgodność na podstawie publicznej dokumentacji zachowania
endpointów, bez kopiowania plików źródłowych pyrable (w skontrolowanym repozytorium
nie znaleziono pliku licencyjnego).

**Standardowo** `airable_compatibility: standard` zachowuje dotychczasowe API.
Jeżeli urządzenie z Airable nie rozpoznaje katalogu, spróbuj:

```yaml
airable_compatibility: pyrable
```

W Home Assistant: Dodatek > Konfiguracja > `airable_compatibility` > `pyrable` > Zapisz > Restart.
W Dockerze ustaw `AIRABLE_COMPATIBILITY=pyrable` i odtwórz kontener.

W trybie `pyrable`:

- `GET /` zwraca `id: ["airable", "listing", "index"]` i link do `x_streams`.
- `GET /frontiersmart/x_streams` zwraca `network` i listę stacji z ID 1, 2, 3 itd.
- `GET /frontiersmart/radio/1` zwraca metadane pierwszej stacji.
- `GET /frontiersmart/radio/1/play` zwraca JSON `redirect` z prawdziwym URL strumienia.
- `GET /frontiersmart/directory/stations` nadal działa; pozostałe adaptery są niezmienione.

**Uwaga:** numery 1, 2, 3 zależą od kolejności stacji. Po zmianie kolejności
zapisane presety radia mogą wskazać inny strumień. W pozostałych endpointach
unikatowe tekstowe ID są nadal wspierane.

Test z Windows CMD (przez istniejący proxy, po zmianie trybu):

```cmd
curl.exe -vk https://airable.wifiradiofrontier.com/
curl.exe -vk https://airable.wifiradiofrontier.com/frontiersmart/x_streams
curl.exe -vk https://airable.wifiradiofrontier.com/frontiersmart/radio/1
curl.exe -vk https://airable.wifiradiofrontier.com/frontiersmart/radio/1/play
```

Pierwsza odpowiedź musi zawierać `listing`, a druga wpisy z identyfikatorami liczbowymi.
Ostatni test wymaga przynajmniej jednej stacji w katalogu. `-k` pomija sprawdzanie
certyfikatu przez curl; nie dowodzi, że firmware radia zaakceptuje HTTPS.

Jeśli po restarcie radia **w ogóle nie pojawia się TCP/HTTP w panelu debug**, problem
wciąż może leżeć w DNS radia albo w TLS między odbiornikiem a Nginx Proxy Manager.
Urządzenie musi używać AdGuard Home jako DNS (sprawdź dziennik po IP urządzenia).
Błędy handshake i odrzucone żądania sprawdzaj w logach samego Nginx, ponieważ backend
HTTP nie widzi połączeń odrzuconych przed proxy. Wybór trybu pyrable nie naprawi
niezgodnego TLS lub pominiętych reguł DNS.

Źródło zachowania API: https://github.com/rhaamo/pyrable oraz
https://github.com/KIMB-technologies/Radio-API.
