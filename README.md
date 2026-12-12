# SO-101 · nauka robota z demonstracji (symulator + prawdziwe ramię)

Pokazujesz robotowi zadanie ramieniem **leader** i nagrywasz udane próby. Na tych nagraniach trenujesz model
[ACT](https://github.com/huggingface/lerobot) z LeRobot, a na koniec sprawdzasz, jak model radzi sobie sam.
Wszystko obsługujesz z jednego lokalnego panelu w przeglądarce.

![Scenariusze w symulatorze: kamera przednia | kamera na nadgarstku](sim/preview.png)

> **EN:** Teach an SO-101 arm by demonstration. Drive a MuJoCo simulation (1 arm: leader only) or a real follower arm
> (2 arms: leader + follower, two USB cameras), record successful demos as a LeRobot dataset, train an ACT policy and
> evaluate it, in sim or on the real follower, all from a local web panel. Polish UI.

## Dwa tryby

| | **1 ramię · symulator** | **2 ramiona · leader + follower** |
|---|---|---|
| Sprzęt | ramię leader SO-101 | leader + follower SO-101, 2 kamery USB |
| Nagrywanie | leader steruje ramieniem w MuJoCo | leader steruje prawdziwym followerem |
| Sukces próby | wykrywany automatycznie | zaznaczasz klawiszem **S** |
| Kamery | wirtualne: przednia + na nadgarstku | prawdziwe: przednia + na nadgarstku |
| Trening | ACT (LeRobot) | ten sam ACT, ten sam format danych |
| Test modelu | losowe sceny w symulatorze, wynik liczony sam | na followerze: SPACJA = start, S/F = udana/nieudana |

Oba tryby zapisują dane w tym samym formacie (stan 6 stawów, akcja 6 stawów, 2 obrazy 320×240, 30 Hz). Trening
jest więc identyczny. Każdy dataset pamięta swój tryb (`robot.txt`), więc test sam uruchamia się tam, gdzie
nagrywano.

Scenariusze: klocek do pojemnika, klocek na klocku, przepchnij na pole, naciśnij przycisk, postaw na polu,
dwa klocki do pojemnika, wieża z trzech, przewróć klocek, podnieś i potrzymaj.

## Instalacja

Potrzebujesz Pythona 3.12 i Gita. Do treningu przyda się karta NVIDIA (na CPU też działa, ale bardzo wolno).

```bash
git clone --recursive https://github.com/<twoj-login>/so101sim.git
cd so101sim
python -m venv .venv
# Windows:  .venv\Scripts\activate        Linux/macOS:  source .venv/bin/activate
# z kartą NVIDIA najpierw zainstaluj torch z CUDA: https://pytorch.org/get-started/locally/
pip install -r requirements.txt
```

`--recursive` pobiera też model ramienia ([SO-ARM100](https://github.com/TheRobotStudio/SO-ARM100)) do symulatora.
Jeśli sklonowałeś bez tej flagi, uruchom `git submodule update --init`.

## Uruchomienie

- **Windows:** dwuklik `panel\start_panel.bat`
- **Linux/macOS:** `sh panel/start_panel.sh`

Panel otworzy się w przeglądarce pod `http://127.0.0.1:8765`. Działa tylko lokalnie.

### Pierwsze kroki w panelu

1. **⚙ Konfiguracja.** Wybierz tryb (1 albo 2 ramiona) i porty USB z listy. Nie wiesz, który port jest który?
   Odłącz jedno ramię i kliknij „Odśwież listę portów”: zniknie jego port.
2. **Silniki i kalibracja.** Nowe, dopiero złożone ramię najpierw potrzebuje „Silniki: …” (nadanie numerów
   serwom), a potem „Kalibruj …”. Każda z tych operacji otwiera okno konsoli z instrukcjami. Kalibrację robisz raz
   na ramię.
3. **Kamery (tryb 2 ramion).** Wpisz numery kamer i kliknij „Podgląd”, żeby sprawdzić, która jest przednia, a
   która na nadgarstku.
4. **Przegląd.** Poruszaj ramieniem. Paski stawów powinny się ruszać.
5. **1 · Dane → 2 · Trening → 3 · Test.** Panel na Przeglądzie zawsze podpowiada następny krok.

### Klawisze

| | Symulator (okno 3D) | 2 ramiona (okno kamer) |
|---|---|---|
| Start nagrania | SPACJA | SPACJA |
| Udana próba | wykrywa sam | **S** |
| Odrzuć próbę | D | D |
| Nowa losowa scena | R | ustawiasz ręcznie na stole |
| Koniec i zapis | zamknij okno | zamknij okno |

Podczas testu modelu na followerze: SPACJA zaczyna próbę, **S** oznacza ją jako udaną, **F** jako nieudaną.

### Ile danych?

Cel to około 50 udanych epizodów na scenariusz. Na 30 można już spróbować trenować. Trening 20 000 kroków
z batchem 16 na RTX 2060 trwa kilka godzin. Trening możesz spowolnić (limit GPU), zapisać punkt kontrolny w każdej
chwili albo zakończyć wcześniej.

## Bezpieczeństwo prawdziwego ramienia

- Follower w każdym kroku (1/30 s) rusza się najwyżej o 10°. Chroni to przed gwałtownymi skokami modelu.
- Po zakończeniu zadania silniki followera są wyłączane i ramię opada. **Przytrzymaj je.**
- Przy pierwszych testach modelu trzymaj rękę przy wyłączniku zasilania.

## Bez panelu (z terminala)

```bash
cd sim
python teleop_view.py --robot sim            # ćwiczenie w symulatorze (--robot real: follower)
python record.py --root ../datasets/moje --scenario pickplace --robot real --target 50
python evaluate.py --checkpoint ../outputs/<run>/checkpoints/<krok>/pretrained_model --dataset-root ../datasets/moje
```

Trening: `train.ps1 -Dataset moje` (Windows) albo `lerobot-train` z tymi samymi argumentami.
Porty, nazwy ramion i numery kamer skrypty biorą z `config.json` (zapisuje go panel; wzór w `sim/config.py`).

## Struktura

```
panel/          lokalny panel WWW (server.py, tylko biblioteka standardowa) + index.html
sim/env.py      scena MuJoCo, kamery, scenariusze i warunki sukcesu
sim/real_robot.py   prawdziwy follower + kamery USB z tym samym interfejsem co symulator
sim/record.py   nagrywanie demonstracji (sim / real) do datasetu LeRobot
sim/train_wrapper.py   lerobot-train + sterowanie na żywo (limit GPU, zapis, koniec)
sim/evaluate.py test modelu (sim: wynik automatyczny, real: oceniasz klawiszem)
sim/config.py   ustawienia sprzętu tego komputera (config.json)
SO-ARM100/      model ramienia (submoduł git)
```

Testy bez sprzętu: `python sim/env.py` (scenariusze symulatora), `python sim/test_real_robot.py`
(nagrywanie w trybie 2 ramion na atrapach leadera i followera).
