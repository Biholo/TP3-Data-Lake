"""TP3 - Pandas : DataFrame simulé (clickstream), mesure temps/mémoire, agrégations.

Génération 100% vectorisée (numpy) : pas de boucle Python ni de .apply() ligne à ligne,
seule approche viable au-delà de quelques centaines de milliers de lignes.
"""
import argparse
import time

import numpy as np
import pandas as pd


def build_dataframe(n: int, seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)

    # id_client : dérivé du n° de ligne (modulo), plafonne à 10 sessions/client max.
    n_clients = max(1, n // 10)
    id_client = (np.arange(n) % n_clients).astype(np.uint32)

    # id_session : 1 à 10, aléatoire -> un client n'a jamais plus de 10 sessions distinctes.
    id_session = rng.integers(1, 11, size=n).astype(np.uint8)

    # ip_adress : pool de 3 IP par client, réutilisées entre sessions du même client.
    octets = rng.integers(0, 256, size=(n_clients, 3, 4))
    ip_pool = (
        octets[:, :, 0].astype(str) + "." + octets[:, :, 1].astype(str) + "."
        + octets[:, :, 2].astype(str) + "." + octets[:, :, 3].astype(str)
    )  # shape (n_clients, 3)
    ip_slot = rng.integers(0, 3, size=n)
    ip_adress = ip_pool[id_client, ip_slot]

    produit_name = rng.choice(np.array(["A", "B", "C", "D"]), size=n)
    price = rng.uniform(1, 100, size=n).astype(np.float32)

    return pd.DataFrame({
        "id_client": id_client,
        "id_session": id_session,
        "ip_adress": pd.Categorical(ip_adress),   # cardinality bornee (n_clients*3) -> categorical net gain
        "produit_name": pd.Categorical(produit_name),
        "price": price,
    })


def report_memory(df: pd.DataFrame) -> None:
    usage = df.memory_usage(deep=True)
    print("Memory per column:")
    for col, nbytes in usage.items():
        print(f"  {col:15s} {nbytes / 1e6:8.2f} MB")
    print(f"  {'TOTAL':15s} {usage.sum() / 1e6:8.2f} MB")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--n", type=int, default=1_000_000)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    print(f"Generating {args.n:,} rows...")
    t0 = time.perf_counter()
    df = build_dataframe(args.n, args.seed)
    t1 = time.perf_counter()
    print(f"Creation time: {t1 - t0:.3f}s")
    report_memory(df)
    print()
    print(df.head())
    print()

    # 3a. prix moyen par produit
    t0 = time.perf_counter()
    avg_price = df.groupby("produit_name", observed=True)["price"].mean()
    t1 = time.perf_counter()
    print("Average price per product:")
    print(avg_price)
    print(f"Aggregation time 3a: {t1 - t0:.4f}s\n")

    # 3b. nb de sessions distinctes par client
    t0 = time.perf_counter()
    sessions_per_client = df.groupby("id_client", observed=True)["id_session"].nunique()
    t1 = time.perf_counter()
    print("Sessions per client (summary):")
    print(sessions_per_client.describe())
    print(f"Aggregation time 3b: {t1 - t0:.4f}s\n")

    # 3c. nb d'IP distinctes par session (grain = client + n° de session)
    t0 = time.perf_counter()
    ip_per_session = df.groupby(["id_client", "id_session"], observed=True)["ip_adress"].nunique()
    t1 = time.perf_counter()
    print("IP addresses per session (summary):")
    print(ip_per_session.describe())
    print(f"Aggregation time 3c: {t1 - t0:.4f}s\n")


if __name__ == "__main__":
    main()
