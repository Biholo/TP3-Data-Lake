# TP3 — Pandas : génération, mesure mémoire/temps, agrégations

Simulation clickstream (1 client peut avoir jusqu'à 10 sessions, jusqu'à 3 IP par
client), 100% vectorisé (`numpy`), aucune boucle Python ni `.apply()` ligne à ligne —
seule approche qui tient la charge au-delà de quelques centaines de milliers de lignes.

## Fichiers

```
tp3/
├── Dockerfile
├── requirements.txt
└── generate_and_benchmark.py
```

## Lancer (full Docker)

```bash
cd tp3
docker build -t tp3-pandas .
docker run --rm tp3-pandas --n 1000000     # 1M par défaut
docker run --rm tp3-pandas --n 10000000    # 10M
docker run --rm tp3-pandas --n 20000000    # 20M
```

Ou en local : `pip install -r requirements.txt && python generate_and_benchmark.py --n 1000000`

## 1. Construction du DataFrame

- `id_client` : dérivé du n° de ligne (`arange(n) % n_clients`, `n_clients = n // 10`) →
  chaque client apparaît au plus 10 fois, exactement comme demandé.
- `id_session` : entier aléatoire 1-10 par ligne.
- `ip_adress` : pool de 3 IP générées par client (`shape (n_clients, 3)`), tirage aléatoire
  du slot (0-2) par ligne via indexation *fancy* vectorisée — jamais plus de 3 IP par client.
- `produit_name` : `rng.choice(['A','B','C','D'], size=n)`, stocké en `Categorical`
  (4 valeurs distinctes → gain mémoire massif face à `object`).
- `price` : `rng.uniform(1, 100)` en `float32` (pas besoin de `float64` pour un prix).

## 2. Temps de création et mémoire — mesures réelles (conteneur Docker, `docker run`)

| n lignes | temps création | mémoire (`memory_usage(deep=True)`) |
|---|---|---|
| 1 000 000  | ~2.1 s  | ~32 MB  |
| 10 000 000 | ~32.7 s | ~324 MB |

`ip_adress` domine le budget mémoire (~70%) même en `Categorical`, car son cardinal réel
(`n_clients * 3`) reste grand. Le coût de construction du `Categorical` (factorisation)
explique aussi que le temps de création scale un peu plus vite que linéairement — un vrai
compromis : plus de temps à la création, moins de mémoire et des agrégations plus rapides
ensuite (voir 3c).

## 3. Agrégations + temps mesurés

| Agrégation | Requête | Temps @1M | Temps @10M |
|---|---|---|---|
| 3a. Prix moyen par produit | `groupby('produit_name')['price'].mean()` | ~0.02 s | ~0.23 s |
| 3b. Sessions par client | `groupby('id_client')['id_session'].nunique()` | ~0.06 s | ~1.41 s |
| 3c. IP par session (grain client+session) | `groupby(['id_client','id_session'])['ip_adress'].nunique()` | ~0.21 s | ~4.98 s |

3c est la plus coûteuse : le groupe est défini par une paire de clés (jusqu'à
`n_clients * 10` groupes distincts), et `nunique()` sur une colonne à forte cardinalité
coûte plus cher qu'une simple somme/moyenne (hash-set par groupe, pas juste un accumulateur).

## 4. Et à 10M, 20M, 1 milliard de lignes ?

**10M / 20M lignes : pandas tient largement**, sur un poste de travail standard
(quelques centaines de Mo à ~1 Go de RAM, quelques dizaines de secondes bout en bout,
mesures ci-dessus). Extrapolation 20M (linéaire sur la mémoire, légèrement super-linéaire
sur le temps de construction) : ~650 MB, ~65-70 s de génération, ~10 s pour l'agrégation
3c.

**1 milliard de lignes : pandas single-machine ne tient plus.**
- **Mémoire** : extrapolation linéaire depuis 1M (~32 MB) → **~32 GB** rien que pour le
  DataFrame final, sans compter les tableaux intermédiaires (`octets`, `ip_pool`) qui
  doublent/triplent le pic mémoire pendant la génération. Largement au-delà de la RAM
  d'un poste de travail classique (16-32 Go) → swap, voire OOM kill.
- **Temps** : extrapolation naïve linéaire (~2100 s ≈ 35 min pour la seule création),
  mais en pratique pire que linéaire : pandas est mono-thread, le GC et le redimensionnement
  des tables de hash (`groupby`, `Categorical`) dégradent la scalabilité au-delà de la RAM
  disponible — on peut basculer en heures avec du swap actif.
- **Ce n'est plus un problème pandas, c'est un problème d'architecture** : à cette échelle
  il faut sortir du "tout en mémoire sur une machine" :
  - traitement par **chunks** (lire/agréger par blocs, ex. Parquet + itération, jamais
    charger les 1B lignes d'un coup) ;
  - **Polars** ou **Dask** (parallélisme multi-cœur, lazy evaluation, out-of-core) ;
  - **Spark** pour du distribué multi-machines ;
  - ou tout simplement pousser l'agrégation dans un moteur fait pour ça (base colonne type
    **ClickHouse**, cf. TP1) plutôt que de rapatrier 1B lignes brutes en mémoire Python.
