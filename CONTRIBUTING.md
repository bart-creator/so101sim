# Jak pomóc

Każda pomoc się przyda: zgłoszenie błędu, wynik treningu, nowy scenariusz, poprawka w panelu.

- **Błąd albo pomysł:** otwórz zgłoszenie (Issues → New issue), są gotowe szablony.
- **Twój wynik:** szablon „Mój wynik”. Dobre wyniki trafiają do tabeli w README.
- **Kod:** zrób fork, gałąź, pull request. Przed wysłaniem uruchom testy bez sprzętu:

  ```bash
  python sim/env.py              # scenariusze symulatora
  python sim/test_real_robot.py  # nagrywanie w trybie 2 ramion na atrapach
  python panel/arms.py           # przeliczanie jednostek serw
  ```

## Gdzie co jest

- Nowy scenariusz: `sim/scenarios.py` (opis) + `sim/env.py` (scena, losowanie, warunek sukcesu, self-check na dole pliku).
- Panel: `panel/server.py` (API, tylko biblioteka standardowa) i `panel/index.html` (jeden plik, bez frameworków).
- Prawdziwe ramię: `sim/real_robot.py` (follower + kamery), `panel/arms.py` (diagnostyka i strojenie serw).

Panel jest po polsku; nowe teksty w UI też piszemy po polsku, krótko i konkretnie.
