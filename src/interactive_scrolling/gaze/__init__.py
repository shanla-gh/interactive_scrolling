"""Passive screen-space gaze estimation (Brief 011).

``features`` turns a face observation into normalized eye and head features with an explicit
validity decision; ``models`` maps features to screen coordinates (calibrated per user);
``filters`` smooths the estimate in time; ``engine`` ties them together for the live view;
``mapping`` converts screen coordinates to the visible Short; ``heatmap`` accumulates viewing
time. Nothing in this package can trigger an action: results are only drawn.
"""
