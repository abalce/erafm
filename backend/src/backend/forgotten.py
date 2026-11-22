"""Zapomniani ulubieńcy: artyści, których osoba kiedyś katowała, a od dawna nie słucha.

1. Szczyt artysty to największa suma odsłuchów z 4 kolejnych tygodni (`weekly_artist_stats`).
   To prawie to samo co kroczące 30 dni ze scrobbli, a liczy się kilkadziesiąt razy szybciej.
2. Przerwę mierzymy tylko w tygodniach, w których osoba w ogóle coś scrobblowała, i tylko
   do jej ostatniego scrobbla, a nie do dziś. Inaczej przerwa w scrobblowaniu całego konta
   (albo dawno zaimportowany profil) robiłaby z każdego artysty zapomnianego.
3. Kandydat: szczyt ≥ 20, razem ≥ 30 odsłuchów, przerwa ≥ 180 dni aktywnego scrobblowania.
4. Wynik = szczyt × ln(dni przerwy): najwyżej najbardziej kochani i najdłużej porzuceni.

Na karcie pokazujemy zwykłe dni kalendarzowe od ostatniego odsłuchu do ostatniego scrobbla
osoby, bo „nie słuchasz od 412 dni” ma być prawdą.
"""

import math
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from pydantic import BaseModel
from sqlalchemy import Engine, Row, text
from sqlalchemy.orm import Session

from .artist import ArtistNotFound
from .config import settings
from .stats import find_imported_user


@dataclass(frozen=True)
class ForgottenParams:
    peak_weeks: int = 4  # długość okna szczytu
    min_peak: int = 20  # odsłuchów w szczycie
    min_total: int = 30  # odsłuchów w całej historii
    min_days: int = 180  # przerwa liczona w dniach aktywnego scrobblowania
    top: int = 20
    tracks: int = 3


DEFAULT_PARAMS = ForgottenParams()


class ForgottenTrack(BaseModel):
    name: str
    plays: int


class ForgottenArtist(BaseModel):
    artist_id: int
    name: str
    image_url: str | None
    total_plays: int
    peak_plays: int  # odsłuchy w najlepszych 4 tygodniach
    peak_start: date  # poniedziałek pierwszego tygodnia szczytu z odsłuchami
    peak_end: date  # niedziela ostatniego tygodnia szczytu
    last_at: datetime  # ostatni odsłuch
    days_since: int  # dni kalendarzowe od ostatniego odsłuchu do ostatniego scrobbla osoby
    score: float
    top_tracks: list[ForgottenTrack]
    monthly: list[int]  # odsłuchy w miesiącach z Forgotten.months, do sparkline'a


class HiddenItem(BaseModel):
    artist_id: int
    name: str


class Forgotten(BaseModel):
    username: str
    last_scrobble_at: datetime | None
    months: list[date]  # pierwsze dni miesięcy od pierwszego do ostatniego scrobbla osoby
    candidates: int  # wszyscy zapomniani spełniający progi (bez ukrytych)
    items: list[ForgottenArtist]
    hidden: list[HiddenItem]  # ukryci przez „Nie pokazuj”, od ostatnio ukrytego


