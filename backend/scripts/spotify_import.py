"""Dopisuje osobie odsłuchy z eksportu Spotify sprzed jej historii z Last.fm.

Użycie (z katalogu backend/):
    uv run python scripts/spotify_import.py <nick> "<folder z eksportem>" [--na-probe]

Baza jest ta z DATABASE_URL (domyślnie z .env). `--na-probe` tylko liczy, nic nie zapisuje.
Wypisuje same liczby; tytułów ani danych z eksportu nie pokazuje.
"""

import argparse
import sys
from pathlib import Path

from sqlalchemy import create_engine

from backend.config import settings
from backend.spotify import SpotifyImportError, Summary, import_spotify


def report(summary: Summary, dry_run: bool) -> None:
    day = "%Y-%m-%d"
    print(f"Wierszy w eksporcie:            {summary.rows}")
    print(f"  podcasty i audiobooki:        {summary.not_music}")
    print(f"  za krótkie (przeskoczone):    {summary.too_short}")
    print(f"  sesja prywatna:               {summary.private}")
    print(f"  z okresu Last.fm (od {summary.cutoff:{day}}): {summary.after_cutoff}")
    print(f"Do zapisania:                   {summary.selected}", end="")
    if summary.first and summary.last:
        print(f" ({summary.first:{day}} – {summary.last:{day}})")
    else:
        print()
    if dry_run:
        print("Na próbę: nic nie zapisano.")
        return
    print(f"Zapisano nowych odsłuchów:      {summary.written}")
    print(f"  pominięte powtórki (< 30 s):  {summary.duplicates}")
    print(f"Nowych artystów w bazie:        {summary.new_artists}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("nick", help="nick Last.fm osoby w Erafm")
    parser.add_argument("folder", type=Path, help="folder z plikami Streaming_History_Audio_*.json")
    parser.add_argument("--na-probe", action="store_true", help="tylko policz, nie zapisuj")
    args = parser.parse_args()

    engine = create_engine(settings.database_url, pool_pre_ping=True)
    try:
        summary = import_spotify(engine, args.nick, args.folder, dry_run=args.na_probe)
    except SpotifyImportError as exc:
        print(f"Błąd: {exc}", file=sys.stderr)
        return 1
    finally:
        engine.dispose()
    report(summary, args.na_probe)
    return 0


if __name__ == "__main__":
    sys.exit(main())
