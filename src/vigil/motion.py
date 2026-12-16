"""One timing table for every VIGIL surface.

Before this file each surface carried its own number: the gate opened in 0.95s,
a first-run step switched in 160ms, a refused password cleared in 420ms. Those
were guesses made one screen at a time, and they drift.

The table is Material 3's easing-and-duration guidance, which is the only
public, current spec that pairs a duration with a direction of travel:

    entering the screen   400ms   (emphasized decelerate)
    leaving the screen    200ms   (emphasized accelerate)
    both, in one move     500ms   (emphasized)
    small state change    300ms   (standard)

Source: https://m3.material.io/styles/motion/easing-and-duration
(Read 16 Dec 2026. The page notes M3 Expressive now prefers springs; it keeps
these pairs for transitions, which is what we use them for.)

The gate's mark being drawn in over 1.15s is not a transition and is not in the
table: it is the one deliberate pause before the prompt, and it stays.
"""

ENTER_MS = 400        # a surface arriving: panel, card, launcher popover
EXIT_MS = 200         # a surface leaving, or a step stepping aside
SWEEP_MS = 500        # the full-screen move: the gate opening
STANDARD_MS = 300     # a state change that stays on screen: flash, result

ENTER_S = ENTER_MS / 1000.0
EXIT_S = EXIT_MS / 1000.0
SWEEP_S = SWEEP_MS / 1000.0
STANDARD_S = STANDARD_MS / 1000.0
