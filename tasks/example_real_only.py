"""Example real-arm-only task: no simulator code, so it is recorded and tested on the physical follower
(2-arm mode), where you mark success with a key. Set up the objects on your table however you like."""

TASK = {
    "label": "Cup onto the coaster",
    "task": "Pick up the cup and put it on the coaster",
    "goal": "Pick up the cup and set it down on the coaster.",
    "pl": {"label": "Kubek na podstawkę", "goal": "Podnieś kubek i postaw go na podstawce."},
}
