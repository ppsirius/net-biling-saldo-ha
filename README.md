# Saldo net-billing dla Home Assistant

Nieoficjalna integracja Home Assistant szacująca bieżący stan depozytu
prosumenckiego pomiędzy fakturami. Integracja rozdziela koszt energii czynnej
od opłat dystrybucyjnych, dzięki czemu dodatnie saldo nie jest przedstawiane
jako całkowicie darmowa energia z sieci.

> Wyniki są estymacją, a nie oficjalnym saldem ani fakturą. Wartością
> rozstrzygającą zawsze pozostaje rozliczenie sprzedawcy energii.

## Najważniejsze możliwości

- rozliczenie miesięczne RCEm (system RCE nie jest jeszcze obsługiwany),
- pobieranie RCEm z oficjalnej strony PSE,
- wykrywanie i zapamiętywanie skorygowanych cen RCEm,
- działanie na ostatnich zapisanych cenach przy niedostępności PSE,
- mnożnik wartości depozytu `1,23`, stosowany dokładnie jeden raz,
- księga miesięcznych środków wykorzystująca kolejność FIFO,
- oddzielne liczenie energii czynnej oraz kosztów dystrybucji,
- taryfa dwustrefowa G12 — dzień i noc,
- edytowalny przykład stawek PGE Obrót i PGE Dystrybucja na 2026 rok,
- prognozowana kwota nowej faktury,
- informacja, ile kWh dziennych i nocnych można kupić z depozytu,
- gotówkowy koszt przesyłu jednej dodatkowej kWh w dzień i w nocy,
- trzy lokalne scenariusze na 12 miesięcy: pesymistyczny, bazowy i
  optymistyczny,
- prognozowana data wyczerpania salda,
- rejestrowanie nowej faktury jako kolejnego punktu kontrolnego,
- polskie i angielskie nazwy encji.

## Jak działa rozliczenie

Depozyt prosumencki może pokrywać koszt zakupionej energii czynnej. Nie pokrywa
opłat dystrybucyjnych, opłat stałych ani pozostałych opłat ustawowych.

Przykładowy sposób prezentacji jednej kWh:

```text
1 kWh w dzień:
  0,70 zł — energia czynna pobrana z depozytu
  0,55 zł — opłaty płatne gotówką
  1,25 zł — całkowity koszt
```

Kwoty nie są zapisane na stałe — wynikają ze stawek ustawionych podczas
konfiguracji.

Wartość energii oddanej w danym miesiącu jest liczona według RCEm dla tego
miesiąca i powiększana współczynnikiem 1,23. Środki oczekujące na publikację
ceny są pokazywane oddzielnie i nie są traktowane jako już dostępny depozyt.

## Wymagania

- Home Assistant z możliwością instalowania własnych integracji,
- narastający sensor energii pobranej z sieci,
- narastający sensor energii oddanej do sieci,
- jednostka sensorów: `Wh`, `kWh` albo `MWh`,
- konto prosumenckie rozliczane miesięcznie według RCEm,
- saldo depozytu i data z ostatniej faktury.

Najlepiej użyć sensorów pochodzących z dwukierunkowego licznika energii.
Produkcja falownika nie jest tym samym co energia oddana do sieci, ponieważ
część produkcji zostaje zużyta bezpośrednio w domu.

## Instalacja ręczna

1. W katalogu konfiguracyjnym Home Assistant utwórz, jeśli jeszcze nie
   istnieje, katalog:

   ```text
   /config/custom_components
   ```

2. Skopiuj cały katalog:

   ```text
   custom_components/net_billing_saldo
   ```

   do Home Assistant tak, aby końcowa ścieżka wyglądała następująco:

   ```text
   /config/custom_components/net_billing_saldo/manifest.json
   ```

3. Uruchom ponownie Home Assistant.

4. Otwórz:

   **Ustawienia → Urządzenia i usługi → Dodaj integrację**.

5. Wyszukaj **Polish Net Billing Saldo** lub **Saldo net-billing**.

6. Wybierz sensory poboru i oddawania energii, wpisz saldo z ostatniej faktury
   oraz sprawdź wszystkie stawki.

## Instalacja przez HACS jako niestandardowe repozytorium

Po opublikowaniu repozytorium pod adresem dostępnym dla HACS:

1. Otwórz HACS.
2. Wybierz **Integracje**.
3. Otwórz menu i wybierz **Niestandardowe repozytoria**.
4. Wklej adres repozytorium.
5. Wybierz kategorię **Integration**.
6. Pobierz integrację i uruchom ponownie Home Assistant.

Repozytorium zawiera plik `hacs.json`, ale nie znajduje się jeszcze w
oficjalnym katalogu HACS.

## Konfiguracja

### Sensory energii

Podaj dwa różne, narastające sensory:

- import — energia pobrana z sieci,
- eksport — energia oddana do sieci.

Integracja zapisuje wartości początkowe i liczy przyrosty od punktu kontrolnego.
Spadek wartości narastającego sensora jest traktowany jako reset lub wymiana
licznika i zostaje pokazany w stanie diagnostycznym.

### Saldo początkowe

Wpisz **depozyt prosumencki**, a nie całkowitą kwotę faktury ani nadpłatę całego
konta. Podaj również datę punktu kontrolnego.

Jeżeli znana jest wyłącznie jedna łączna kwota, integracja nie zgaduje wieku
składających się na nią miesięcznych środków. Z tego powodu nie przewiduje ich
wygaśnięcia, dopóki nie powstanie własna historia miesięcznych partii.

### Stawki PGE G12

