"""Computer-vision research lab (Brief 015, M130-M132).

Local research tooling for Computer Vision Evolution (Brief 016): raw camera recording with a
time-aligned sidecar of the current engine's observations, replay of recordings and ordinary
video files through the current tracker and engine (dry run, no browser actions), annotation of
the person's intended gestures, automatic failure analysis, dataset manifests with protected
independent holdouts, and label-correct augmentation for development data.

Nothing here changes recognition: it observes the frozen hand and gaze engines. Recordings are
local research data under ``research_recordings/`` (git-ignored) and are never uploaded.
"""
