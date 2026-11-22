"""Testy zapomnianych ulubieńców na sztucznych scrobblach."""

import math
from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta

import httpx
import pytest
import respx
from fastapi.testclient import TestClient
from procrastinate import testing
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session
from tenacity import wait_none

from backend import worker
from backend.aggregates import recompute_user_stats
from backend.forgotten import forgotten, hide_artist
from backend.lastfm import LastfmClient
from backend.main import app, get_db
from backend.recommend import SeedSource, recommendations
from backend.similar import run_similar

MONDAY = date(2024, 1, 1)

# id artysty: (nazwa, utwory)
ARTISTS = {
    1: ("Tło", ["Codziennie"]),
    2: ("Lorde", ["Royals", "Ribs"]),
    3: ("Lana Del Rey", ["Video Games"]),
    4: ("Świeża", ["Nowość"]),
    5: ("Za mało", ["Raz"]),
}


def week(n: int) -> date:
    return MONDAY + timedelta(weeks=n)


def load(db: Engine, plays: list[tuple[int, int, int]]) -> None:
    """Osoba `ala` i jej odsłuchy (artysta, tydzień, ile razy) w środy w południe UTC.
    Utwory artysty grane są na zmianę, zaczynając od pierwszego."""
    scrobbles = []
    for artist_id, n, count in plays:
        start = datetime.combine(week(n) + timedelta(days=2), datetime.min.time(), UTC)
        tracks = ARTISTS[artist_id][1]
        for i in range(count):
            scrobbles.append(
                {
                    "at": start + timedelta(hours=12, minutes=i),
                    "track": artist_id * 10 + i % len(tracks),
                    "artist": artist_id,
                }
            )
    with db.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO lfm_user (id, username, display_name, last_synced_at) "
                "VALUES (1, 'ala', 'Ala', now())"
            )
        )
        conn.execute(
            text("INSERT INTO artist (id, name, name_key) VALUES (:id, :name, lower(:name))"),
            [{"id": i, "name": name} for i, (name, _) in ARTISTS.items()],
        )
        # Jawne id nie przesuwają sekwencji: kolejni artyści (podobni) dostaną następne
        conn.execute(text("SELECT setval('artist_id_seq', (SELECT max(id) FROM artist))"))
        conn.execute(
            text(
                "INSERT INTO track (id, artist_id, name, name_key) "
                "VALUES (:id, :artist, :name, lower(:name))"
            ),
            [
                {"id": i * 10 + k, "artist": i, "name": track}
                for i, (_, tracks) in ARTISTS.items()
                for k, track in enumerate(tracks)
            ],
        )
        conn.execute(
            text(
                "INSERT INTO scrobble (user_id, played_at, track_id, artist_id) "
                "VALUES (1, :at, :track, :artist)"
            ),
            scrobbles,
        )
    with Session(db) as session:
        recompute_user_stats(session, 1)
        session.commit()


def scenario(db: Engine) -> None:
    """100 tygodni codziennego Tła. Lorde katowana w tygodniach 10–13, Lana w 30–33,
    potem cisza. Świeża ma szczyt, ale niedawno (tygodnie 80–83), a Za mało nigdy nie
    miała szczytu (po 4 odsłuchy przez 8 tygodni: razem 32, ale szczyt 16)."""
    plays = [(1, n, 5) for n in range(100)]
    plays += [(2, n, 10) for n in range(10, 14)]
    plays += [(3, n, 15) for n in range(30, 34)]
    plays += [(4, n, 10) for n in range(80, 84)]
    plays += [(5, n, 4) for n in range(40, 48)]
    load(db, plays)


def test_long_forgotten_peaks_are_listed(clean_db: Engine) -> None:
    scenario(clean_db)

    result = forgotten(clean_db, "ala")

    # Tło gra do końca, a historia kończy się w 2025 roku: przerwę liczymy do ostatniego
    # scrobbla osoby, nie do dziś, więc Tło nie jest zapomniane
    assert [i.name for i in result.items] == ["Lana Del Rey", "Lorde"]
    assert result.candidates == 2
    assert result.last_scrobble_at == datetime(2025, 11, 26, 12, 4, tzinfo=UTC)


