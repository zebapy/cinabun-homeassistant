# Cinabun for Home Assistant

See what you're watching in [Cinabun](https://cinabun.com), browse your Library
and upcoming episodes from Home Assistant, and play any of it on your LG TV.

## What you get

| Entity | What it shows |
| --- | --- |
| `media_player.cinabun` | **Playing** while Cinabun plays something, with the title, poster and position. Open it to browse Continue watching, your Library, upcoming episodes, and popular and top rated movies and series, or to search. Picking anything opens it in Cinabun on your TV. |
| `sensor.cinabun_latest` | The last thing you played. Its attributes have the id, poster, percent and a web link. |
| `sensor.cinabun_continue_watching` | How many titles are in Continue watching. The list is in `items`. |
| `sensor.cinabun_library` | How many titles are in your Library. The list is in `items`. |
| `sensor.cinabun_next_episode` | When the next episode of a show you follow comes out. The next two weeks are in `episodes`. |
| `event.cinabun_sent` | Fires when you pick **Send to Home Assistant** on a title in Cinabun. Its data has `media_content_id`, `title`, `poster`, `type`, `title_id` and `video_id`. |

And one action, `cinabun.search`, which opens Cinabun's search on the TV.

## Before you start

- **Cinabun Pro**, because the integration uses an API key.
- **An API key.** In Cinabun, switch to the profile Home Assistant should follow,
  open **Settings → API keys**, and create one. Copy it: it's shown once.
- **To play on the TV:** Home Assistant's
  [LG webOS TV integration](https://www.home-assistant.io/integrations/webostv/),
  set up for your TV, and Cinabun installed on it. The TV has to be on.

## Install

### With HACS

1. In HACS, open the ⋮ menu → **Custom repositories**.
2. Add `https://github.com/zebapy/cinabun-homeassistant` as an **Integration**.
3. Search for **Cinabun**, select **Download**, and restart Home Assistant.

### By hand

Copy `custom_components/cinabun` into your Home Assistant `config/custom_components/`
folder and restart Home Assistant.

## Set up

1. Go to **Settings → Devices & services → Add integration** and pick **Cinabun**.
2. Paste the API key. Leave the server as `https://app.cinabun.com`.
3. Pick your LG TV, or skip it and add it later under the integration's **Configure**.

If you revoke the key, or the account leaves Pro, Home Assistant asks for a new key.

## Examples

### Send to Home Assistant: turn the TV on and play

In Cinabun, open a title, select **⋯ → Send to Home Assistant** and pick a stream.
(The menu item shows once this integration has used the profile's API key.) Within
about 5 seconds `event.cinabun_sent` fires. This automation turns the TV on, waits
for it, and plays what you sent:

```yaml
alias: Play what Cinabun sent
triggers:
  - trigger: state
    entity_id: event.cinabun_sent
    not_from: unavailable
    not_to: unavailable
actions:
  - action: media_player.turn_on
    target:
      entity_id: media_player.lg_webos_tv
  - wait_template: "{{ is_state('media_player.lg_webos_tv', 'on') }}"
    timeout: "00:00:45"
    continue_on_timeout: false
  # Gives webOS a moment to start up before it opens an app.
  - delay: "00:00:05"
  - action: media_player.play_media
    target:
      entity_id: media_player.cinabun
    data:
      media_content_type: video
      media_content_id: "{{ trigger.to_state.attributes.media_content_id }}"
```

`media_player.turn_on` on an LG TV needs the webOS integration's turn-on trigger
(usually Wake on LAN) set up. Add lights, a soundbar or anything else you like.

### Other examples

Resume the last thing you watched on the TV:

```yaml
action: media_player.play_media
target:
  entity_id: media_player.cinabun
data:
  media_content_type: video
  media_content_id: "watch:{{ state_attr('sensor.cinabun_latest', 'id') }}"
```

Dim the lights while something plays:

```yaml
triggers:
  - trigger: state
    entity_id: media_player.cinabun
    to: playing
actions:
  - action: light.turn_on
    target:
      area_id: living_room
    data:
      brightness_pct: 15
```

Search from a text box on a dashboard:

```yaml
action: cinabun.search
data:
  query: "{{ states('input_text.cinabun_search') }}"
```

`media_content_id` takes `watch:<id>` (resume an item from Latest or Continue
watching), `title:movie:<imdb id>` or `title:series:<imdb id>` (open its page),
and `search:<text>`.

## How it works

Every 30 seconds the integration reads Recent, Continue watching and the Library
with your API key, and a few times a day it checks Cinemeta for new episodes of
the shows you follow. "Playing" means the Cinabun player saved its position in the
last 45 seconds, so it turns idle shortly after you pause or stop. It can't pause
or seek the player yet.

## Develop

```sh
uv sync
uv run ruff format . && uv run ruff check .
uv run pytest
```

Commit messages and PR titles follow [Conventional Commits](https://www.conventionalcommits.org/).
release-please turns merged PRs into a release PR; merging that tags a release,
which HACS shows as the new version. Don't change the version by hand.
