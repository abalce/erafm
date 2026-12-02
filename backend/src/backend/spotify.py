"""Import odsłuchów z eksportu Spotify („Extended streaming history”).

Dla osoby, która ma już historię z Last.fm: bierzemy tylko odsłuchy sprzed jej pierwszego
scrobbla, więc nic się nie powiela (okres z Last.fm zostaje bez zmian). Odsłuch liczymy jak
Last.fm: co najmniej 2 minuty słuchania albo utwór dosłuchany do końca (i co najmniej 30 s).
W okresie, w którym oba źródła się nakładają, ta reguła dawała 99,4% liczby scrobbli.

Z eksportu czytamy tylko czas, czas słuchania, artystę, utwór, album, powód końca i tryb
prywatny. Adresów IP ani danych urządzenia nie dotykamy.
"""

import json
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

from .aggregates import recompute_user_stats
from .importer import normalize_username, store_scrobbles
from .lastfm import Scrobble as Play
from .locks import IMPORT_LOCK, release_lock, try_lock
from .models import Artist, LfmUser, Scrobble

SOURCE = "spotify"
FILE_PATTERN = "Streaming_History_Audio_*.json"
MIN_PLAYED = timedelta(minutes=2)
MIN_FINISHED = timedelta(seconds=30)
# Ile odsłuchów w jednej transakcji: przerwany import da się po prostu uruchomić ponownie
CHUNK = 2000


class SpotifyImportError(Exception):
    """Importu nie da się zacząć (np. osoba nie ma jeszcze historii z Last.fm)."""


@dataclass
class Summary:
    """Co się stało z wierszami eksportu; liczby do wypisania w terminalu."""

    rows: int = 0
    not_music: int = 0  # podcasty i audiobooki (bez artysty i utworu)
    too_short: int = 0  # przeskoczone, zanim Last.fm by je policzył
    private: int = 0  # sesja prywatna (incognito)
    after_cutoff: int = 0  # z okresu, który ma już Last.fm
    selected: int = 0
    first: datetime | None = None
    last: datetime | None = None
    cutoff: datetime | None = None
    written: int = 0
    duplicates: int = 0
    new_artists: int = 0


def read_rows(folder: Path) -> Iterator[dict[str, Any]]:
    """Wiersze ze wszystkich plików z muzyką w folderze eksportu (wideo pomijamy)."""
    files = sorted(folder.glob(FILE_PATTERN))
    if not files:
        raise SpotifyImportError(f"W folderze {folder} nie ma plików {FILE_PATTERN}")
    for path in files:
        with path.open(encoding="utf-8") as f:
            yield from json.load(f)


def select_plays(rows: Iterator[dict[str, Any]], cutoff: datetime) -> tuple[list[Play], Summary]:
    """Odsłuchy do zapisania: muzyka, nie w sesji prywatnej, policzona jak na Last.fm
    i zaczęta przed `cutoff` (pierwszym scrobblem osoby)."""
    summary = Summary(cutoff=cutoff)
    plays: list[Play] = []
    for row in rows:
        summary.rows += 1
        artist = row.get("master_metadata_album_artist_name")
        track = row.get("master_metadata_track_name")
        if not artist or not track:
            summary.not_music += 1
            continue
        played = timedelta(milliseconds=row["ms_played"])
        finished = row.get("reason_end") == "trackdone"
        if played < MIN_PLAYED and not (finished and played >= MIN_FINISHED):
            summary.too_short += 1
            continue
        if row.get("incognito_mode"):
            summary.private += 1
            continue
        # `ts` to koniec odtwarzania w UTC; Last.fm zapisuje początek, z dokładnością do sekundy
        ended = datetime.fromisoformat(row["ts"].replace("Z", "+00:00"))
        started = (ended - played).replace(microsecond=0)
        if started >= cutoff:
            summary.after_cutoff += 1
            continue
        plays.append(
            Play(
                artist_name=artist,
                artist_mbid=None,
                track_name=track,
                album_name=row.get("master_metadata_album_album_name") or None,
                played_at=started,
            )
        )
    # Pliki eksportu nie idą po kolei („2019-2020_1” sortuje się przed „2019_0”), a zapis
    # paczkami chce kolejności od najstarszych: powtórki na granicy paczek i pisownia
    # z pierwszego odsłuchu
    plays.sort(key=lambda p: p.played_at)
    summary.selected = len(plays)
    if plays:
        summary.first = plays[0].played_at
        summary.last = plays[-1].played_at
    return plays, summary


def import_spotify(db: Engine, username: str, folder: Path, *, dry_run: bool = False) -> Summary:
    """Dopisuje osobie odsłuchy ze Spotify sprzed jej historii z Last.fm i przelicza
    agregaty. Ponowne uruchomienie niczego nie dubluje. `dry_run`: same liczby, bez zapisu."""
    username = normalize_username(username)
    with Session(db) as session:
        user = session.scalars(select(LfmUser).where(LfmUser.username == username)).first()
        if user is None or user.last_synced_at is None:
            raise SpotifyImportError(
                f"{username} nie ma jeszcze historii z Last.fm: najpierw zaimportuj profil"
            )
        user_id = user.id
        cutoff = session.scalar(
            select(func.min(Scrobble.played_at)).where(
                Scrobble.user_id == user_id, Scrobble.source == "lastfm"
            )
        )
    if cutoff is None:
        raise SpotifyImportError(f"{username} nie ma żadnych scrobbli z Last.fm")

    plays, summary = select_plays(read_rows(folder), cutoff)
    if dry_run or not plays:
        return summary

    # Ta sama blokada co import z Last.fm: odświeżenie nie zapisuje w tym samym czasie
    lock = try_lock(db, IMPORT_LOCK, user_id)
    if lock is None:
        raise SpotifyImportError(f"Trwa import {username} z Last.fm, spróbuj za kilka minut")
    try:
        before, artists_before = _counts(db, user_id)
        for start in range(0, len(plays), CHUNK):
            with Session(db) as session:
                summary.duplicates += store_scrobbles(
                    session, user_id, plays[start : start + CHUNK], SOURCE
                )
                session.commit()
        with Session(db) as session:
            recompute_user_stats(session, user_id)
            session.commit()
        after, artists_after = _counts(db, user_id)
    finally:
        release_lock(lock, IMPORT_LOCK, user_id)
    summary.written = after - before
    summary.new_artists = artists_after - artists_before
    return summary


def _counts(db: Engine, user_id: int) -> tuple[int, int]:
    """Odsłuchy osoby ze Spotify i liczba wszystkich artystów w bazie."""
    with Session(db) as session:
        plays = session.scalar(
            select(func.count())
            .select_from(Scrobble)
            .where(Scrobble.user_id == user_id, Scrobble.source == SOURCE)
        )
        artists = session.scalar(select(func.count()).select_from(Artist))
    return plays or 0, artists or 0
