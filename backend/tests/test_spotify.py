"""Testy importu z eksportu Spotify: zmyślone pliki eksportu, prawdziwa baza testowa."""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

from backend.importer import store_scrobbles
from backend.lastfm import Scrobble as Play
from backend.locks import IMPORT_LOCK, release_lock, try_lock
from backend.models import Artist, FirstListen, LfmUser, Scrobble, WeeklyArtistStats
from backend.spotify import SpotifyImportError, import_spotify, select_plays

# Pierwszy scrobbel osoby na Last.fm: wszystko wcześniej może przyjść ze Spotify
CUTOFF = datetime(2022, 10, 23, 12, 0, tzinfo=UTC)


def row(
    ended: datetime,
    artist: str | None = "Arctic Monkeys",
    track: str | None = "Crying Lightning",
    *,
    seconds: float = 200,
    reason: str = "fwdbtn",
    incognito: bool = False,
) -> dict[str, Any]:
    """Wiersz eksportu Spotify; pola, których import nie czyta, też są, jak w prawdziwym."""
    return {
        "ts": ended.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "ms_played": int(seconds * 1000),
        "master_metadata_track_name": track,
        "master_metadata_album_artist_name": artist,
        "master_metadata_album_album_name": "Humbug" if track else None,
        "reason_end": reason,
        "incognito_mode": incognito,
        "ip_addr": "192.0.2.1",
        "episode_name": None if track else "Odcinek",
    }


def at(day: int, hour: int = 12, month: int = 6, year: int = 2019) -> datetime:
    return datetime(year, month, day, hour, tzinfo=UTC)


def write_export(folder: Path, files: dict[str, list[dict[str, Any]]]) -> Path:
    folder.mkdir(exist_ok=True)
    for name, rows in files.items():
        (folder / name).write_text(json.dumps(rows), encoding="utf-8")
    return folder


@pytest.fixture
def person(clean_db: Engine) -> int:
    """Osoba z historią z Last.fm: jeden scrobbel w chwili CUTOFF."""
    with Session(clean_db) as session:
        user = LfmUser(username="ania", display_name="Ania", last_synced_at=CUTOFF)
        session.add(user)
        session.flush()
        store_scrobbles(
            session,
            user.id,
            [
                Play(
                    artist_name="Arctic Monkeys",
                    artist_mbid=None,
                    track_name="Crying Lightning",
                    album_name="Humbug",
                    played_at=CUTOFF,
                )
            ],
        )
        session.commit()
        return user.id


def plays_by_source(db: Engine, user_id: int) -> dict[str, int]:
    with Session(db) as session:
        rows = session.execute(
            select(Scrobble.source, func.count())
            .where(Scrobble.user_id == user_id)
            .group_by(Scrobble.source)
        )
        return dict(rows.all())


def test_selects_counted_music_from_before_the_first_scrobble() -> None:
    rows = [
        row(at(1), seconds=200),  # długi odsłuch: liczy się
        row(at(2), seconds=40, reason="trackdone"),  # krótki, ale dosłuchany: liczy się
        row(at(3), seconds=40),  # przeskoczony po 40 s
        row(at(4), seconds=100),  # przeskoczony przed 2 minutami
        row(at(5), seconds=20, reason="trackdone"),  # dosłuchany, ale krótszy niż 30 s
        row(at(6), incognito=True),
        row(at(7), artist=None, track=None),  # podcast
        row(CUTOFF + timedelta(minutes=5)),  # okres Last.fm
        # Skończony po CUTOFF, ale zaczęty przed nim: liczy się początek
        row(CUTOFF + timedelta(seconds=60), seconds=180),
    ]

    plays, summary = select_plays(iter(rows), CUTOFF)

    assert (summary.rows, summary.selected) == (9, 3)
    assert (summary.too_short, summary.private, summary.not_music) == (3, 1, 1)
    assert summary.after_cutoff == 1
    # Początek odtwarzania to koniec minus czas słuchania
    assert plays[0].played_at == at(1) - timedelta(seconds=200)
    assert plays[-1].played_at == CUTOFF - timedelta(seconds=120)
    assert plays[0].album_name == "Humbug"
    assert summary.first == plays[0].played_at


