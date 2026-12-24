# Poli Noted

[![Poli Noted — Keeping Congress in Check](./poli-noted.jpg)](https://polinoted.com/)

[Open the tracker](https://polinoted.com/) · [Report an issue](https://github.com/yaeloss/poli-noted/issues)

Explore Community Notes on posts by members of the 119th U.S. Congress. Open `index.html` in a browser. No build step or API key is required. X embeds and congressional portraits require an internet connection.

## Data and updates

[Refresh Poli Noted](https://github.com/yaeloss/poli-noted/actions/workflows/refresh.yml) checks for new X archives twice daily at 08:37 and 16:37 UTC. The live page reads `data/latest.json` from the public main branch, caches successful updates and falls back to the embedded December 22, 2026 edition. Opening the HTML directly offline uses the bundled edition. Data updates need no Cloudflare credentials or redeployment.

Featured noted posts live in `data/highlights.json`, are fetched independently of the archive date, and render in a dedicated "Featured noted posts" section above "Latest noted posts". Use `{"highlights":[{"tid":"POST_ID"}]}` to feature a post already in `data/latest.json`. For a post that is not in the official archive yet, include `tid`, `b` or `h`, `d`, and the verified note text `s` (plus optional `nid`, `nd`, and `n`). When the official `latest.json` entry appears, that record replaces the inline fields. An empty list hides the featured section and leaves the newest three noted posts unchanged. Highlight edits need no Cloudflare redeployment.

The importer checks all available ZIP parts and rebuilds public counts from current helpful statuses. It preserves the 119th Congress roster and the historical December 12 proposed-only counts. New candidate posts are prioritized newest first, with optional later matches from the Birdwatch archive. Deleted posts, missing authors, renamed handles and budget limits can cause gaps. The roster requires manual review when membership changes.

The only X credential is the repository Actions secret `X_BEARER_TOKEN`. Never put it in source, an issue or a command line. The one-time mapping starts with 395 matched IDs from [congress-legislators](https://github.com/unitedstates/congress-legislators), excludes three inactive handles and requests at most 573 additional profiles. The job reserves the mapping and up to 500 post IDs per UTC day in `scripts/budget.json` before paid calls, in batches of 100. A later run on the same UTC day may use any unused remainder of that 500. Do not remove these reservations or rerun old code to retry failures. If X rejects authentication, scheduled runs continue with public data only. After correcting the secret, manually dispatch Refresh Poli Noted on main to resume the unused allowance. Review other failures manually. Only main-branch scheduled and manual runs in the original repository are enabled. Run offline tests with `python3 -m unittest discover -s scripts`.

See Methodology on the page for coverage limits, [X Community Notes data](https://communitynotes.x.com/guide/en/under-the-hood/download-data) and [Birdwatch author attribution](https://github.com/travisbrown/birdwatch). Rankings count distinct noted posts. Bernie Sanders and Angus King are grouped with the [Democratic caucus](https://www.dailypress.senate.gov/on-the-floor/senate-facts/) as D*. The embedded data and CSV exports keep their independent affiliation.

Topics use keyword rules on the archived note text. A post may match multiple topics. Other collects unmatched posts. These estimates do not establish the subject or accuracy of the original claim.

## Contribute

Fork this repo, edit a branch, and open a pull request. For data corrections include the post or note URL and an explanation. For interface changes check mobile and desktop, party filters, member details and navigation from topics to posts. Include screenshots when useful.

## License and credits

Original code and documentation are available under the [MIT License](LICENSE). Third-party data, X content and images remain subject to their own terms. Newsreader and DM Sans retain the SIL Open Font License notices embedded in the HTML. Portraits use [United States congressional images](https://github.com/unitedstates/images) and [Congress.gov](https://www.congress.gov/), matched by Bioguide ID.

Project by [@yaeloss](https://x.com/yaeloss).

[yael.ca](https://yael.ca)