def test_card_numbers(clean_db: Engine) -> None:
    scenario(clean_db)

    lorde = forgotten(clean_db, "ala").items[1]

    assert (lorde.peak_plays, lorde.total_plays) == (40, 40)
    assert (lorde.peak_start, lorde.peak_end) == (week(10), week(13) + timedelta(days=6))
    # 86 tygodni od środy tygodnia 13 do środy tygodnia 99, każdy z odsłuchami
    assert lorde.days_since == 86 * 7
    assert lorde.score == pytest.approx(40 * math.log(86 * 7), abs=0.1)
    assert [(t.name, t.plays) for t in lorde.top_tracks] == [("Ribs", 20), ("Royals", 20)]


def test_sparkline_covers_whole_history(clean_db: Engine) -> None:
    scenario(clean_db)

    result = forgotten(clean_db, "ala")
    lorde = result.items[1]

    assert result.months[0] == date(2024, 1, 1)
    assert result.months[-1] == date(2025, 11, 1)
    assert len(lorde.monthly) == len(result.months)
    # Tygodnie 10–13 to środy 13, 20 i 27 marca oraz 3 kwietnia 2024
    assert lorde.monthly[2:4] == [30, 10]
    assert sum(lorde.monthly) == 40


def test_account_gap_does_not_make_everyone_forgotten(clean_db: Engine) -> None:
    # Ala scrobbluje 20 tygodni, potem rok przerwy w całym koncie i 10 tygodni nowej muzyki.
    # Kalendarzowo od Lorde minęło ponad 400 dni, ale aktywnych tygodni tylko 10.
    plays = [(2, n, 10) for n in range(20)]
    plays += [(1, n, 5) for n in range(72, 82)]
    load(clean_db, plays)

    result = forgotten(clean_db, "ala")

    assert result.items == []
    assert result.candidates == 0


def test_short_history_has_no_forgotten(clean_db: Engine) -> None:
    load(clean_db, [(2, n, 10) for n in range(4)])

    assert forgotten(clean_db, "ala").items == []


@pytest.fixture
def client(clean_db: Engine) -> Iterator[TestClient]:
    # Endpoint rekomendacji może zlecić pobranie podobnych: kolejka w pamięci
    with worker.app.replace_connector(testing.InMemoryConnector()):
        app.dependency_overrides[get_db] = lambda: clean_db
        yield TestClient(app)
        app.dependency_overrides.clear()


def test_endpoint(client: TestClient, clean_db: Engine) -> None:
    scenario(clean_db)

    body = client.get("/api/users/Ala/forgotten").json()

    assert [i["name"] for i in body["items"]] == ["Lana Del Rey", "Lorde"]
    assert body["items"][0]["peak_start"] == "2024-07-29"
    assert body["hidden"] == []


def test_hide_and_unhide(client: TestClient, clean_db: Engine) -> None:
    scenario(clean_db)

    assert client.post("/api/users/ala/hidden-artists/2").status_code == 204
    # Drugi raz to samo: bez błędu i bez dubla
    assert client.post("/api/users/ala/hidden-artists/2").status_code == 204
    hidden = client.get("/api/users/ala/forgotten").json()
    assert [i["name"] for i in hidden["items"]] == ["Lana Del Rey"]
    assert hidden["candidates"] == 1
    assert hidden["hidden"] == [{"artist_id": 2, "name": "Lorde"}]

    assert client.delete("/api/users/ala/hidden-artists/2").status_code == 204
    shown = client.get("/api/users/ala/forgotten").json()
    assert [i["name"] for i in shown["items"]] == ["Lana Del Rey", "Lorde"]
    assert shown["hidden"] == []


def test_hide_unknown_artist(client: TestClient, clean_db: Engine) -> None:
    scenario(clean_db)

    response = client.post("/api/users/ala/hidden-artists/999")

    assert (response.status_code, response.json()) == (404, {"detail": "artist_not_found"})


def test_unknown_person(client: TestClient) -> None:
    for response in (
        client.get("/api/users/nikt/forgotten"),
        client.post("/api/users/nikt/hidden-artists/1"),
    ):
        assert (response.status_code, response.json()) == (404, {"detail": "not_imported"})


