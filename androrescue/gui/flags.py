"""Kleine, zur Laufzeit gezeichnete Flaggen für den Sprachumschalter.

Die Bilder werden ohne externe Dateien und ohne Zusatzbibliotheken als
``tk.PhotoImage`` erzeugt. Dadurch funktioniert die Sprachwahl auch in der
AppImage- und Windows-Version ohne mitgelieferte Grafikdateien.
"""

from __future__ import annotations

import tkinter as tk


def make_flag(code: str, width: int = 24, height: int = 16) -> tk.PhotoImage:
    """Zeichnet die Flagge zu einem Sprachcode (``de`` oder ``en``)."""
    image = tk.PhotoImage(width=width, height=height)

    if code == "de":
        colors = ("#000000", "#dd0000", "#ffce00")
        band = height // 3
        for index, color in enumerate(colors):
            y1 = index * band
            y2 = height if index == 2 else (index + 1) * band
            image.put(color, to=(0, y1, width, y2))
        return image

    # Union Jack als Näherung: blauer Grund, weiße/rote Diagonalen und Kreuz.
    blue, white, red = "#012169", "#ffffff", "#c8102e"
    image.put(blue, to=(0, 0, width, height))
    for x in range(width):
        for y in range(height):
            diagonal1 = abs(y - (height - 1) * x / (width - 1))
            diagonal2 = abs(y - (height - 1) * (width - 1 - x) / (width - 1))
            if diagonal1 <= 1.7 or diagonal2 <= 1.7:
                image.put(white, to=(x, y, x + 1, y + 1))
            if diagonal1 <= 0.8 or diagonal2 <= 0.8:
                image.put(red, to=(x, y, x + 1, y + 1))
    image.put(white, to=(width // 2 - 3, 0, width // 2 + 3, height))
    image.put(white, to=(0, height // 2 - 3, width, height // 2 + 3))
    image.put(red, to=(width // 2 - 2, 0, width // 2 + 2, height))
    image.put(red, to=(0, height // 2 - 2, width, height // 2 + 2))
    return image
