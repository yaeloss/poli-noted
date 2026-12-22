# Poli Noted

[![Poli Noted — Keeping Congress in Check](./poli-noted.jpg)](https://poli-noted.me-182.workers.dev/)

[Open the tracker](https://poli-noted.me-182.workers.dev/) · [Report an issue](https://github.com/yaeloss/poli-noted/issues)

Explore Community Notes on posts by members of the 119th U.S. Congress. Open `index.html` in a browser. No build step or API key is required. X embeds and congressional portraits require an internet connection.

## Data and updates

The page contains a static December 22, 2026 snapshot in the `congress-data` JSON element. Deploying the page does not refresh the data. The X widget displays posts already selected from the snapshot. No scheduled importer is included.

See Methodology on the page for coverage limits, [X Community Notes data](https://communitynotes.x.com/guide/en/under-the-hood/download-data) and [Birdwatch author attribution](https://github.com/travisbrown/birdwatch). Rankings count distinct noted posts. Bernie Sanders and Angus King are grouped with the [Democratic caucus](https://www.dailypress.senate.gov/on-the-floor/senate-facts/) as D*. The embedded data and CSV exports keep their independent affiliation.

Topics use keyword rules on the archived note text. A post may match multiple topics. Other collects unmatched posts. These estimates do not establish the subject or accuracy of the original claim.

## Contribute

Fork this repo, edit a branch, and open a pull request. For data corrections include the post or note URL and an explanation. For interface changes check mobile and desktop, party filters, member details and navigation from topics to posts. Include screenshots when useful.

## License and credits

Original code and documentation are available under the [MIT License](LICENSE). Third-party data, X content and images remain subject to their own terms. Newsreader and DM Sans retain the SIL Open Font License notices embedded in the HTML. Portraits use [United States congressional images](https://github.com/unitedstates/images) and [Congress.gov](https://www.congress.gov/), matched by Bioguide ID.

Project by [@yaeloss](https://x.com/yaeloss).