def test_unhide_passes_cors(client: TestClient) -> None:
    # Frontend z innego adresu (lokalnie) musi móc wysłać DELETE, nie tylko GET i POST
    response = client.options(
        "/api/users/ala/hidden-artists/1",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "DELETE",
        },
    )

    assert response.status_code == 200


# --- „odkop stare”: rekomendacje z zapomnianych ulubieńców ---


def add_similar(db: Engine, pairs: list[tuple[str, str, float]]) -> None:
    """Podobni (ziarno, kandydat, match); wszystkie ziarna oznaczone jako pobrane."""
    with db.begin() as conn:
        for _, candidate, _ in pairs:
            conn.execute(
                text(
                    "INSERT INTO artist (name, name_key) VALUES (:n, lower(:n)) "
                    "ON CONFLICT (name_key) DO NOTHING"
                ),
                {"n": candidate},
            )
        conn.execute(
            text(
                "INSERT INTO artist_similar (artist_id, similar_id, match) "
                "SELECT s.id, c.id, :m FROM artist s, artist c WHERE s.name = :s AND c.name = :c"
            ),
            [{"s": s, "c": c, "m": m} for s, c, m in pairs],
        )
        conn.execute(text("UPDATE artist SET similar_fetched_at = now() WHERE id <= 5"))


def old_favourites(db: Engine) -> None:
    scenario(db)
    add_similar(
        db,
        [
            ("Lorde", "Clairo", 0.9),
            ("Lorde", "Tło", 1.0),  # znane: odpada
            ("Lana Del Rey", "Weyes Blood", 0.8),
            ("Tło", "Nowy z ostatnich", 1.0),  # Tło to ziarno trybu zwykłego, nie tego
        ],
    )


def test_old_favourites_are_seeds(clean_db: Engine) -> None:
    old_favourites(clean_db)

    result = recommendations(clean_db, "ala", source=SeedSource.FORGOTTEN)

    # Wagi to odsłuchy w szczycie: Lorde 40, Lana 60
    assert (result.source, result.seeds, result.pending) == (SeedSource.FORGOTTEN, 2, 0)
    assert [(r.name, r.because) for r in result.items] == [
        ("Clairo", ["Lorde"]),
        ("Weyes Blood", ["Lana Del Rey"]),
    ]
    assert result.items[0].score == pytest.approx(0.9 * math.log(41), abs=1e-3)
    recent = recommendations(clean_db, "ala")
    assert [r.name for r in recent.items] == ["Nowy z ostatnich"]


def test_hidden_artist_is_not_a_seed(clean_db: Engine) -> None:
    old_favourites(clean_db)
    hide_artist(clean_db, "ala", 2)  # Lorde

    result = recommendations(clean_db, "ala", source=SeedSource.FORGOTTEN)

    assert result.seeds == 1
    assert [r.name for r in result.items] == ["Weyes Blood"]


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.mark.anyio
async def test_worker_fetches_similar_for_old_favourites_too(clean_db: Engine) -> None:
    scenario(clean_db)
    asked: list[str] = []

    def lastfm(request: httpx.Request) -> httpx.Response:
        asked.append(request.url.params["artist"])
        return httpx.Response(200, json={"similarartists": {"artist": []}})

    with respx.mock as mock:
        mock.get(host="ws.audioscrobbler.com", path="/2.0/").mock(side_effect=lastfm)
        async with LastfmClient("test-key", max_rate=1000, retry_wait=wait_none()) as client:
            await run_similar(client, clean_db, "ala")

    # Tło: ostatnie 90 dni; Lana i Lorde: zapomniani
    assert sorted(asked) == ["Lana Del Rey", "Lorde", "Tło"]


def test_endpoint_seed_source(client: TestClient, clean_db: Engine) -> None:
    old_favourites(clean_db)

    body = client.get("/api/users/ala/recommendations", params={"seeds": "forgotten"}).json()

    assert body["source"] == "forgotten"
    assert [r["name"] for r in body["items"]] == ["Clairo", "Weyes Blood"]
    response = client.get("/api/users/ala/recommendations", params={"seeds": "dawne"})
    assert (response.status_code, response.json()) == (422, {"detail": "invalid_seeds"})
