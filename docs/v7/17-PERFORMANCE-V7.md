# Performance V7 mesurée — 2026-11-28

Laboratoire : Chromium (Playwright), cache désactivé, « 3G rapide » (150 ms, 1,6 Mb/s), médiane de 3 chargements, serveur local (WhiteNoise, statiques compressés). Script : scripts/interface-audit/performance_v7.js. Pas de mesure terrain (RUM).

| Page | Format | FCP (ms) | LCP (ms) | CLS | Poids (Ko) | Requêtes |
|---|---|---:|---:|---:|---:|---:|
| / | 390 | 1600 | 1600 | 0.001 | 471 | 17 |
| / | 1440 | 1628 | 1628 | 0.000 | 705 | 18 |
| /boutique/ | 390 | 1420 | 2108 | 0.000 | 475 | 19 |
| /boutique/ | 1440 | 1448 | 2432 | 0.000 | 888 | 21 |
| /produit/parfums-24k/ | 390 | 1344 | 1360 | 0.000 | 261 | 10 |
| /produit/parfums-24k/ | 1440 | 1380 | 1384 | 0.000 | 416 | 14 |
| /coffrets/ | 390 | 1156 | 1308 | 0.000 | 213 | 11 |
| /coffrets/ | 1440 | 1172 | 1320 | 0.000 | 214 | 11 |
| /box/ | 390 | 1156 | 1320 | 0.000 | 214 | 11 |
| /box/ | 1440 | 1188 | 1332 | 0.000 | 214 | 11 |
| /compte/connexion/ | 390 | 1160 | 1160 | 0.000 | 212 | 9 |
| /compte/connexion/ | 1440 | 1168 | 1168 | 0.000 | 212 | 9 |
| /panier/ | 390 | 1156 | 1156 | 0.000 | 211 | 9 |
| /panier/ | 1440 | 1168 | 1168 | 0.000 | 211 | 9 |
