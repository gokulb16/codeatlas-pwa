# CodeAtlas — installable coding workspace

**Open and install:** https://gokulb16.github.io/codeatlas-pwa/

In Microsoft Edge or Chrome, open the hosted URL and choose **Install app** from the address bar or the app's Install button. It runs in its own window, with no ChatGPT subscription, GitHub sign-in, Python installation or account required for browsing. On iOS, use Safari > Share > Add to Home Screen.

## Automatic catalog updates

The GitHub Actions workflow schedules a refresh at 23 minutes past every UTC hour (53 minutes past the hour in India). It collects public metadata, commits the snapshot, builds a PWA, and publishes it through GitHub Pages. The app checks the public snapshot when opened, regained focus, reconnected, and every five minutes while visible. The last good cached snapshot is available offline.

- **Codeforces**: official public problemset API, problem names, URLs and tags. Easy/Medium/Hard are CodeAtlas's approximate rating bands (≤1200 / 1300–1900 / >1900); missing ratings are Unrated.
- **CSES**: public task index, respecting robots.txt, with section tags and unrated tasks.
- **GitHub**: a bounded public search for algorithm/data-structure repositories (up to 50 results per run), not every repository or coding problem.
- **LeetCode, CodeChef, HackerRank and GeeksforGeeks**: hourly community discovery through the official GitHub repositories API. Finds public repository resources and outbound problem links from permissively licensed README files, using only URLs and URL-derived titles (unrated). Does not fetch the target sites, copy problem statements, or claim a complete or verified catalog.
- **LinkedIn**: hourly discovery of public GitHub repositories about LinkedIn coding interviews. It does not fetch LinkedIn posts, profiles or account data.
- All five are labeled **Community updated**, not direct platform feeds. They retain bundled entries and manual import; discovery is bounded, and individual links are not verified against the target sites.

Source failures retain the last successful snapshot and show stale/unavailable status. No login-required pages, protected problem statements, user solution histories or API keys are copied. GitHub scheduling is best effort and may be delayed or disabled according to its policies. Internet is required for new catalog data and external challenge pages. The bundled 198 links and 28 original exercises remain usable offline after caching.

## Privacy and AI

Saved problems, profile usernames, imported solved links, practice notes and AI chat are stored locally in this browser, never sent to the GitHub updater. Use Platform profiles > Export backup and Restore backup to transfer from the old offline install or between devices.

Local AI is optional. It requires Ollama and a compatible model installed on your own computer. The hosted version can attempt a loopback connection on request, but browser and Ollama origin restrictions may prevent that. Do not weaken browser security or expose Ollama to the network. Use the local launcher in the downloadable package for the supported local Ollama proxy.

For a local/offline copy (Python 3 required), extract a release package, double-click START-CodeAtlas.cmd on Windows or run `python3 start.py --open` and install the local app using Chrome or Edge at http://127.0.0.1:8765/. The local copy does not receive the hosted catalog automatically; use the hosted PWA for scheduled updates. Export/import backups to move progress between origins. The app does not run generated code. Only the public snapshot and application are deployed.

## Developer checks

```sh
python3 scripts/test_refresh.py
node tests/check.mjs
python3 tests/check_server.py
python3 scripts/prepare_pages.py
```

The Pages workflow uses GitHub's built-in token and GitHub-hosted runner. No paid LLM key, additional server, or ongoing ChatGPT session is required. GitHub Pages must be set to GitHub Actions as the source.
