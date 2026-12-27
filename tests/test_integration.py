from datetime import timedelta

from homeassistant import config_entries
from homeassistant.components.media_player import BrowseMedia
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_mock_service

from custom_components.cinabun.const import CINEMETA_URL, DOMAIN

URL = "https://app.cinabun.com"
KEY = "mat_test"


def mock_api(
    aioclient_mock,
    *,
    saved_seconds_ago: int = 10,
    status: int = 200,
    sends: list | None = None,
    sends_status: int = 200,
) -> None:
    saved = (dt_util.utcnow() - timedelta(seconds=saved_seconds_ago)).isoformat()
    item = {
        "id": "w1",
        "title": "Dune",
        "poster": "https://img/dune.jpg",
        "position": 600,
        "duration": 9300,
        "percent": 6,
        "updatedAt": saved,
        "webUrl": f"{URL}/play?watch=w1",
        "type": "movie",
        "titleId": "tt1160419",
        "videoId": "tt1160419",
        "hasStream": True,
    }
    aioclient_mock.get(f"{URL}/api/watch/recent", json={"items": [item]}, status=status)
    aioclient_mock.get(f"{URL}/api/watch/continue", json={"items": [item]})
    library = {"id": "tt0111161", "type": "movie", "name": "The Shawshank Redemption", "poster": None}
    aioclient_mock.get(f"{URL}/api/library", json={"items": [library]})
    aioclient_mock.get(f"{URL}/api/shows/followed", json={"shows": []})
    aioclient_mock.get(f"{URL}/api/home-assistant/sends", json={"sends": sends or []}, status=sends_status)
    aioclient_mock.get(
        f"{CINEMETA_URL}/catalog/movie/top/search=dune.json",
        json={"metas": [{"id": "tt1160419", "type": "movie", "name": "Dune"}]},
    )
    aioclient_mock.get(f"{CINEMETA_URL}/catalog/series/top/search=dune.json", json={"metas": []})


async def set_up(hass: HomeAssistant, tv: str | None = "media_player.lg_tv") -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Cinabun",
        data={"url": URL, "api_key": KEY},
        options={"tv_entity": tv} if tv else {},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_setup_asks_for_a_key_and_checks_it(hass: HomeAssistant, aioclient_mock) -> None:
    mock_api(aioclient_mock)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"url": URL, "api_key": KEY})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {"url": URL, "api_key": KEY}


async def test_setup_says_so_when_the_key_is_refused(hass: HomeAssistant, aioclient_mock) -> None:
    aioclient_mock.get(f"{URL}/api/watch/recent", status=401, json={"message": "nope"})
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"url": URL, "api_key": KEY})
    assert result["errors"] == {"base": "invalid_auth"}


async def test_shows_what_is_playing_and_the_lists_as_sensors(hass: HomeAssistant, aioclient_mock) -> None:
    mock_api(aioclient_mock)
    await set_up(hass)
    player = hass.states.get("media_player.cinabun")
    assert player.state == "playing"
    assert player.attributes["media_title"] == "Dune"
    assert hass.states.get("sensor.cinabun_latest").state == "Dune"
    assert hass.states.get("sensor.cinabun_continue_watching").state == "1"
    assert hass.states.get("sensor.cinabun_library").attributes["items"][0]["name"] == "The Shawshank Redemption"
    assert hass.states.get("sensor.cinabun_next_episode").state == "unknown"


async def test_is_idle_once_the_player_stops_saving(hass: HomeAssistant, aioclient_mock) -> None:
    mock_api(aioclient_mock, saved_seconds_ago=300)
    await set_up(hass)
    assert hass.states.get("media_player.cinabun").state == "idle"


async def test_a_refused_key_asks_to_enter_a_new_one(hass: HomeAssistant, aioclient_mock) -> None:
    aioclient_mock.get(f"{URL}/api/watch/recent", status=401, json={"message": "That API key doesn't exist."})
    entry = MockConfigEntry(domain=DOMAIN, title="Cinabun", data={"url": URL, "api_key": KEY})
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is config_entries.ConfigEntryState.SETUP_ERROR
    assert [f["step_id"] for f in hass.config_entries.flow.async_progress()] == ["reauth_confirm"]


