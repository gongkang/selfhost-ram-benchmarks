# Self-Hosted Docker RAM Benchmarks

Measured idle RAM, container counts, and startup timings for self-hosted Docker Compose stacks booted in an isolated sandbox — alongside the exact sanitized `compose/` definitions and standalone verification harness (`scripts/verify_compose.py`) so you can reproduce any number locally.

- **Interactive leaderboard:** [https://vpsfolio.com/benchmarks/](https://vpsfolio.com/benchmarks/)
- **VPS RAM sizing calculator:** [https://vpsfolio.com/calculator/](https://vpsfolio.com/calculator/)
- **Verification methodology:** [https://vpsfolio.com/method/](https://vpsfolio.com/method/)
- **Machine-readable datasets:** [`benchmarks.json`](benchmarks.json) · [`benchmarks.csv`](benchmarks.csv)
- **Snapshot generated:** `2026-12-29T11:21:15+00:00`

## Key Findings

- **Coverage:** **61** verified single-app Compose stacks, **11** verified multi-app & infrastructure stacks, and **24** head-to-head comparisons.
- **Median idle RAM (single-app):** **130.0 MB**
- **Range:** **Silverbullet** (2.2 MB) to **Karakeep** (1001.4 MB).
- **1 GB VPS fit (`<= 350 MB` idle):** **48/61 (78.7%)** fit comfortably on a 1 GB VPS; **11** need a 2 GB VPS (`351–900 MB`); **2** need 4 GB+ (`> 900 MB`).

### Counter-Intuitive Takeaways

- **Over 79% of verified apps fit a 1 GB VPS (`<= 350 MB` idle):** Lightweight Go, Rust, and SQLite stacks regularly idle between 2 MB and 55 MB, leaving enough headroom to co-host 3–5 everyday tools behind one shared Caddy 2 proxy.
- **Shared databases outweigh app language choices:** Once PostgreSQL 16 (~28–35 MB) is in the Compose file, PHP vs Go idle memory gaps shrink to single-digit megabytes (for example FreshRSS 53.5 MB vs Miniflux 43.8 MB — Postgres accounts for ~65% of both).
- **Headless-browser, OCR, and JVM sidecars dominate the heavy tail:** Tools bundling Chromium, Meilisearch, Tesseract, or Java workers regularly cross 650–1,000+ MB idle and require 2 GB–4 GB RAM tiers to avoid OOM kills.
- **100% reproducible locally:** Run `python3 scripts/verify_compose.py compose/<slug>.yml <name>` against any file in `compose/` to verify numbers on your own host.

### Biggest Same-Category Idle RAM Gaps

| Category | Lightest | Heaviest | Ratio | Delta |
| --- | --- | --- | ---: | ---: |
| Productivity | Silverbullet (2.2 MB) | Karakeep (1001.4 MB) | 455.2x | +999.2 MB |
| Finance | Wallos (16.5 MB) | Sure (798.3 MB) | 48.4x | +781.8 MB |
| DevTools | IT-Tools (8.2 MB) | Healthchecks (378.5 MB) | 46.2x | +370.3 MB |
| Media | Navidrome (26.1 MB) | Kavita (361.2 MB) | 13.8x | +335.1 MB |
| Communication | Gotify (9.9 MB) | Listmonk (94.8 MB) | 9.6x | +84.9 MB |
| Analytics | Umami (212.3 MB) | Plausible (780.5 MB) | 3.7x | +568.2 MB |

## Single-App Benchmarks (Sorted by Idle RAM)

| App | Category | Idle RAM | Containers | Startup | VPS Tier | Compose | Guide |
| --- | --- | ---: | ---: | ---: | --- | --- | --- |
| Silverbullet | Productivity | 2.2 MB | 1 | 75.2s | 1 GB VPS | [compose.yml](compose/silverbullet-docker-compose-self-hosting.yml) | [Guide](https://vpsfolio.com/silverbullet-docker-compose-self-hosting/) |
| Vaultwarden | Productivity | 7.1 MB | 1 | 99.3s | 1 GB VPS | [compose.yml](compose/vaultwarden-docker-compose-self-hosting.yml) | [Guide](https://vpsfolio.com/vaultwarden-docker-compose-self-hosting/) |
| IT-Tools | DevTools | 8.2 MB | 1 | 46.6s | 1 GB VPS | [compose.yml](compose/self-host-it-tools-docker.yml) | [Guide](https://vpsfolio.com/self-host-it-tools-docker/) |
| Gotify | Communication | 9.9 MB | 1 | 52.2s | 1 GB VPS | [compose.yml](compose/gotify-docker-self-hosting.yml) | [Guide](https://vpsfolio.com/gotify-docker-self-hosting/) |
| AdGuard Home | DevTools | 10.6 MB | 1 | 191.8s | 1 GB VPS | [compose.yml](compose/self-host-adguard-home-docker.yml) | [Guide](https://vpsfolio.com/self-host-adguard-home-docker/) |
| Gatus | DevTools | 11.4 MB | 1 | 40.7s | 1 GB VPS | [compose.yml](compose/self-host-gatus-docker-health-dashboard.yml) | [Guide](https://vpsfolio.com/self-host-gatus-docker-health-dashboard/) |
| Beszel | DevTools | 16.3 MB | 1 | 45.4s | 1 GB VPS | [compose.yml](compose/self-host-beszel-docker-monitoring.yml) | [Guide](https://vpsfolio.com/self-host-beszel-docker-monitoring/) |
| Wallos | Finance | 16.5 MB | 1 | 55.0s | 1 GB VPS | [compose.yml](compose/self-host-wallos-docker.yml) | [Guide](https://vpsfolio.com/self-host-wallos-docker/) |
| Memos | Productivity | 18.5 MB | 1 | 41.5s | 1 GB VPS | [compose.yml](compose/self-host-memos-docker-compose.yml) | [Guide](https://vpsfolio.com/self-host-memos-docker-compose/) |
| ntfy | Communication | 18.8 MB | 1 | 44.8s | 1 GB VPS | [compose.yml](compose/self-host-ntfy-docker-push-notifications.yml) | [Guide](https://vpsfolio.com/self-host-ntfy-docker-push-notifications/) |
| PrivateBin | Productivity | 19.9 MB | 1 | 54.3s | 1 GB VPS | [compose.yml](compose/privatebin-docker-compose-self-hosting.yml) | [Guide](https://vpsfolio.com/privatebin-docker-compose-self-hosting/) |
| Glance | Productivity | 21.6 MB | 1 | 37.6s | 1 GB VPS | [compose.yml](compose/glance-dashboard-docker-self-hosting.yml) | [Guide](https://vpsfolio.com/glance-dashboard-docker-self-hosting/) |
| Navidrome | Media | 26.1 MB | 1 | 55.8s | 1 GB VPS | [compose.yml](compose/navidrome-docker-self-hosting.yml) | [Guide](https://vpsfolio.com/navidrome-docker-self-hosting/) |
| Sftpgo | DevTools | 28.9 MB | 1 | 647.7s | 1 GB VPS | [compose.yml](compose/self-host-sftpgo-docker.yml) | [Guide](https://vpsfolio.com/self-host-sftpgo-docker/) |
| Radicale | Productivity | 28.9 MB | 1 | 37.8s | 1 GB VPS | [compose.yml](compose/radicale-docker-compose-self-hosting.yml) | [Guide](https://vpsfolio.com/radicale-docker-compose-self-hosting/) |
| Filebrowser | Productivity | 30.6 MB | 2 | 61.3s | 1 GB VPS | [compose.yml](compose/filebrowser-docker-self-host.yml) | [Guide](https://vpsfolio.com/filebrowser-docker-self-host/) |
| PairDrop | Communication | 39.8 MB | 1 | 47.3s | 1 GB VPS | [compose.yml](compose/pairdrop-docker-self-hosting.yml) | [Guide](https://vpsfolio.com/pairdrop-docker-self-hosting/) |
| Miniflux | Productivity | 43.8 MB | 2 | 76.4s | 1 GB VPS | [compose.yml](compose/self-host-miniflux-docker.yml) | [Guide](https://vpsfolio.com/self-host-miniflux-docker/) |
| Flatnotes | Productivity | 48.0 MB | 1 | 119.1s | 1 GB VPS | [compose.yml](compose/flatnotes-docker-compose-self-hosting.yml) | [Guide](https://vpsfolio.com/flatnotes-docker-compose-self-hosting/) |
| FreshRSS | Productivity | 53.5 MB | 2 | 59.5s | 1 GB VPS | [compose.yml](compose/self-host-freshrss-docker-compose.yml) | [Guide](https://vpsfolio.com/self-host-freshrss-docker-compose/) |
| Gogs | DevTools | 64.7 MB | 2 | 212.0s | 1 GB VPS | [compose.yml](compose/self-host-gogs-docker.yml) | [Guide](https://vpsfolio.com/self-host-gogs-docker/) |
| TriliumNext | Productivity | 64.8 MB | 1 | 57.2s | 1 GB VPS | [compose.yml](compose/triliumnext-trilium-docker-compose.yml) | [Guide](https://vpsfolio.com/triliumnext-trilium-docker-compose/) |
| Audiobookshelf | Media | 75.3 MB | 1 | 38.0s | 1 GB VPS | [compose.yml](compose/self-host-audiobookshelf-docker.yml) | [Guide](https://vpsfolio.com/self-host-audiobookshelf-docker/) |
| Vikunja | Productivity | 76.5 MB | 3 | 48.2s | 1 GB VPS | [compose.yml](compose/self-host-vikunja-docker-compose.yml) | [Guide](https://vpsfolio.com/self-host-vikunja-docker-compose/) |
| Hedgedoc | Productivity | 86.0 MB | 2 | 78.2s | 1 GB VPS | [compose.yml](compose/hedgedoc-docker-compose-self-hosting.yml) | [Guide](https://vpsfolio.com/hedgedoc-docker-compose-self-hosting/) |
| Listmonk | Communication | 94.8 MB | 2 | 55.3s | 1 GB VPS | [compose.yml](compose/listmonk-docker-self-hosting.yml) | [Guide](https://vpsfolio.com/listmonk-docker-self-hosting/) |
| Wallabag | Productivity | 95.5 MB | 3 | 149.5s | 1 GB VPS | [compose.yml](compose/wallabag-docker-self-hosting.yml) | [Guide](https://vpsfolio.com/wallabag-docker-self-hosting/) |
| changedetection.io | DevTools | 104.6 MB | 1 | 125.0s | 1 GB VPS | [compose.yml](compose/self-host-changedetection-io-docker.yml) | [Guide](https://vpsfolio.com/self-host-changedetection-io-docker/) |
| Whoogle | Other | 127.1 MB | 1 | 90.3s | 1 GB VPS | [compose.yml](compose/self-host-whoogle-search-docker.yml) | [Guide](https://vpsfolio.com/self-host-whoogle-search-docker/) |
| Wiki.js | Productivity | 128.4 MB | 2 | 92.0s | 1 GB VPS | [compose.yml](compose/wikijs-docker-compose-postgresql.yml) | [Guide](https://vpsfolio.com/wikijs-docker-compose-postgresql/) |
| HyScribe | Other | 130.0 MB | 2 | 62.3s | 1 GB VPS | [compose.yml](compose/hyscribe-docker-self-hosting.yml) | [Guide](https://vpsfolio.com/hyscribe-docker-self-hosting/) |
| Baikal | Productivity | 132.2 MB | 2 | 64.9s | 1 GB VPS | [compose.yml](compose/baikal-docker-compose-self-hosting.yml) | [Guide](https://vpsfolio.com/baikal-docker-compose-self-hosting/) |
| Pi Web | AI | 136.6 MB | 1 | 78.8s | 1 GB VPS | [compose.yml](compose/pi-web-docker-self-hosting.yml) | [Guide](https://vpsfolio.com/pi-web-docker-self-hosting/) |
| SearXNG | Other | 138.6 MB | 2 | 52.2s | 1 GB VPS | [compose.yml](compose/searxng-docker-self-hosting.yml) | [Guide](https://vpsfolio.com/searxng-docker-self-hosting/) |
| Actual Budget | Finance | 148.4 MB | 1 | 60.3s | 1 GB VPS | [compose.yml](compose/self-host-actual-budget-docker.yml) | [Guide](https://vpsfolio.com/self-host-actual-budget-docker/) |
| Calibre-Web | Media | 148.9 MB | 1 | 87.3s | 1 GB VPS | [compose.yml](compose/calibre-web-docker-self-hosting.yml) | [Guide](https://vpsfolio.com/calibre-web-docker-self-hosting/) |
| Linkding | Productivity | 149.4 MB | 1 | 86.2s | 1 GB VPS | [compose.yml](compose/self-host-linkding-docker-bookmarks.yml) | [Guide](https://vpsfolio.com/self-host-linkding-docker-bookmarks/) |
| Homepage | Productivity | 155.9 MB | 1 | 47.5s | 1 GB VPS | [compose.yml](compose/self-host-homepage-dashboard-docker-compose.yml) | [Guide](https://vpsfolio.com/self-host-homepage-dashboard-docker-compose/) |
| Planka | Productivity | 163.7 MB | 2 | 127.8s | 1 GB VPS | [compose.yml](compose/planka-docker-self-hosting-kanban.yml) | [Guide](https://vpsfolio.com/planka-docker-self-hosting-kanban/) |
| Firefly III | Finance | 187.7 MB | 3 | 93.6s | 1 GB VPS | [compose.yml](compose/self-host-firefly-iii-docker-compose.yml) | [Guide](https://vpsfolio.com/self-host-firefly-iii-docker-compose/) |
| Gitea | DevTools | 197.9 MB | 2 | 193.9s | 1 GB VPS | [compose.yml](compose/self-host-gitea-docker-compose.yml) | [Guide](https://vpsfolio.com/self-host-gitea-docker-compose/) |
| Uptime Kuma | DevTools | 206.5 MB | 1 | 43.0s | 1 GB VPS | [compose.yml](compose/self-host-uptime-kuma-docker-vps.yml) | [Guide](https://vpsfolio.com/self-host-uptime-kuma-docker-vps/) |
| Umami | Analytics | 212.3 MB | 2 | 109.7s | 1 GB VPS | [compose.yml](compose/self-host-umami-docker-compose.yml) | [Guide](https://vpsfolio.com/self-host-umami-docker-compose/) |
| Nginx Proxy Manager | DevTools | 246.2 MB | 2 | 152.0s | 1 GB VPS | [compose.yml](compose/self-host-nginx-proxy-manager-docker.yml) | [Guide](https://vpsfolio.com/self-host-nginx-proxy-manager-docker/) |
| Directus | DevTools | 262.3 MB | 3 | 93.8s | 1 GB VPS | [compose.yml](compose/self-host-directus-docker-compose.yml) | [Guide](https://vpsfolio.com/self-host-directus-docker-compose/) |
| AFFiNE | Productivity | 271.7 MB | 4 | 87.5s | 1 GB VPS | [compose.yml](compose/self-host-affine-docker.yml) | [Guide](https://vpsfolio.com/self-host-affine-docker/) |
| Mealie | Productivity | 284.6 MB | 2 | 126.6s | 1 GB VPS | [compose.yml](compose/mealie-docker-self-hosted-recipe-manager.yml) | [Guide](https://vpsfolio.com/mealie-docker-self-hosted-recipe-manager/) |
| Grist Core | Productivity | 304.2 MB | 1 | 101.9s | 1 GB VPS | [compose.yml](compose/grist-docker-compose-self-hosting.yml) | [Guide](https://vpsfolio.com/grist-docker-compose-self-hosting/) |
| Kavita | Media | 361.2 MB | 1 | 70.4s | 2 GB VPS | [compose.yml](compose/self-host-kavita-docker-reading-server.yml) | [Guide](https://vpsfolio.com/self-host-kavita-docker-reading-server/) |
| Docmost | Productivity | 372.7 MB | 3 | 63.7s | 2 GB VPS | [compose.yml](compose/self-host-docmost-docker-compose.yml) | [Guide](https://vpsfolio.com/self-host-docmost-docker-compose/) |
| Healthchecks | DevTools | 378.5 MB | 2 | 87.0s | 2 GB VPS | [compose.yml](compose/self-host-healthchecks-docker.yml) | [Guide](https://vpsfolio.com/self-host-healthchecks-docker/) |
| Linkwarden | Productivity | 550.0 MB | 3 | 189.9s | 2 GB VPS | [compose.yml](compose/self-host-linkwarden-docker-compose.yml) | [Guide](https://vpsfolio.com/self-host-linkwarden-docker-compose/) |
| n8n | Productivity | 638.3 MB | 1 | 37.9s | 2 GB VPS | [compose.yml](compose/self-host-n8n-docker-vps.yml) | [Guide](https://vpsfolio.com/self-host-n8n-docker-vps/) |
| Paperless-ngx | Productivity | 654.2 MB | 3 | 110.8s | 2 GB VPS | [compose.yml](compose/self-host-paperless-ngx-docker.yml) | [Guide](https://vpsfolio.com/self-host-paperless-ngx-docker/) |
| Ghost | Productivity | 683.2 MB | 2 | 147.6s | 2 GB VPS | [compose.yml](compose/self-host-ghost-cms-docker-compose.yml) | [Guide](https://vpsfolio.com/self-host-ghost-cms-docker-compose/) |
| Plausible | Analytics | 780.5 MB | 3 | 72.3s | 2 GB VPS | [compose.yml](compose/self-host-plausible-analytics-docker-compose.yml) | [Guide](https://vpsfolio.com/self-host-plausible-analytics-docker-compose/) |
| Sure | Finance | 798.3 MB | 4 | 77.6s | 2 GB VPS | [compose.yml](compose/self-host-sure-docker-vps.yml) | [Guide](https://vpsfolio.com/self-host-sure-docker-vps/) |
| NocoDB | Productivity | 838.8 MB | 3 | 112.8s | 2 GB VPS | [compose.yml](compose/self-host-nocodb-docker-compose-postgres.yml) | [Guide](https://vpsfolio.com/self-host-nocodb-docker-compose-postgres/) |
| Tandoor Recipes | Productivity | 885.6 MB | 2 | 104.9s | 2 GB VPS | [compose.yml](compose/tandoor-recipes-docker-compose.yml) | [Guide](https://vpsfolio.com/tandoor-recipes-docker-compose/) |
| Stirling-PDF | Productivity | 989.5 MB | 1 | 238.1s | 4 GB+ VPS | [compose.yml](compose/stirling-pdf-docker-self-hosting.yml) | [Guide](https://vpsfolio.com/stirling-pdf-docker-self-hosting/) |
| Karakeep | Productivity | 1001.4 MB | 3 | 169.2s | 4 GB+ VPS | [compose.yml](compose/self-host-karakeep-docker.yml) | [Guide](https://vpsfolio.com/self-host-karakeep-docker/) |

## Verified Multi-App & Infrastructure Stacks

| Stack | Kind | Idle RAM | Containers | Startup | VPS Tier | Compose | Guide |
| --- | --- | ---: | ---: | ---: | --- | --- | --- |
| Automated Docker Compose Backups with Restic: Verified Snapshot and Restore | infra | 24.9 MB | 3 | 49.9s | 1 GB VPS | [compose.yml](compose/docker-compose-automated-restic-backup-restore.yml) | [Guide](https://vpsfolio.com/stacks/docker-compose-automated-restic-backup-restore/) |
| Homelab Essentials: Vaultwarden, Gotify & Gatus on a 1 GB VPS with Caddy | stack | 39.5 MB | 4 | 116.7s | 1 GB VPS | [compose.yml](compose/homelab-essentials-1gb-vps-caddy.yml) | [Guide](https://vpsfolio.com/stacks/homelab-essentials-1gb-vps-caddy/) |
| Docker Compose Healthchecks & depends_on | infra | 42.2 MB | 4 | 77.5s | 1 GB VPS | [compose.yml](compose/docker-compose-healthcheck-depends-on-startup-order.yml) | [Guide](https://vpsfolio.com/stacks/docker-compose-healthcheck-depends-on-startup-order/) |
| 1 GB VPS Monitoring & Alerting Stack Behind Caddy 2 | stack | 61.8 MB | 4 | 51.5s | 1 GB VPS | [compose.yml](compose/1gb-vps-monitoring-alerting-stack-beszel-gatus-ntfy.yml) | [Guide](https://vpsfolio.com/stacks/1gb-vps-monitoring-alerting-stack-beszel-gatus-ntfy/) |
| Shared Caddy 2 Reverse Proxy for Multiple Self-Hosted Docker Apps | infra | 79.6 MB | 3 | 102.6s | 1 GB VPS | [compose.yml](compose/shared-caddy-reverse-proxy-multiple-docker-apps.yml) | [Guide](https://vpsfolio.com/stacks/shared-caddy-reverse-proxy-multiple-docker-apps/) |
| 1 GB VPS Privacy Stack: Caddy 2, Vaultwarden, Memos, and Actual Budget | stack | 173.9 MB | 4 | 99.9s | 1 GB VPS | [compose.yml](compose/1gb-vps-privacy-stack-caddy-vaultwarden-memos-actual.yml) | [Guide](https://vpsfolio.com/stacks/1gb-vps-privacy-stack-caddy-vaultwarden-memos-actual/) |
| 1 GB VPS Reading & Bookmarks Stack | stack | 288.1 MB | 7 | 114.3s | 1 GB VPS | [compose.yml](compose/1gb-vps-reading-bookmarks-stack-freshrss-linkding-wallabag.yml) | [Guide](https://vpsfolio.com/stacks/1gb-vps-reading-bookmarks-stack-freshrss-linkding-wallabag/) |
| Shared PostgreSQL Container vs Per-App Databases in Docker Compose (Measured) | infra | 401.5 MB | 4 | 113.0s | 2 GB VPS | [compose.yml](compose/shared-postgres-container-vs-separate-databases-docker.yml) | [Guide](https://vpsfolio.com/stacks/shared-postgres-container-vs-separate-databases-docker/) |
| 2 GB VPS Finance, Tasks & Notes Stack | stack | 407.6 MB | 8 | 119.2s | 2 GB VPS | [compose.yml](compose/2gb-vps-finance-tasks-notes-stack-firefly-vikunja-trilium.yml) | [Guide](https://vpsfolio.com/stacks/2gb-vps-finance-tasks-notes-stack-firefly-vikunja-trilium/) |
| 1 GB VPS Indie Dev Stack: Gitea, Uptime Kuma, and Miniflux Behind Caddy 2 | stack | 451.1 MB | 5 | 153.5s | 2 GB VPS | [compose.yml](compose/1gb-vps-indie-dev-stack-caddy-gitea-uptime-kuma-miniflux.yml) | [Guide](https://vpsfolio.com/stacks/1gb-vps-indie-dev-stack-caddy-gitea-uptime-kuma-miniflux/) |
| 2 GB VPS Automation & Utility Hub: n8n, Actual Budget, Uptime Kuma, and Vaultwarden | stack | 678.3 MB | 5 | 100.6s | 2 GB VPS | [compose.yml](compose/2gb-vps-automation-hub-caddy-n8n-actual-uptime-kuma-vaultwarden.yml) | [Guide](https://vpsfolio.com/stacks/2gb-vps-automation-hub-caddy-n8n-actual-uptime-kuma-vaultwarden/) |

## Published Head-to-Head Comparisons

- [Actual Budget vs Sure: Measured RAM, Stack Complexity, and VPS Cost](https://vpsfolio.com/compare/actual-budget-vs-sure/)
- [AFFiNE vs Docmost: Measured RAM (271.7 vs 372.7 MB) & Docker Ops](https://vpsfolio.com/compare/affine-vs-docmost/)
- [FreshRSS vs Miniflux: Measured RAM (53.5 vs 43.8 MB) & Docker Ops](https://vpsfolio.com/compare/freshrss-vs-miniflux/)
- [Homepage vs Glance: Measured RAM (155.9 vs 21.6 MB) & Docker Ops](https://vpsfolio.com/compare/homepage-vs-glance/)
- [Linkwarden vs Wallabag: Measured RAM (550 vs 96 MB) & Docker Ops](https://vpsfolio.com/compare/linkwarden-vs-wallabag/)
- [Mealie vs Tandoor Recipes: Measured RAM (285 vs 886 MB) & Docker Ops](https://vpsfolio.com/compare/mealie-vs-tandoor-recipes/)
- [SearXNG vs Whoogle: Measured RAM (138.6 vs 127.1 MB) & Docker Ops](https://vpsfolio.com/compare/searxng-vs-whoogle/)
- [Wiki.js vs Docmost: Measured RAM (128.4 vs 372.7 MB) & Docker Ops](https://vpsfolio.com/compare/wikijs-vs-docmost/)
- [NocoDB vs Directus: Measured RAM (838.8 vs 262.3 MB) & Docker Ops](https://vpsfolio.com/compare/nocodb-vs-directus/)
- [Memos vs Vikunja: Measured RAM (18.5 vs 76.5 MB) & Docker Ops](https://vpsfolio.com/compare/memos-vs-vikunja/)
- [ntfy vs Gotify: Measured RAM (18.8 vs 9.9 MB)](https://vpsfolio.com/compare/ntfy-vs-gotify/)
- [Actual Budget vs Firefly III: Measured RAM (148.4 vs 187.7 MB)](https://vpsfolio.com/compare/actual-budget-vs-firefly-iii/)
- [Uptime Kuma vs Gatus: Measured RAM (206.5 vs 11.4 MB)](https://vpsfolio.com/compare/uptime-kuma-vs-gatus/)
- [Uptime Kuma vs Beszel: Measured RAM (206.5 vs 16.3 MB)](https://vpsfolio.com/compare/uptime-kuma-vs-beszel/)
- [Vikunja vs Planka: Measured RAM (76.5 vs 163.7 MB)](https://vpsfolio.com/compare/vikunja-vs-planka/)
- [Karakeep vs Linkwarden: Measured RAM (1001.4 vs 550.0 MB)](https://vpsfolio.com/compare/karakeep-vs-linkwarden/)
- [Linkding vs Linkwarden: Measured RAM (149 vs 550 MB)](https://vpsfolio.com/compare/linkding-vs-linkwarden/)
- [Linkding vs Karakeep: Measured RAM (149.4 vs 1001.4 MB)](https://vpsfolio.com/compare/linkding-vs-karakeep/)
- [Karakeep vs Wallabag: Measured RAM (1001.4 vs 95.5 MB)](https://vpsfolio.com/compare/karakeep-vs-wallabag/)
- [Memos vs TriliumNext: Measured RAM (18.5 vs 64.8 MB)](https://vpsfolio.com/compare/memos-vs-triliumnext/)
- [AFFiNE vs Wiki.js: Measured RAM (271.7 vs 128.4 MB)](https://vpsfolio.com/compare/affine-vs-wikijs/)
- [Paperless-ngx vs Stirling-PDF: Measured RAM (654.2 vs 989.5 MB)](https://vpsfolio.com/compare/paperless-ngx-vs-stirling-pdf/)
- [Navidrome vs Audiobookshelf: Measured RAM (26.1 vs 75.3 MB)](https://vpsfolio.com/compare/navidrome-vs-audiobookshelf/)
- [Sure vs Firefly III: Measured RAM (798.3 vs 187.7 MB)](https://vpsfolio.com/compare/sure-vs-firefly-iii/)

## Quickstart: Reproduce Locally

Requires Docker Engine (with Compose v2) and Python 3.9+ (`scripts/verify_compose.py` uses the Python standard library only and tears down containers and volumes automatically when finished):

```bash
git clone https://github.com/gongkang/selfhost-ram-benchmarks.git
cd selfhost-ram-benchmarks
python3 scripts/verify_compose.py compose/silverbullet-docker-compose-self-hosting.yml silverbullet --report report.json
```

## Methodology & Limitations

- **Idle RAM sampling:** After all containers reach `running`/`healthy` and published HTTP ports respond, `scripts/verify_compose.py` samples `docker stats` every 5 seconds over a 30-second idle window. Reported RAM is the sum of each container's peak resident memory across the stack with no active user traffic, indexing jobs, or background crawlers.
- **Single-host `x86_64` caveat:** Measurements come from a single Linux `x86_64` Docker host. Expect noticeable variance on ARM64, different kernel/cgroup configurations, newer upstream image tags, or real multi-user load.
- **Startup timing:** `startup_s` measures end-to-end sandbox elapsed time (container boot, healthcheck wait, HTTP readiness probes, and the 30-second sampling window) and depends on whether images were already cached locally.
- **Editorial & AI transparency:** Every benchmark measurement in `benchmarks.json`, `benchmarks.csv`, and this repository is 100% real sandbox output captured by `scripts/verify_compose.py`. The companion prose deployment guides on [VPSFolio](https://vpsfolio.com/) are AI-assisted drafts grounded strictly in official upstream documentation and verified sandbox results, with automated verification gating publication.

## License

Released under the [MIT License](LICENSE).