def test_import_adds_spotify_plays_and_recomputes_aggregates(
    clean_db: Engine, person: int, tmp_path: Path
) -> None:
    folder = write_export(
        tmp_path / "eksport",
        {
            # Późniejsze odsłuchy w pliku, który sortuje się wcześniej (jak w prawdziwym eksporcie)
            "Streaming_History_Audio_2019-2020_1.json": [
                row(at(1, year=2020), "Myslovitz", "Długość dźwięku samotności")
            ],
            "Streaming_History_Audio_2019_0.json": [
                row(at(1)),
                # Ta sama osoba, inna wielkość liter: ten sam artysta w bazie
                row(at(2), "arctic monkeys", "Cornerstone"),
            ],
            # Wideo pomijamy, nawet gdy wiersz wygląda jak muzyka
            "Streaming_History_Video_2019-2024.json": [row(at(3))],
        },
    )

    summary = import_spotify(clean_db, "Ania", folder)

    assert (summary.selected, summary.written, summary.new_artists) == (3, 3, 1)
    assert plays_by_source(clean_db, person) == {"lastfm": 1, "spotify": 3}
    with Session(clean_db) as session:
        assert session.scalar(select(func.count()).select_from(Artist)) == 2
        monkeys = session.scalars(select(Artist).where(Artist.name_key == "arctic monkeys")).one()
        first = session.get_one(FirstListen, (person, monkeys.id))
        assert first.first_at == at(1) - timedelta(seconds=200)
        assert (first.last_at, first.total_plays) == (CUTOFF, 3)
        weeks = session.scalars(
            select(WeeklyArtistStats.week).where(WeeklyArtistStats.user_id == person)
        ).all()
        assert min(weeks).year == 2019


def test_running_again_adds_nothing(clean_db: Engine, person: int, tmp_path: Path) -> None:
    folder = write_export(
        tmp_path / "eksport", {"Streaming_History_Audio_2019_0.json": [row(at(1))]}
    )
    import_spotify(clean_db, "ania", folder)

    again = import_spotify(clean_db, "ania", folder)

    assert again.written == 0
    assert plays_by_source(clean_db, person) == {"lastfm": 1, "spotify": 1}


def test_repeated_rows_are_stored_once(clean_db: Engine, person: int, tmp_path: Path) -> None:
    # Eksport ma czasem ten sam odsłuch dwa razy; obok powtórka po 10 s (jak na Last.fm)
    rows = [row(at(1)), row(at(1)), row(at(1) + timedelta(seconds=10), seconds=190)]
    folder = write_export(tmp_path / "eksport", {"Streaming_History_Audio_2019_0.json": rows})

    summary = import_spotify(clean_db, "ania", folder)

    # Identyczny wiersz to też powtórka w odstępie poniżej 30 s
    assert (summary.written, summary.duplicates) == (1, 2)


def test_dry_run_only_counts(clean_db: Engine, person: int, tmp_path: Path) -> None:
    folder = write_export(
        tmp_path / "eksport", {"Streaming_History_Audio_2019_0.json": [row(at(1))]}
    )

    summary = import_spotify(clean_db, "ania", folder, dry_run=True)

    assert (summary.selected, summary.written) == (1, 0)
    assert plays_by_source(clean_db, person) == {"lastfm": 1}


def test_refuses_person_without_lastfm_history(clean_db: Engine, tmp_path: Path) -> None:
    folder = write_export(
        tmp_path / "eksport", {"Streaming_History_Audio_2019_0.json": [row(at(1))]}
    )
    with pytest.raises(SpotifyImportError, match="nie ma jeszcze historii"):
        import_spotify(clean_db, "nikt", folder)

    with Session(clean_db) as session:
        session.add(LfmUser(username="nowa", display_name="nowa"))
        session.commit()
    with pytest.raises(SpotifyImportError, match="nie ma jeszcze historii"):
        import_spotify(clean_db, "nowa", folder)


def test_refuses_folder_without_export(clean_db: Engine, person: int, tmp_path: Path) -> None:
    with pytest.raises(SpotifyImportError, match="nie ma plików"):
        import_spotify(clean_db, "ania", tmp_path)


def test_waits_for_running_lastfm_import(clean_db: Engine, person: int, tmp_path: Path) -> None:
    folder = write_export(
        tmp_path / "eksport", {"Streaming_History_Audio_2019_0.json": [row(at(1))]}
    )
    lock = try_lock(clean_db, IMPORT_LOCK, person)
    assert lock is not None
    try:
        with pytest.raises(SpotifyImportError, match="Trwa import"):
            import_spotify(clean_db, "ania", folder)
    finally:
        release_lock(lock, IMPORT_LOCK, person)
    assert plays_by_source(clean_db, person) == {"lastfm": 1}
