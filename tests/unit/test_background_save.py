"""Saving in the background (ADR-0037 part E): changes made during a save stay unsaved."""

from datetime import datetime
from pathlib import Path

from kaavamaaraysavustaja.core import panels, recovery


def test_changes_during_a_save_stay_unsaved():
    tracker = recovery.ChangeTracker()
    tracker.mark_changed()
    began = tracker.count
    tracker.mark_changed()  # while the file is being written
    tracker.mark_saved(Path("a.kma.json"), began)
    assert tracker.has_unsaved and tracker.saved_path == Path("a.kma.json")
    tracker.mark_saved(Path("a.kma.json"), tracker.count)
    assert not tracker.has_unsaved


def test_quiet_changes_are_not_counted():
    tracker = recovery.ChangeTracker()
    with tracker.quiet():
        tracker.mark_changed()
    assert tracker.count == 0


def test_handed_over_text():
    text = panels.handed_over_text("a.kma.json", 1.26, datetime(2026, 12, 23, 9, 5))
    assert text == "✔ Luovutettu kokoajalle: a.kma.json (klo 09.05, kesto 1,3 s)."
