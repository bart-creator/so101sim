# Contributing

Bug reports, results, new tasks, translations and fixes are all welcome.

- **A bug or an idea:** open an issue; there are templates.
- **Your result:** the "Mój wynik / Share a result" template. Good results can go into the README.
- **Code:** fork, branch, pull request. Before sending it, run the checks that need no hardware:

  ```bash
  python sim/env.py              # built-in tasks
  python sim/test_real_robot.py  # 2-arm recording with a fake leader and follower
  python panel/arms.py           # servo unit conversion
  python tasks/_check.py         # tasks in tasks/
  ```

## A new task

A task is one file in `tasks/`; [tasks/README.md](tasks/README.md) explains it and has examples. Check it with
`python tasks/_check.py` and send a pull request with that file.

## A new language

The panel's text is translated by `panel/lang/<code>.json`: the keys are the Polish source strings, the values the
translation, `{}` stands for a number or a name. Copy `en.json`, translate the values and add the code to `LANGS` in
`panel/index.html`. The recording windows are translated in `sim/i18n.py`.

## Where things are

- Built-in tasks: `sim/scenarios.py` (text) and `sim/env.py` (scene, randomisation, success check, self-check at the bottom).
- Panel: `panel/server.py` (API, standard library only) and `panel/index.html` (one file, no framework).
- Real arm: `sim/real_robot.py` (follower and cameras), `panel/arms.py` (servo diagnostics and tuning).

Keep UI text short and concrete. New UI strings are written in Polish in the code and get an entry in `panel/lang/en.json`.
