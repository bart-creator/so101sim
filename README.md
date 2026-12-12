<div align="center">

# SO-101 · nauka robota z demonstracji

**Symulator MuJoCo + prawdziwe ramię · nagrywanie · trening ACT · test · diagnostyka silników**

[![Python 3.12](https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![LeRobot 0.7](https://img.shields.io/badge/LeRobot-0.7-FFD21E?logo=huggingface&logoColor=black)](https://github.com/huggingface/lerobot)
[![MuJoCo](https://img.shields.io/badge/MuJoCo-3.x-0A7BBB)](https://mujoco.org/)
[![Platforma](https://img.shields.io/badge/Windows%20%7C%20Linux%20%7C%20macOS-555)](#instalacja)
[![Licencja MIT](https://img.shields.io/badge/licencja-MIT-green)](LICENSE)

<img src="docs/start.png" width="760" alt="Ekran startowy panelu: wybór trybu i oba ramiona na żywo">

</div>

Pokazujesz robotowi zadanie ramieniem **leader** i nagrywasz udane próby. Na tych nagraniach trenujesz model
[ACT](https://github.com/huggingface/lerobot) z LeRobot, a na koniec sprawdzasz, jak model radzi sobie sam.
Wszystko obsługujesz z jednego lokalnego panelu w przeglądarce.

## Zrzuty ekranu

| 1 · Dane | 2 · Trening |
|---|---|
| <img src="docs/dane.png" alt="Datasety: liczba epizodów, długości, podgląd klatek"> | <img src="docs/trening.png" alt="Trening ACT: wykres straty L1, postęp, jakość"> |
| **3 · Test** | **Scenariusze w symulatorze** (kamera przednia \| na nadgarstku) |
| <img src="docs/test.png" alt="Wyniki testów: procent udanych prób, każda próba jako kwadrat"> | <img src="sim/preview.png" alt="Dziewięć scenariuszy w symulatorze"> |

Zrzuty z prawdziwych danych i treningów. Wyjątek: na ekranie Start (u góry) ramiona nie były podłączone, więc
pokazuje przykładową pozę wyliczoną z modelu ramienia.

## Pierwsze wyniki

Model ACT (52 M parametrów, ResNet-18), wytrenowany na RTX 2060, test w symulatorze na scenach innych niż w treningu:

| Scenariusz | Demonstracje | Kroki treningu | Wynik |
|---|---|---|---|
| Klocek do pojemnika | 50 | 6 000 | 3 z 10 |
| Dwa klocki do pojemnika | 100 | 12 000 | 2 z 5 |

To wczesne wyniki na małych próbach. Więcej demonstracji i dłuższy trening zwykle je poprawiają. Jeśli uzyskasz
lepsze, otwórz zgłoszenie z wynikiem: dopiszemy je tutaj.

> **EN:** Teach an SO-101 arm by demonstration. Drive a MuJoCo simulation (1 arm: leader only) or a real follower arm
> (2 arms: leader + follower, two USB cameras), record successful demos as a LeRobot dataset, train an ACT policy and
> evaluate it, in sim or on the real follower, all from a local web panel. Polish UI.

## Co jest w panelu

| Zakładka | Do czego |
|---|---|
| **Start** | Wybór trybu: *Nauka w symulatorze*, *Nauka na prawdziwym robocie*, *Eksperyment i diagnostyka*. Oba ramiona na żywo jako model 3D (przeciągnij, żeby obrócić) z wartościami stawów. Podpowiedź następnego kroku. |
| **Ramiona** | Wszystko o jednym ramieniu: diagnostyka 6 silników (pozycja, temperatura, napięcie, obciążenie, prąd, błędy), moment wł./wył. per silnik, strojenie (P/I/D, przyspieszenie, limit momentu), sterowanie suwakami, pozycja zero, kalibracja, nadawanie numerów silnikom, lustro leader → follower. |
| **1 · Dane** | Nagrywanie demonstracji, przegląd datasetów, podgląd klatek. |
| **2 · Trening** | Trening ACT z wykresami straty, limitem GPU, zapisem punktu kontrolnego na żądanie. |
| **3 · Test** | Test modelu: w symulatorze automatycznie, na followerze z oceną klawiszem. |
| **⚙ Konfiguracja** | Porty, nazwy ramion, kamery (z podglądem), bezpieczeństwo i PID followera. |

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
git clone --recursive https://github.com/bart-creator/so101sim.git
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
2. **Ramiona → numery silników i kalibracja.** Nowe, dopiero złożone ramię najpierw potrzebuje „Ustaw numery
   silników”, a potem „Kalibruj”. Każda z tych operacji otwiera okno konsoli z instrukcjami. Kalibrację robisz raz
   na ramię.
3. **Kamery (tryb 2 ramion).** Wpisz numery kamer i kliknij „Podgląd”, żeby sprawdzić, która jest przednia, a
   która na nadgarstku.
4. **Start.** Poruszaj ramieniem. Model 3D powinien się ruszać razem z nim.
5. **1 · Dane → 2 · Trening → 3 · Test.** Ekran Start zawsze podpowiada następny krok.

### Klawisze

| | Symulator (okno 3D) | 2 ramiona (okno kamer) |
|---|---|---|
| Start nagrania | SPACJA | SPACJA |
| Udana próba | wykrywa sam | **S** |
| Odrzuć próbę | D | D |
| Nowa losowa scena | R | ustawiasz ręcznie na stole |
| Koniec i zapis | zamknij okno | zamknij okno |

Podczas testu modelu na followerze: SPACJA zaczyna próbę, **S** oznacza ją jako udaną, **F** jako nieudaną.

### Wszystkie ustawienia (`config.json`)

Panel zapisuje je w `config.json` w katalogu repozytorium (plik nie trafia do gita, każdy ma swój). Można je też
edytować ręcznie; brakujące pola biorą wartości domyślne z `sim/config.py`.

| Pole | Domyślnie | Znaczenie |
|---|---|---|
| `mode` | `sim` | `sim` = 1 ramię (symulator), `real` = 2 ramiona |
| `leader_port`, `follower_port` | `COM3`, `COM4` (Linux: `/dev/ttyACM0`, `/dev/ttyACM1`) | porty USB ramion |
| `leader_id`, `follower_id` | `leader`, `follower` | nazwa pliku kalibracji LeRobot |
| `cam_front`, `cam_wrist` | `0`, `1` | numery kamer OpenCV |
| `cam_width`, `cam_height`, `cam_fps` | `640`, `480`, `30` | tryb pracy kamer (do datasetu trafia 320×240) |
| `max_step` | `10` | maks. ruch followera na krok 1/30 s, w stopniach |
| `follower_p`, `follower_i`, `follower_d` | `16`, `0`, `32` | PID serw followera, wpisywany przy połączeniu |

Kalibracje ramion trzyma LeRobot w `~/.cache/huggingface/lerobot/calibration/`.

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
panel/          lokalny panel WWW: server.py (biblioteka standardowa), index.html, arms.py (serwa: poza, diagnostyka, strojenie)
sim/env.py      scena MuJoCo, kamery, scenariusze i warunki sukcesu
sim/real_robot.py   prawdziwy follower + kamery USB z tym samym interfejsem co symulator
sim/record.py   nagrywanie demonstracji (sim / real) do datasetu LeRobot
sim/train_wrapper.py   lerobot-train + sterowanie na żywo (limit GPU, zapis, koniec)
sim/evaluate.py test modelu (sim: wynik automatyczny, real: oceniasz klawiszem)
sim/config.py   ustawienia sprzętu tego komputera (config.json)
SO-ARM100/      model ramienia (submoduł git)
```

Testy bez sprzętu: `python sim/env.py` (scenariusze symulatora), `python sim/test_real_robot.py`
(nagrywanie w trybie 2 ramion na atrapach leadera i followera), `python panel/arms.py` (przeliczanie jednostek serw).

## Gdy coś nie działa

| Objaw | Co zrobić |
|---|---|
| „Port … nie jest widoczny” | Podłącz USB i zasilanie serw. W Konfiguracji kliknij „Odśwież listę portów” i wybierz port. |
| „Odpowiada 4/6 serw” | Sprawdź kabel między serwami i zasilacz. W Ramiona → Diagnostyka widać, który silnik milczy. |
| „Nieskalibrowane” | Ramiona → Kalibruj. |
| „Port zajęty” | Zamknij inne programy używające ramienia (np. skrypt w terminalu, okno kalibracji). |
| Czerwona temperatura | Daj serwom ostygnąć; zmniejsz limit momentu lub P w Strojeniu. |
| Kamera nie działa | Konfiguracja → Podgląd, sprawdź numer; zmień rozdzielczość, jeśli kamera nie ma 640×480. |

## Licencja

MIT, zobacz [LICENSE](LICENSE). Model ramienia w `SO-ARM100/` ma własną licencję (Apache-2.0, TheRobotStudio).
