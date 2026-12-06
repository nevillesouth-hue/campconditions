# SA manual closures

`sa-closures.csv` lists South Australian camps that an official or operator source
says are closed for a long period. Parks SA closures come from the Parks SA feed
and do not belong here. Read by `scripts/sa_closures.py` during the SA build.

| column | meaning |
| --- | --- |
| `camp_id` | OSM id (for example `node/7768632385`), Parks SA booking id, or the camp slug |
| `camp_name` | for people reading the file; the build matches on `camp_id` |
| `closed_until` | `YYYY-MM-DD` (reopens that day), `YYYY-MM` (closed through that month), or `until further notice` |
| `source_name` | short name shown on the page, for example `Nuttbush Retreat website` |
| `source_url` | the official or operator page that says so (https) |
| `checked_on` | `YYYY-MM-DD`, the day someone read that page |

Notices expire by themselves, with no clean-up commit:

- a dated row disappears from the build once its date passes (Adelaide time);
- an `until further notice` row disappears 90 days after `checked_on`, so re-check the source and update the date to keep it;
- a camp with a current Parks SA closure keeps the Parks SA wording.

An expired notice is not a statement that the camp is open. The page falls back to "No current notice".
