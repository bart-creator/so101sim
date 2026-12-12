"""Task scenarios of the sim (plain data, no heavy imports: the web panel reads it too).
Each scenario is its own dataset and its own policy: ACT is not conditioned on the task text."""
DEFAULT = "pickplace"
SCENARIOS = {
    "pickplace": {"label": "Klocek do pojemnika", "task": "Pick up the cube and put it in the bin", "cubes": 1,
                  "goal": "Podnieś klocek i wrzuć go do pojemnika."},
    "stack": {"label": "Klocek na klocku", "task": "Pick up the red cube and stack it on the green cube", "cubes": 2,
              "goal": "Postaw czerwony klocek na zielonym."},
    "push": {"label": "Przepchnij na pole", "task": "Push the cube onto the green target square", "cubes": 1,
             "goal": "Bez chwytania: przesuń klocek na zielone pole."},
    "button": {"label": "Naciśnij przycisk", "task": "Press the red button", "cubes": 0,
               "goal": "Naciśnij czerwony przycisk (po naciśnięciu robi się zielony)."},
    "place": {"label": "Postaw na polu", "task": "Pick up the cube and place it on the green square", "cubes": 1,
              "goal": "Podnieś klocek i postaw go (nie pchaj) na zielonym polu."},
    "two": {"label": "Dwa klocki do pojemnika", "task": "Put both cubes in the bin", "cubes": 2,
            "goal": "Wrzuć oba klocki do pojemnika."},
    "tower": {"label": "Wieża z trzech", "task": "Stack the three cubes into a tower", "cubes": 3,
              "goal": "Ułóż wieżę: czerwony na zielonym na niebieskim."},
    "knock": {"label": "Przewróć klocek", "task": "Knock the tall block over", "cubes": 1,
              "goal": "Przewróć stojący wysoki klocek (bez chwytania)."},
    "lift": {"label": "Podnieś i potrzymaj", "task": "Pick up the cube and hold it in the air", "cubes": 1,
             "goal": "Podnieś klocek ponad 8 cm i trzymaj go przez sekundę."},
}