# Szczyt: okno RANGE obejmuje tydzień i :span wcześniej; min(week) w tym samym oknie to
# pierwszy tydzień szczytu, w którym artysta faktycznie grał.
# Przerwa: tygodnie z jakimikolwiek odsłuchami osoby, późniejsze niż tydzień ostatniego
# odsłuchu artysty.
_CANDIDATES = text("""
    WITH last AS (
        SELECT max(last_at) AS at FROM first_listen WHERE user_id = :user_id
    ),
    active_weeks AS (
        SELECT DISTINCT week FROM weekly_artist_stats WHERE user_id = :user_id
    ),
    windows AS (
        SELECT artist_id, week,
               sum(plays) OVER w AS plays,
               min(week) OVER w AS first_week
        FROM weekly_artist_stats
        WHERE user_id = :user_id
        WINDOW w AS (
            PARTITION BY artist_id ORDER BY week
            RANGE BETWEEN CAST(:span AS interval) PRECEDING AND CURRENT ROW
        )
    ),
    peaks AS (
        SELECT DISTINCT ON (artist_id) artist_id, plays, first_week, week AS last_week
        FROM windows
        ORDER BY artist_id, plays DESC, week
    ),
    candidates AS (
        SELECT f.artist_id, f.last_at, f.total_plays,
               p.plays AS peak_plays, p.first_week, p.last_week,
               (SELECT count(*) FROM active_weeks aw
                WHERE aw.week > date_trunc('week', f.last_at AT TIME ZONE :timezone)::date
               ) AS active_weeks
        FROM first_listen f
        JOIN peaks p ON p.artist_id = f.artist_id
        WHERE f.user_id = :user_id
          AND p.plays >= :min_peak
          AND f.total_plays >= :min_total
          AND NOT EXISTS (
              SELECT 1 FROM hidden_artist h
              WHERE h.user_id = f.user_id AND h.artist_id = f.artist_id
          )
    )
    SELECT c.artist_id, a.name, a.image_url, c.total_plays, c.peak_plays,
           c.first_week, c.last_week, c.last_at,
           (last.at AT TIME ZONE :timezone)::date
             - (c.last_at AT TIME ZONE :timezone)::date AS days_since,
           c.peak_plays * ln(c.active_weeks * 7.0::float8) AS score,
           count(*) OVER () AS total
    FROM candidates c
    JOIN artist a ON a.id = c.artist_id
    CROSS JOIN last
    WHERE c.active_weeks >= :min_active_weeks
    ORDER BY score DESC, c.artist_id
    LIMIT :top
""")

_RANGE = text("""
    SELECT date_trunc('month', min(first_at) AT TIME ZONE :timezone)::date AS first_month,
           date_trunc('month', max(last_at) AT TIME ZONE :timezone)::date AS last_month,
           max(last_at) AS last_at
    FROM first_listen
    WHERE user_id = :user_id
""")

_MONTHLY = text("""
    SELECT artist_id, date_trunc('month', played_at AT TIME ZONE :timezone)::date AS month,
           count(*) AS plays
    FROM scrobble
    WHERE user_id = :user_id AND artist_id = ANY(:ids)
    GROUP BY 1, 2
""")

_TRACKS = text("""
    SELECT artist_id, name, plays
    FROM (
        SELECT s.artist_id, t.name, count(*) AS plays,
               row_number() OVER (
                   PARTITION BY s.artist_id ORDER BY count(*) DESC, t.name
               ) AS rank
        FROM scrobble s
        JOIN track t ON t.id = s.track_id
        WHERE s.user_id = :user_id AND s.artist_id = ANY(:ids)
        GROUP BY s.artist_id, t.id, t.name
    ) ranked
    WHERE rank <= :tracks
    ORDER BY artist_id, rank
""")

_HIDDEN = text("""
    SELECT h.artist_id, a.name
    FROM hidden_artist h
    JOIN artist a ON a.id = h.artist_id
    WHERE h.user_id = :user_id
    ORDER BY h.hidden_at DESC, h.artist_id
""")


