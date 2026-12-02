"""Grafische Oberfläche (Tkinter) für AndroRescue."""

from __future__ import annotations


def launch(adb_path: str | None = None, device: str | None = None) -> int:
    try:
        from .app import App
    except Exception as exc:  # noqa: BLE001
        raise ImportError(f"Tkinter-Oberfläche konnte nicht geladen werden: {exc}") from exc
    app = App(adb_path=adb_path, device=device)
    app.mainloop()
    return 0
