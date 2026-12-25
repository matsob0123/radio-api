# Szybka konfiguracja po polsku

## Home Assistant OS
1. Rozpakuj ZIP. Jeśli repozytorium jest już na GitHubie, dodaj jego adres do sklepu dodatków. Do instalacji lokalnej skopiuj katalog radio_api do /addons/radio_api.
2. Zainstaluj Matsob Radio API.
3. W konfiguracji ustaw własny admin_token.
4. W sekcji Sieć zmień port 8080/tcp na wolny port hosta, np. 18080. Zapisz i uruchom dodatek.
5. Otwórz http://IP_HOME_ASSISTANT:18080/gui/ i dodaj stacje.

## Reverse proxy oraz AdGuard
- W reverse proxy ustaw przekierowanie HTTP do IP Home Assistanta oraz wybranego portu (np. 18080).
- Dla starszych odbiorników wirtualny host musi nasłuchiwać na 80/HTTP, bez wymuszania HTTPS.
- Dla nowszych odbiorników Airable ustaw host airable.wifiradiofrontier.com z TLS na 443. Nie każde radio akceptuje certyfikat self-signed.
- W AdGuard Home dodaj lokalne DNS Rewrite domeny airable.wifiradiofrontier.com, assets.wifiradiofrontier.com oraz właściwej domeny producenta (np. hama.wifiradiofrontier.com). Adres docelowy to IP reverse proxy, niekoniecznie IP Home Assistanta.
- Nie zmieniaj DNS domen aktualizacji firmware ani NTP. Nie wystawiaj serwera do internetu.
- Ustaw DNS odbiornika na AdGuard, zrestartuj radio i sprawdź logi dodatku.

## Docker
W katalogu repozytorium wykonaj ./setup.sh docker. Port zmieniasz w .env pod HTTP_PORT. Token administratora odczytasz z .env. Web UI działa pod /gui/.

AppArmor jest dostarczony w radio_api/apparmor.txt. Profil wymaga potwierdzenia na rzeczywistym HAOS. Testy API przeszły lokalnie; nie testowano połączeń z fizycznymi radiami.

## Nowości w wersji 1.1.0

- Polski panel WWW z trybem jasnym i ciemnym, edycją stacji, filtrowaniem, ulubionymi i diagnostyką.
- Podcasty RSS/Atom: dodaj adres kanału, zapisz, następnie odśwież kanały.
- Import M3U i JSON oraz eksport i automatyczna poprzednia kopia konfiguracji.
- W HA można niezależnie skonfigurować port HTTP (8080/tcp) oraz opcjonalny HTTPS (8443/tcp). Przy reverse proxy zazwyczaj wystarczy HTTP, a bezpośredni SSL pozostaje wyłączony.
- Z opcją ssl_enabled można podać certfile i keyfile z katalogu /ssl. Wtedy należy włączyć mapowanie 8443/tcp na wolny port.
- Windows: w PowerShell uruchom .\setup.ps1 docker. Linux: ./setup.sh docker.
- Opcjonalna lokalna historia maksymalnie 50 pozycji (history_enabled).
- Jeśli chcesz korzystać z lokalnych RSS na NAS, włącz allow_private_feeds. Domyślnie prywatne adresy RSS są blokowane z powodów bezpieczeństwa.

Pełne informacje znajdują się w README.md.
