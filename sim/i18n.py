"""Text of the camera/recording windows in the language set in the panel (config.json "lang": en | pl).
English is the source; add a language by adding a dict below (the panel's own texts live in panel/lang/)."""
import config

PL = {
    "SPACE = start   S = success, save   D = discard   (close window = end)": "SPACJA = start   S = udane, zapisz   D = odrzuć   (zamknij okno = koniec)",
    "● RECORDING  (S = success, D = discard)": "● NAGRYWANIE  (S = udane, D = odrzuć)",
    "{} · {} episodes. Set up the scene, SPACE = next": "{} · {} epizodów. Ustaw scenę, SPACJA = następny",
    "✔ saved": "✔ zapisano", "✘ discarded": "✘ odrzucono",
    "Ready. SPACE = start recording": "Gotowe. SPACJA = start nagrania",
    "Recording: {}": "Nagrywanie: {}",
    "Model test on the follower": "Test modelu na followerze",
    "SPACE = start attempt   S = success   F = fail   (close window = end)": "SPACJA = start próby   S = udana   F = nieudana   (zamknij okno = koniec)",
    "Attempt {}/{}: set up the scene and press SPACE": "Próba {}/{}: ustaw scenę i naciśnij SPACJĘ",
    "Attempt {}: the model is driving  (S = success, F = fail)": "Próba {}: model steruje  (S = udana, F = nieudana)",
    "Practice: leader -> follower": "Ćwiczenie: lider -> follower",
    "The follower mirrors the leader. Close the window to stop.": "Follower naśladuje lidera. Zamknij okno, aby zakończyć.",
    "Dataset {} is task '{}', not '{}'. Pick another dataset.": "Dataset {} jest zadaniem '{}', nie '{}'. Wybierz inny dataset.",
    "Dataset {} was recorded in mode '{}', not '{}'. Pick another dataset.": "Dataset {} jest nagrany w trybie '{}', nie '{}'. Wybierz inny dataset.",
}
LANG = config.load().get("lang", "en")


def tr(text, *args):
    s = PL.get(text, text) if LANG == "pl" else text
    return s.format(*args) if args else s


def task_text(meta, key):
    """label / goal of a task (scenarios.SCENARIOS entry) in the UI language."""
    return (meta.get("pl") or {}).get(key) or meta[key] if LANG == "pl" else meta[key]
