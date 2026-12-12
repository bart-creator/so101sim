# Jak pomóc

Każda pomoc się przyda: zgłoszenie błędu, wynik treningu, nowy scenariusz, poprawka w panelu.

- **Błąd albo pomysł:** otwórz zgłoszenie (Issues → New issue), są gotowe szablony.
- **Twój wynik:** szablon „Mój wynik”. Dobre wyniki trafiają do tabeli w README.
- **Kod:** zrób fork, gałąź, pull request. Przed wysłaniem uruchom testy bez sprzętu:

  ```bash
  python sim/env.py              # scenariusze symulatora
  python sim/test_real_robot.py  # nagrywanie w trybie 2 ramion na atrapach
  python panel/arms.py           # przeliczanie jednostek serw
  python tasks/_check.py         # własne zadania z tasks/
  ```

## Nowe zadanie

Jedno zadanie to jeden plik w `tasks/`: opis i przykład w [tasks/README.md](tasks/README.md). Sprawdź go przez
`python tasks/_check.py` i wyślij pull request z tym plikiem.

## Nowy język

Teksty panelu tłumaczy słownik `panel/lang/<kod>.json` (klucze to polskie teksty źródłowe, `{}` to liczba lub nazwa).
Skopiuj `en.json`, przetłumacz wartości i dopisz kod do `LANGS` w `panel/index.html`. Okna nagrywania tłumaczy `sim/i18n.py`.

## Gdzie co jest

- Nowy scenariusz: `sim/scenarios.py` (opis) + `sim/env.py` (scena, losowanie, warunek sukcesu, self-check na dole pliku).
- Panel: `panel/server.py` (API, tylko biblioteka standardowa) i `panel/index.html` (jeden plik, bez frameworków).
- Prawdziwe ramię: `sim/real_robot.py` (follower + kamery), `panel/arms.py` (diagnostyka i strojenie serw).

Panel jest po polsku; nowe teksty w UI też piszemy po polsku, krótko i konkretnie.