async def test_the_browser_lists_continue_watching_and_plays_it_on_the_tv(hass: HomeAssistant, aioclient_mock) -> None:
    mock_api(aioclient_mock)
    entry = await set_up(hass)
    calls = async_mock_service(hass, "webostv", "command")
    player = hass.data["media_player"].get_entity("media_player.cinabun")

    root = await player.async_browse_media()
    assert [c.title for c in root.children][:3] == ["Continue watching", "Library", "Upcoming episodes"]
    folder: BrowseMedia = await player.async_browse_media(None, "continue")
    assert folder.children[0].media_content_id == "watch:w1"

    await hass.services.async_call(
        "media_player",
        "play_media",
        {"entity_id": "media_player.cinabun", "media_content_type": "video", "media_content_id": "watch:w1"},
        blocking=True,
    )
    assert calls[0].data == {
        "entity_id": "media_player.lg_tv",
        "command": "system.launcher/launch",
        "payload": {"id": "codes.zeb.bijo", "params": {"play": "w1"}},
    }
    assert entry.state is config_entries.ConfigEntryState.LOADED


async def test_search_finds_titles_on_cinemeta(hass: HomeAssistant, aioclient_mock) -> None:
    from homeassistant.components.media_player import SearchMediaQuery

    mock_api(aioclient_mock)
    await set_up(hass)
    player = hass.data["media_player"].get_entity("media_player.cinabun")
    found = await player.async_search_media(SearchMediaQuery(search_query="dune"))
    assert [r.media_content_id for r in found.result] == ["title:movie:tt1160419"]


async def test_the_search_action_opens_search_on_the_tv(hass: HomeAssistant, aioclient_mock) -> None:
    mock_api(aioclient_mock)
    await set_up(hass)
    calls = async_mock_service(hass, "webostv", "command")
    await hass.services.async_call(DOMAIN, "search", {"query": "dune"}, blocking=True)
    assert calls[0].data["payload"]["params"] == {"q": "dune"}


def a_send(send_id: str, seconds_ago: int) -> dict:
    sent = (dt_util.utcnow() - timedelta(seconds=seconds_ago)).isoformat()
    item = {
        "id": f"watch-{send_id}",
        "title": "Dune",
        "poster": None,
        "position": 0,
        "duration": 9300,
        "percent": 0,
        "updatedAt": sent,
        "webUrl": f"{URL}/play?watch=watch-{send_id}",
        "type": "movie",
        "titleId": "tt1160419",
        "videoId": "tt1160419",
    }
    return {"id": send_id, "sentAt": sent, "item": item}


async def test_a_title_sent_from_the_app_fires_the_sent_event_once(hass: HomeAssistant, aioclient_mock) -> None:
    mock_api(aioclient_mock, sends=[a_send("old", 120)])
    entry = await set_up(hass)
    # Sends already there when Home Assistant starts were handled before it restarted.
    assert hass.states.get("event.cinabun_sent").state == "unknown"

    aioclient_mock.clear_requests()
    mock_api(aioclient_mock, sends=[a_send("new", 1), a_send("old", 125)])
    await entry.runtime_data.sends.async_refresh()
    await hass.async_block_till_done()
    sent = hass.states.get("event.cinabun_sent")
    assert sent.attributes["event_type"] == "sent"
    assert sent.attributes["media_content_id"] == "watch:watch-new"
    assert sent.attributes["title"] == "Dune"
    fired_at = sent.state

    await entry.runtime_data.sends.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get("event.cinabun_sent").state == fired_at


async def test_still_loads_when_the_server_has_no_sends_list_yet(hass: HomeAssistant, aioclient_mock) -> None:
    mock_api(aioclient_mock, sends_status=404)
    await set_up(hass)
    assert hass.states.get("media_player.cinabun").state == "playing"