Wbudowane wartości są wyłącznie edytowalnym przykładem:

- sprzedawca: PGE Obrót, taryfa regulowana G12,
- operator: PGE Dystrybucja, taryfa G12,
- okres stawek: 2026 rok.

„PGE G12” nie określa samodzielnie pełnej ceny. Oferta rynkowa może mieć inne
stawki niż taryfa regulowana, a operator dystrybucyjny stanowi odrębną część
faktury. Wszystkie wartości należy porównać z własną fakturą.

Aktualne założenia można zmienić w opcjach integracji.

### Podział dzień/noc

Jeżeli dostępne są osobne narastające sensory poboru w strefie dziennej i
nocnej, można podać oba i uzyskać dokładny podział (`direct_zone_meters`). W
przeciwnym razie integracja dzieli jeden licznik importu według ustawionego
udziału strefy dziennej (`estimated_zone_split`).

### Prognoza roczna

Podaj oczekiwany roczny import i eksport energii. Integracja rozkłada wartości
na miesiące według lokalnego profilu sezonowego i liczy:

- scenariusz pesymistyczny: pobór +10%, eksport −15%,
- scenariusz bazowy: wartości podane przez użytkownika,
- scenariusz optymistyczny: pobór −10%, eksport +15%.

Obliczenia pozostają lokalnie w Home Assistant. Do internetu wysyłane jest
wyłącznie zapytanie o publiczne ceny RCEm PSE.

## Najważniejsze encje

- **Szacowany dostępny depozyt** — środki dostępne po odjęciu energii czynnej.
- **Oczekująca wartość energii oddanej** — przybliżona wartość eksportu, który
  nie został jeszcze przypisany do depozytu.
- **Prognozowany depozyt z oczekującym eksportem** — suma dwóch powyższych.
- **Prognozowana faktura do zapłaty** — energia niepokryta depozytem,
  dystrybucja, inne opłaty zmienne i opłaty stałe.
- **Dostępna energia dzienna/nocna** — maksymalna liczba kWh możliwa do pokrycia
  z aktualnego depozytu przy cenie danej strefy.
- **Dostępna energia według profilu** — realniejsza wartość uwzględniająca
  ustawiony udział stref.
- **Opłaty gotówkowe za dzienną/nocną kWh** — część niepokrywana z depozytu.
- **Depozyt za 12 miesięcy** — wyniki trzech scenariuszy.
- **Przewidywana data wyczerpania depozytu** — pierwszy miesiąc, w którym część
  energii czynnej wymaga dopłaty.
- **Jakość estymacji** — informacja o uproszczeniach lub niedostępności PSE.

Sensor prognozowanej faktury zawiera dodatkowo atrybuty z rozbiciem na energię
czynną, część pokrytą depozytem, dystrybucję dzień/noc, pozostałe opłaty zmienne
i opłaty stałe.

## Wprowadzenie nowej faktury

Po otrzymaniu faktury wywołaj akcję:

```yaml
action: net_billing_saldo.record_invoice
data:
  config_entry_id: "identyfikator_wpisu_integracji"
  balance: 123.45
  invoice_date: "2026-08-18"
```

Integracja zapisze poprzednią prognozę i saldo potwierdzone fakturą, ustawi nowe
saldo początkowe i rozpocznie kolejny okres od aktualnych wskazań liczników.

## Testy

Testy niezależnego silnika nie wymagają instalowania Home Assistant:

```bash
python3 -m unittest discover -s tests -v
```

Obejmują między innymi:

- rozdzielenie energii czynnej i dystrybucji,
- kolejność FIFO,
- mnożnik 1,23,
- wygasanie znanych partii depozytu,
- brak wymyślonej daty wygaśnięcia dla salda o nieznanym wieku,
- dostępne kWh dzień/noc,
- korekty RCEm,
- trzy scenariusze prognozy,
- przypisanie eksportu w następnym miesiącu.

## Ograniczenia obecnej wersji

- brak rozliczenia interwałowego RCE,
- brak automatycznego odczytu faktur PDF i portali sprzedawców,
- brak automatycznej klasyfikacji stref na podstawie zegara taryfowego licznika,
- opłaty stałe są obecnie jedną konfigurowalną kwotą miesięczną,
- prognoza używa lokalnego profilu sezonowego, a nie modelu pogodowego,
- nie wykonano jeszcze porównania z zestawem zanonimizowanych faktur PGE,
- integracja wymaga jeszcze testów w przypiętej wersji środowiska Home Assistant.

## Źródła

- [PSE — miesięczne ceny RCEm](https://www.pse.pl/oire/rcem-rynkowa-miesieczna-cena-energii-elektrycznej)
- [Ustawa o odnawialnych źródłach energii — tekst jednolity](https://eli.gov.pl/api/acts/DU/2026/68/text/U/D20260068Lj.pdf)
- [PGE — ceny energii w taryfie regulowanej na 2026 rok](https://www.gkpge.pl/content/download/eff267b4dc1a772fdca0ca743e12821a/file/ceny-ze-energie-elektryczna-dla-taryfy-dla-energii-elektrycznej-dla-odbiorcow-z-grup-taryfowych-g-zatwierdzone-przez-prezesa-ure-na-okres-od-1-stycznia-2026-do-31-grudnia-2026.pdf)
- [PGE Dystrybucja — taryfa na 2026 rok](https://pgedystrybucja.pl/content/download/15f0a79cad0e85c168cd6b8430b4a2e9/file/Taryfa-dla-uslug-dystrybucji-energii-elektrycznej-PGE-Dystrybucja-na-rok-2026.pdf)
