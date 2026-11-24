# Collected posts

Public posts used by the discovery engine, after de-duplication and spam removal.
No usernames or profile links are stored. Each row links to its public source page.

| Source | Folder | Posts | Date range |
|---|---|---|---|
| app_store | [appstore/](appstore/posts.csv) | 977 | 2017-09-27 to 2026-11-23 |
| play_store | [playstore/](playstore/posts.csv) | 2,201 | 2025-01-28 to 2026-11-23 |
| reddit | [reddit/](reddit/posts.csv) | 2,158 | 2014-09-13 to 2026-11-23 |
| youtube | [youtube/](youtube/posts.csv) | 1,092 | n/a |

## Collection runs (before cleaning)

| Source | Collected at (UTC) | Items | Breakdown |
|---|---|---|---|
| reddit | 2026-11-24T18:10:10+00:00 | 2,351 | r/hyderabad: 636, r/bangalore: 455, r/india: 389, r/Chennai: 278, r/mumbai: 155, r/delhi: 144, r/indiasocial: 134, r/pune: 69, r/chennai: 51, r/gurgaon: 40 |
| play_store | 2026-11-24T18:12:45+00:00 | 2,800 | newest: 1400, most_relevant: 1400 |
| app_store | 2026-11-24T18:13:12+00:00 | 1,000 | mostrecent: 500, mosthelpful: 500 |
| youtube | 2026-11-24T18:15:18+00:00 | 1,510 | kCuaaEewDzI: 120, OIKAZzPiPmw: 120, MPCycaPFvzw: 120, SMEQZojl8H0: 120, 0Zyf6PKtqs8: 120, MH8H9UlxLYc: 111, BLaEq7YdiLk: 99, sbn7gpidVkM: 88, QdbeNS-mHlI: 74, L1gdupR2fxI: 57, sc-akejoCS4: 53, 0zeQzEmQX98: 52, VRM-yYlA6k4: 43, 3fbai0sJCfw: 30, ap-RtXiiiQ4: 29 |

## Reddit posts after cleaning, by subreddit and type

| Subreddit | UC mentions | Who do I call? | Total |
|---|---|---|---|
| r/india | 355 | 19 | 374 |
| r/hyderabad | 341 | 241 | 582 |
| r/chennai | 257 | 41 | 298 |
| r/indiasocial | 112 | 0 | 112 |
| r/delhi | 8 | 121 | 129 |
| r/bangalore | 0 | 416 | 416 |
| r/mumbai | 0 | 144 | 144 |
| r/pune | 0 | 66 | 66 |
| r/gurgaon | 0 | 37 | 37 |

Reddit refuses anonymous requests, so Reddit items come from the public Arctic Shift archive (arctic-shift.photon-reddit.com); each row links to the original Reddit page.

Columns: `id` (stable hash), `source`, `where` (sort order / subreddit / video id / file),
`date`, `rating` (stars, stores only), `kind` (review / uc_mention / who_do_i_call),
`lang` (english / hinglish / hindi / other), `text`, `url`.
