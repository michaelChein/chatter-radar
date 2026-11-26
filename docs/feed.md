# Task feed

Chatter Radar serves your tasks at `/api/feed` so other apps can show them as a list and mark them done. It is off until `RADAR_FEED_TOKEN` is set. Every call needs the header `Authorization: Bearer <RADAR_FEED_TOKEN>`. That token opens only these three addresses, not the rest of Chatter Radar.

## Read the tasks

`GET /api/feed`

```json
{
  "name": "Chatter Radar",
  "description": "Tasks Chatter Radar found in your chats. To edit them: https://radar.example",
  "items": [
    {"id": "42", "text": "Return the drill", "done": false, "due": "2026-12-04 18:00", "note": "To Gil, after school"},
    {"id": "17", "text": "Pay the class trip", "done": true}
  ],
  "done_url": "/api/feed/{id}/done",
  "reopen_url": "/api/feed/{id}/reopen"
}
```

- `items` holds the open tasks, then the tasks marked done in the last 7 days (`"done": true`). A task marked irrelevant, replaced or cancelled leaves the feed.
- `due` is `YYYY-MM-DD`, with ` HH:MM` when the task has a time, in Chatter Radar's time zone (`RADAR_TZ`). `note` is the task's details. Both appear only when set.
- The chat messages a task came from are never in the feed.
- The link in `description` is `RADAR_PUBLIC_URL` when set, otherwise the address the feed was called at.

## Mark a task done, or open it again

`POST /api/feed/{id}/done` and `POST /api/feed/{id}/reopen`, with the same header and no body. Each answers `{"id": "42", "done": true}` (or `false`), or 404 for an unknown id. `done_url` and `reopen_url` in the feed are these addresses, relative to the feed's own address, with `{id}` to be replaced by the task's id.

## Who uses it

- **Pinkas** shows the feed as a connected list: give it the feed's full address and the token as the key.
- Your own script, bot or dashboard: read the feed every few minutes and post to `done_url` when something is done.
