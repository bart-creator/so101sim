<div align="center">

# SO-101 · nauka robota z demonstracji

Nagrywaj demonstracje ramieniem SO-101, trenuj model ACT i testuj go w MuJoCo albo na prawdziwym ramieniu.

[![Python 3.12](https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![LeRobot 0.7](https://img.shields.io/badge/LeRobot-0.7-FFD21E?logo=huggingface&logoColor=black)](https://github.com/huggingface/lerobot)
[![MuJoCo](https://img.shields.io/badge/MuJoCo-3.x-0A7BBB)](https://mujoco.org/)
[![Testowane na Windows](https://img.shields.io/badge/testowane-Windows-555)](#instalacja)
[![Licencja MIT](https://img.shields.io/badge/licencja-MIT-green)](LICENSE)

<img src="docs/hero.png" width="820" alt="Model SO-101 renderowany w panelu: leader (fioletowy) i follower (żółty)">

</div>

Ramieniem leader pokazujesz robotowi zadanie i nagrywasz udane próby. Na tych nagraniach trenujesz model
[ACT](https://github.com/huggingface/lerobot) z LeRobot, a potem sprawdzasz, jak radzi sobie sam: w symulatorze
albo na prawdziwym ramieniu follower. Wszystkim steruje lokalny panel w przeglądarce.

> EN: Teach an SO-101 arm by demonstration. Drive a MuJoCo simulation (1 arm: leader only) or a real follower arm
> (2 arms: leader + follower, two USB cameras), record successful demos as a LeRobot dataset, train an ACT policy and
> evaluate it, in sim or on the real follower, from a local web panel. Polish UI.

## Panel

<img src="docs/start.png" alt="Ekran Start: wybór trybu i oba ramiona jako model 3D w aktualnej pozycji">

Start: wybór trybu i oba ramiona jako model SO-101 (siatki CAD, render MuJoCo) w pozycji, w której właśnie są.
Widok obracasz myszą.

<img src="docs/ramiona.png" alt="Zakładka Ramiona: model, suwaki stawów, odczyty sześciu silników, strojenie">

Ramiona: odczyty każdego silnika (temperatura, napięcie, obciążenie, prąd, błędy), moment włączany osobno dla
każdego serwa, strojenie P/I/D, suwaki stawów, kalibracja i nadawanie numerów silnikom.

<sub>Zrzuty zrobione bez podłączonych ramion, z przykładową pozą i odczytami. Bez ramion panel pokazuje wyszarzony model i komunikat.</sub>

Pozostałe zakładki: Dane (nagrywanie, przegląd datasetów, podgląd klatek), Trening (ACT z wykresem straty,
limitem GPU, zapisem checkpointu na żądanie), Test (w symulatorze automatycznie, na followerze z oceną klawiszem)
i Konfiguracja (porty, kamery z podglądem, bezpieczeństwo i PID followera).

## Scenariusze

<img src="docs/scenarios.png" alt="Dziewięć scenariuszy w symulatorze, widok z kamery przedniej">

Dziewięć zadań w symulatorze, każde z losowym ustawieniem obiektów i automatycznym sprawdzaniem sukcesu.
Obrazy pochodzą z kamery przedniej, tej samej, z której model uczy się w nagraniach.

## Dwa tryby

| | 1 ramię, symulator | 2 ramiona, leader i follower |
|---|---|---|
| Sprzęt | ramię leader SO-101 | leader i follower SO-101, 2 kamery USB |
| Nagrywanie | leader steruje ramieniem w MuJoCo | leader steruje prawdziwym followerem |
| Sukces próby | wykrywany automatycznie | zaznaczasz klawiszem |
| Test modelu | losowe sceny, wynik liczony sam | na followerze, oceniasz klawiszem |

Oba tryby zapisują dane w tym samym formacie (stan 6 stawów, akcja 6 stawów, 2 obrazy 320×240, 30 Hz), więc
trening jest ten sam. Dataset pamięta swój tryb (`robot.txt`) i test sam uruchamia się tam, gdzie nagrywano.

## Instalacja

Potrzebujesz Pythona 3.12 i Gita. Do treningu przyda się karta NVIDIA (na CPU też działa, ale bardzo wolno).
Projekt jest sprawdzony na Windows; skrypty startowe dla Linuxa i macOS są, ale nie były testowane.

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

1. Konfiguracja. Wybierz tryb (1 albo 2 ramiona) i porty USB z listy. Nie wiesz, który port jest który?
   Odłącz jedno ramię i kliknij „Odśwież listę portów”: zniknie jego port.
2. Ramiona, numery silników i kalibracja. Nowe, dopiero złożone ramię najpierw potrzebuje „Ustaw numery
   silników”, a potem „Kalibruj”. Każda z tych operacji otwiera okno konsoli z instrukcjami. Kalibrację robisz raz
   na ramię.
3. Kamery (tryb 2 ramion). Wpisz numery kamer i kliknij „Podgląd”, żeby sprawdzić, która jest przednia, a
   która na nadgarstku.
4. Start. Poruszaj ramieniem. Model 3D powinien się ruszać razem z nim.
5. Dane, Trening, Test. Ekran Start podpowiada następny krok.

### Klawisze

| | Symulator (okno 3D) | 2 ramiona (okno kamer) |
|---|---|---|
| Start nagrania lub próby testu | SPACJA | SPACJA |
| Udana próba | wykrywa sam | S |
| Nieudana próba (test) | wykrywa sam | F |
| Odrzuć nagranie | D | D |
| Nowa losowa scena | R | ustawiasz ręcznie na stole |
| Koniec i zapis | zamknij okno | zamknij okno |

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
z batchem 16 na RTX 2060 trwa kilka godzin. Trening możesz spowolnić (limit GPU), zapisać checkpoint w każdej
chwili albo zakończyć wcześniej.

## Bezpieczeństwo prawdziwego ramienia

- Follower w każdym kroku (1/30 s) rusza się najwyżej o 10°, więc nie skoczy, nawet gdy model zwróci odległą pozycję.
- Po zakończeniu zadania silniki followera są wyłączane i ramię opada. **Przytrzymaj je.**
- Przy pierwszych testach modelu trzymaj rękę przy wyłączniku zasilania.

## Bez panelu (z terminala)

```bash
cd sim
python teleop_view.py --robot sim            # ćwiczenie w symulatorze (--robot real: follower)
python record.py --root ../datasets/moje --scenario pickplace --robot real --target 50
python evaluate.py --checkpoint ../outputs/<run>/checkpoints/<krok>/pretrained_model --dataset-root ../datasets/moje
```

Trening (z katalogu repozytorium): `.\train.ps1 -Dataset moje` na Windows. Na innych systemach uruchom `lerobot-train`
z argumentami z [`train.ps1`](train.ps1).
Porty, nazwy ramion i numery kamer skrypty biorą z `config.json` (zapisuje go panel; wzór w `sim/config.py`).

## Struktura

```
panel/server.py        panel WWW, bez zależności poza Pythonem
panel/index.html       interfejs panelu, jeden plik
panel/arms.py          serwa: poza, diagnostyka, strojenie, ruch ręczny
panel/render.py        model SO-101 w danej pozie (render MuJoCo)
sim/env.py             scena MuJoCo, kamery, scenariusze, warunki sukcesu
sim/real_robot.py      prawdziwy follower i kamery, interfejs jak w sim
sim/record.py          nagrywanie demonstracji do datasetu LeRobot
sim/train_wrapper.py   lerobot-train ze sterowaniem na żywo
sim/evaluate.py        test modelu w sim albo na followerze
sim/config.py          ustawienia sprzętu (config.json)
docs/make_images.py    odtwarza grafiki z tego README
SO-ARM100/             model ramienia (submoduł git)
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