def _months(first: date, last: date) -> list[date]:
    months = []
    month = first
    while month <= last:
        months.append(month)
        month = date(month.year + month.month // 12, month.month % 12 + 1, 1)
    return months


def _ranked(session: Session, user_id: int, params: ForgottenParams) -> list[Row]:
    """Najlepsi zapomniani (bez ukrytych), od najwyższego wyniku; `total` w każdym wierszu
    to liczba wszystkich spełniających progi."""
    return list(
        session.execute(
            _CANDIDATES,
            {
                "user_id": user_id,
                "timezone": settings.app_timezone,
                "span": f"{params.peak_weeks - 1} weeks",
                "min_peak": params.min_peak,
                "min_total": params.min_total,
                "min_active_weeks": math.ceil(params.min_days / 7),
                "top": params.top,
            },
        ).all()
    )


def forgotten_peaks(session: Session, user_id: int, count: int) -> list[tuple[int, int]]:
    """(artysta, odsłuchy w szczycie) dla `count` najlepszych zapomnianych: ziarna trybu
    „odkop stare” w odkrywaniu."""
    rows = _ranked(session, user_id, ForgottenParams(top=count))
    return [(r.artist_id, r.peak_plays) for r in rows]


def forgotten(db: Engine, username: str, params: ForgottenParams = DEFAULT_PARAMS) -> Forgotten:
    """Zapomniani ulubieńcy osoby o znormalizowanym nicku (wyjątki jak w
    stats.find_imported_user)."""
    timezone = settings.app_timezone
    with Session(db) as session:
        user = find_imported_user(session, username)
        common = {"user_id": user.id, "timezone": timezone}
        hidden = [
            HiddenItem(artist_id=r.artist_id, name=r.name) for r in session.execute(_HIDDEN, common)
        ]
        span = session.execute(_RANGE, common).one()
        if span.last_at is None:
            return Forgotten(
                username=user.username,
                last_scrobble_at=None,
                months=[],
                candidates=0,
                items=[],
                hidden=hidden,
            )

        rows = _ranked(session, user.id, params)

        months = _months(span.first_month, span.last_month)
        position = {month: i for i, month in enumerate(months)}
        ids = [r.artist_id for r in rows]
        monthly: dict[int, list[int]] = {i: [0] * len(months) for i in ids}
        tracks: dict[int, list[ForgottenTrack]] = defaultdict(list)
        if ids:
            for r in session.execute(_MONTHLY, {**common, "ids": ids}):
                monthly[r.artist_id][position[r.month]] = r.plays
            for r in session.execute(_TRACKS, {**common, "ids": ids, "tracks": params.tracks}):
                tracks[r.artist_id].append(ForgottenTrack(name=r.name, plays=r.plays))

        return Forgotten(
            username=user.username,
            last_scrobble_at=span.last_at,
            months=months,
            candidates=rows[0].total if rows else 0,
            items=[
                ForgottenArtist(
                    artist_id=r.artist_id,
                    name=r.name,
                    image_url=r.image_url,
                    total_plays=r.total_plays,
                    peak_plays=r.peak_plays,
                    peak_start=r.first_week,
                    peak_end=r.last_week + timedelta(days=6),
                    last_at=r.last_at,
                    days_since=r.days_since,
                    score=round(r.score, 1),
                    top_tracks=tracks[r.artist_id],
                    monthly=monthly[r.artist_id],
                )
                for r in rows
            ],
            hidden=hidden,
        )


def _check(session: Session, username: str, artist_id: int) -> int:
    user = find_imported_user(session, username)
    if session.scalar(text("SELECT 1 FROM artist WHERE id = :id"), {"id": artist_id}) is None:
        raise ArtistNotFound
    return user.id


def hide_artist(db: Engine, username: str, artist_id: int) -> None:
    """„Nie pokazuj”: artysta znika z zapomnianych tej osoby. Powtórka nic nie zmienia."""
    with Session(db) as session:
        user_id = _check(session, username, artist_id)
        session.execute(
            text(
                "INSERT INTO hidden_artist (user_id, artist_id) VALUES (:user_id, :artist_id) "
                "ON CONFLICT DO NOTHING"
            ),
            {"user_id": user_id, "artist_id": artist_id},
        )
        session.commit()


def unhide_artist(db: Engine, username: str, artist_id: int) -> None:
    """Cofa „Nie pokazuj”. Artysta, który nie był ukryty, to nie błąd."""
    with Session(db) as session:
        user_id = _check(session, username, artist_id)
        session.execute(
            text("DELETE FROM hidden_artist WHERE user_id = :user_id AND artist_id = :artist_id"),
            {"user_id": user_id, "artist_id": artist_id},
        )
        session.commit()
