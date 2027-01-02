# Poli Noted

[![Poli Noted — Keeping Congress in Check](./poli-noted.jpg)](https://polinoted.com/)

[Open the tracker](https://polinoted.com/) · [Report an issue](https://github.com/yaeloss/poli-noted/issues)

Explore Community Notes on posts by members of the U.S. Congress. Open `index.html` in a browser. No build step or API key is required. X embeds and congressional portraits require an internet connection.

The page has a Congress menu. Until January 3, 2027, the 119th Congress archive is the default view. From that date the 120th Congress is the default. Either view can be opened from the menu, or with `#congress=119` and `#congress=120`.

## Data and updates

[Refresh Poli Noted](https://github.com/yaeloss/poli-noted/actions/workflows/refresh.yml) checks for new X archives twice daily at 08:37 and 16:37 UTC. The live page reads `data/latest.json` (119th Congress archive) and `data/congress-120.json` (120th Congress view) from the public main branch, caches successful 119th updates and falls back to the embedded December 22, 2026 edition. Opening the HTML directly offline uses the bundled editions. Data updates need no Cloudflare credentials or redeployment.

Refresh updates the embedded 120th Congress fallback to match data/congress-120.json. For a manual data correction, run python3 scripts/sync_fallback.py and commit index.html with the data.

The 119th Congress roster, counts, CSV exports and the embedded December 22, 2026 edition stay intact as an archive. Refresh continues to update that archive for posts dated before January 3, 2027. The same refresh also updates the 120th view for members with verified X accounts.

Featured noted posts live in `data/highlights.json`, are fetched independently of the archive date, and render in a dedicated "Featured noted posts" section above "Latest noted posts". Use `{"highlights":[{"tid":"POST_ID"}]}` to feature a post already in `data/latest.json`. For a post that is not in the official archive yet, include `tid`, `b` or `h`, `d`, and the verified note text `s` (plus optional `nid`, `nd`, and `n`). When the official `latest.json` entry appears, that record replaces the inline fields. An empty list hides the featured section and leaves the newest three noted posts unchanged. Highlight edits need no Cloudflare redeployment.

The importer checks all available ZIP parts and rebuilds public counts from current helpful statuses. It preserves the 119th Congress roster and the historical December 12 proposed-only counts. New candidate posts are prioritized newest first, with optional later matches from the Birdwatch archive. Deleted posts, missing authors, renamed handles and budget limits can cause gaps. The roster requires manual review when membership changes.

The January 3, 2027 120th roster is taken from Wikipedia revision 1393781470 and excludes six non-voting delegates. Continuing members keep their existing verified X accounts and note history. Barry Moore, Andy Barr, Julia Letlow, Chris Pappas and Harriet Hageman appear in the Senate on the 120th view; their House-era posts stay attributed to the House. Ten continuing House members have new district numbers after redistricting; the 119th archive keeps the old districts.

102 of the 124 new members now have verified X accounts on the 120th roster. Active verified handles and their numeric IDs are in `scripts/accounts.json`, so refresh can match their posts by ID. Their noted-post counts stay unknown, not zero, until that refresh runs. Archived verified handles stay on the roster with an `(archived)` suffix and are omitted from `scripts/accounts.json`, matching the existing deleted and suspended handles. The other 22 new members stay untracked with unknown counts. `data/candidates-120.json` no longer lists verified, suspended, unavailable, or unrelated handles. `data/verified-accounts-120.json` records the approved account review. Importing these IDs does not change the mapping reservation or the daily post-lookup cap in `scripts/budget.json`.

Minnesota needs a dated update on January 4, 2027. `data/congress-120.json` stores this pending change: Kelly Morrison is expected to succeed Amy Klobuchar in the Senate, and Morrison leaves Minnesota House district 3. Refresh applies that entry on or after January 4 and does not invent a successor for the House seat. To apply it by hand, move Kelly Morrison (`M001234`) to the Senate, remove Amy Klobuchar (`K000367`) from the 120th roster, and leave MN-3 vacant until a successor is named. Do not guess other January vacancies, including Tennessee if Marsha Blackburn resigns.

See Methodology on the page for the 119th archive, the 120th view, coverage limits, [X Community Notes data](https://communitynotes.x.com/guide/en/under-the-hood/download-data) and [Birdwatch author attribution](https://github.com/travisbrown/birdwatch). Rankings count distinct noted posts. Bernie Sanders and Angus King are grouped with the [Democratic caucus](https://www.dailypress.senate.gov/on-the-floor/senate-facts/) as D*. The embedded data and CSV exports keep their independent affiliation.

The only X credential is the repository Actions secret `X_BEARER_TOKEN`. Never put it in source, an issue or a command line. The one-time mapping starts with 395 matched IDs from [congress-legislators](https://github.com/unitedstates/congress-legislators), excludes three inactive handles and requests at most 573 additional profiles. The job reserves the mapping and up to 500 post IDs per UTC day in `scripts/budget.json` before paid calls, in batches of 100. A later run on the same UTC day may use any unused remainder of that 500. Do not remove these reservations or rerun old code to retry failures. If X rejects authentication, scheduled runs continue with public data only. After correcting the secret, manually dispatch Refresh Poli Noted on main to resume the unused allowance. Review other failures manually. Only main-branch scheduled and manual runs in the original repository are enabled. Run offline tests with `python3 -m unittest discover -s scripts`.

Topics use keyword rules on the archived note text. A post may match multiple topics. Other collects unmatched posts. These estimates do not establish the subject or accuracy of the original claim.

## Contribute

Fork this repo, edit a branch, and open a pull request. For data corrections include the post or note URL and an explanation. For interface changes check mobile and desktop, party filters, member details and navigation from topics to posts. Include screenshots when useful.

## License and credits

Original code and documentation are available under the [MIT License](LICENSE). Third-party data, X content and images remain subject to their own terms. Newsreader and DM Sans retain the SIL Open Font License notices embedded in the HTML. Portraits use [United States congressional images](https://github.com/unitedstates/images) and [Congress.gov](https://www.congress.gov/), matched by Bioguide ID.

Project by [@yaeloss](https://x.com/yaeloss).

[yael.ca](https://yael.ca)
