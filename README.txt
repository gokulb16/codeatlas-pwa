CODEATLAS — HOURLY PWA
=====================

INSTALL THE LIVE APP
Open https://gokulb16.github.io/codeatlas-pwa/ in Microsoft Edge or Chrome.
Select Install app in the browser menu, address bar or the app.
The live app downloads the hourly public catalog and works offline after
the cache is ready. No ChatGPT, account, or subscription is required.
Internet is necessary to receive new catalog data.

The GitHub Actions workflow checks freshness every ten minutes and refreshes
roughly hourly with a 45-minute due threshold. It collects public metadata for Codeforces,
CSES and GitHub, and community discovery for LeetCode, CodeChef, HackerRank,
GeeksforGeeks and LinkedIn interview resources via the GitHub API. The latter
five are NOT direct or complete provider catalogs. No target-site crawling.
GitHub may delay scheduled runs; failures keep the previous good catalog.

OPTIONAL LOCAL OFFLINE APP
Extract the whole ZIP to a permanent folder. Double click START-CodeAtlas.cmd
on Windows (Python 3 must be installed) or run python3 start.py --open on
macOS/Linux. Visit http://127.0.0.1:8765/ in Chrome or Edge and install.
The local copy does NOT auto-sync the hosted hourly data. Use the hosted app
for automatic updates. Your older local app progress can be transferred via
Platform profiles > Export backup, then Restore backup in the hosted app.

The 198 bundled problem/resource links, 28 original offline practice
exercises, saved items and local progress are kept. Local AI requires an
installed Ollama model. The local launcher securely forwards only the local
model chat/tags endpoints. No ChatGPT subscription is necessary. Do not
disable Windows Smart App Control or expose Ollama publicly.

See README.md for technical setup and tests.
