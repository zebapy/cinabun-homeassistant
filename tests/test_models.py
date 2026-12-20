from datetime import UTC, datetime, timedelta

import pytest
from homeassistant.exceptions import ServiceValidationError

from custom_components.cinabun.models import FollowedShow, Send, WatchItem, new_sends, now_playing, upcoming_episodes
from custom_components.cinabun.tv import Launch

NOW = datetime(2026, 12, 18, 12, 0, tzinfo=UTC)


def watch(updated_at: datetime) -> WatchItem:
    return WatchItem.from_api(
        {
            "id": "w1",
            "title": "Dune",
            "poster": None,
            "position": 600,
            "duration": 9300,
            "percent": 6,
            "updatedAt": updated_at.isoformat().replace("+00:00", "Z"),
            "webUrl": "https://app.cinabun.com/play?watch=w1",
        }
    )


def test_a_video_saved_30_seconds_ago_is_still_playing():
    assert now_playing([watch(NOW - timedelta(seconds=30))], NOW, timedelta(seconds=45)).id == "w1"


def test_a_video_saved_a_minute_ago_is_no_longer_playing():
    assert now_playing([watch(NOW - timedelta(minutes=1))], NOW, timedelta(seconds=45)) is None


def test_nothing_is_playing_when_nothing_was_ever_played():
    assert now_playing([], NOW, timedelta(seconds=45)) is None


SHOW = FollowedShow(id="tt1", name="Severance", poster="p.jpg", watched=frozenset())


def video(season: int, episode: int, released: datetime | None) -> dict:
    return {
        "id": f"tt1:{season}:{episode}",
        "season": season,
        "episode": episode,
        "name": f"Episode {episode}",
        "released": released.isoformat().replace("+00:00", "Z") if released else None,
    }


def test_upcoming_lists_episodes_in_the_next_two_weeks_soonest_first():
    meta = {"name": "Severance", "videos": [video(2, 3, NOW + timedelta(days=9)), video(2, 2, NOW + timedelta(days=2))]}
    episodes = upcoming_episodes([SHOW], {"tt1": meta}, NOW, 14)
    assert [e.label for e in episodes] == ["Severance S2 E2", "Severance S2 E3"]


def test_upcoming_leaves_out_aired_episodes_far_off_episodes_specials_and_undated_ones():
    meta = {
        "name": "Severance",
        "videos": [
            video(1, 1, NOW - timedelta(days=1)),
            video(2, 9, NOW + timedelta(days=30)),
            video(0, 1, NOW + timedelta(days=1)),
            video(2, 4, None),
        ],
    }
    assert upcoming_episodes([SHOW], {"tt1": meta}, NOW, 14) == []


def test_upcoming_skips_a_show_cinemeta_has_no_page_for():
    assert upcoming_episodes([SHOW], {}, NOW, 14) == []


def test_a_watch_id_resumes_on_the_tv():
    assert Launch.parse("watch:abc").params == {"play": "abc"}


def test_a_title_id_opens_the_title_page_on_the_tv():
    assert Launch.parse("title:series:tt1").params == {"title": "tt1", "type": "series"}


def test_a_search_id_searches_on_the_tv():
    assert Launch.parse("search:dune 2").params == {"q": "dune 2"}


@pytest.mark.parametrize("media_id", ["watch:", "title:music:tt1", "title:movie:", "https://evil.example"])
def test_anything_else_is_refused(media_id):
    with pytest.raises(ServiceValidationError):
        Launch.parse(media_id)


def send(send_id: str, minutes_ago: int) -> Send:
    return Send(id=send_id, sent_at=NOW - timedelta(minutes=minutes_ago), item=watch(NOW))


def test_new_sends_are_the_unseen_ones_oldest_first():
    sends = [send("c", 1), send("b", 2), send("a", 3)]
    assert [s.id for s in new_sends(sends, seen={"a"})] == ["b", "c"]
