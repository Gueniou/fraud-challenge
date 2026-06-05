"""
Interface Streamlit — À CRÉER PAR VOUS pour le jury.

Le jury lancera :  streamlit run app.py

Règles :
  - Ne modifiez pas l'appel à detect_fraud / load_transactions (contrat technique).
  - Personnalisez render_interface() : clarté, intuitivité, compréhension pour un public non technique.
  - L'interface n'est PAS notée par la CI ; elle sert au jury pour repêcher et comparer les candidats.
"""

from pathlib import Path

import streamlit as st

from fraud_detection import detect_fraud, load_transactions

SAMPLE_CSV = Path(__file__).parent / "data" / "sample_transactions.csv"


def _risk_level(score: float) -> str:
    """Traduit un score numérique en niveau lisible pour un non-technicien."""
    if score >= 0.85:
        return "Élevé"
    if score >= 0.5:
        return "Moyen"
    if score > 0.0:
        return "Faible"
    return "Aucun"


def render_interface(transactions: list[dict], results: list[dict]) -> None:
    """Tableau de bord clair pour expliquer au jury ce qui est suspect et pourquoi."""
    import pandas as pd

    by_id = {t.get("transaction_id"): t for t in transactions}
    rows = []
    for r in results:
        tx = by_id.get(r.get("transaction_id"), {})
        rows.append({
            "Transaction": r.get("transaction_id"),
            "Client": tx.get("user_id"),
            "Montant": tx.get("amount"),
            "Devise": tx.get("currency"),
            "Pays": tx.get("country"),
            "Commerçant": tx.get("merchant"),
            "Date": tx.get("timestamp"),
            "Score": round(float(r.get("fraud_score", 0.0)), 2),
            "Risque": _risk_level(float(r.get("fraud_score", 0.0))),
            "Suspecte": bool(r.get("is_suspicious")),
            "Motif": r.get("reason"),
        })
    df = pd.DataFrame(rows)

    total = len(df)
    alerts = int(df["Suspecte"].sum()) if total else 0
    clients_risque = df.loc[df["Suspecte"], "Client"].nunique() if total else 0
    taux = (alerts / total * 100) if total else 0.0

    # --- Indicateurs clés ---
    st.subheader("Vue d'ensemble")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Transactions analysées", total)
    c2.metric("Alertes détectées", alerts)
    c3.metric("Clients à risque", clients_risque)
    c4.metric("Taux d'alerte", f"{taux:.0f}%")

    if alerts:
        st.error(f"{alerts} transaction(s) suspecte(s) à vérifier en priorité.")
    else:
        st.success("Aucune transaction suspecte détectée sur ce lot.")

    st.divider()

    # --- Répartition des motifs d'alerte ---
    left, right = st.columns([1, 1])
    with left:
        st.markdown("**Pourquoi ces transactions sont signalées**")
        motifs = df.loc[df["Suspecte"], "Motif"]
        if len(motifs):
            counts = motifs.apply(_short_reason).value_counts()
            st.bar_chart(counts)
        else:
            st.caption("Rien à expliquer : aucune alerte.")
    with right:
        st.markdown("**Niveau de risque du lot**")
        if total:
            st.bar_chart(df["Risque"].value_counts())

    st.divider()

    # --- Filtres puis tableau coloré ---
    st.subheader("Détail des transactions")
    f1, f2 = st.columns([1, 2])
    only_susp = f1.toggle("Uniquement les suspectes", value=True if alerts else False)
    clients = ["(tous)"] + sorted(c for c in df["Client"].dropna().unique())
    choisi = f2.selectbox("Filtrer par client", clients)

    vue = df.copy()
    if only_susp:
        vue = vue[vue["Suspecte"]]
    if choisi != "(tous)":
        vue = vue[vue["Client"] == choisi]

    def _color(row):
        bg = "background-color: #fdecea" if row["Suspecte"] else "background-color: #eafaf1"
        return [bg] * len(row)

    if len(vue):
        styled = vue.style.apply(_color, axis=1).format({"Montant": "{:.2f}", "Score": "{:.2f}"})
        st.dataframe(styled, use_container_width=True, hide_index=True)
    else:
        st.info("Aucune transaction ne correspond à ce filtre.")

    # --- Explication de la logique de décision ---
    with st.expander("Comment nos règles décident ?"):
        st.markdown(
            "- **Montant nul ou négatif** : opération impossible ou remboursement déguisé.\n"
            "- **Champs obligatoires manquants** : données incomplètes, contrôle impossible.\n"
            "- **Montant très supérieur à l'habitude du client** : écart majeur vs son historique.\n"
            "- **Deux pays différents en trop peu de temps** : voyage physiquement impossible "
            "(vitesse de déplacement irréaliste entre les pays).\n"
            "- **Fréquence de transactions anormale** : rafale d'opérations en quelques secondes.\n\n"
            "Chaque transaction reçoit un **score de 0 à 1**. Une transaction inhabituelle "
            "mais cohérente avec le profil du client n'est **pas** signalée."
        )


def _short_reason(reason: str) -> str:
    """Regroupe les motifs détaillés en grandes familles pour le graphique."""
    if reason.startswith("Champs obligatoires"):
        return "Champs manquants"
    return reason


def main() -> None:
    st.set_page_config(
        page_title="Détection de fraude — Hackathon INTELO2026",
        page_icon="🛡️",
        layout="wide",
    )

    st.title("Détection de fraude financière")
    st.caption("Hackathon INTELO2026 — interface participant · évaluée par le jury")

    with st.sidebar:
        st.header("Charger des données")
        use_sample = st.toggle("Utiliser le fichier d'exemple", value=True)
        transactions: list[dict] = []

        if use_sample:
            transactions = load_transactions(str(SAMPLE_CSV))
            st.success(f"{len(transactions)} transactions (exemple)")
        else:
            uploaded = st.file_uploader("Importer un CSV", type=["csv"])
            if uploaded:
                tmp = Path(".streamlit_upload.csv")
                tmp.write_bytes(uploaded.getvalue())
                transactions = load_transactions(str(tmp))
                tmp.unlink(missing_ok=True)
                st.success(f"{len(transactions)} transactions importées")

        st.divider()
        st.markdown(
            "**Jury :** évaluez l'ergonomie et la clarté de l'écran principal, "
            "pas seulement le score des tests."
        )

    if not transactions:
        st.info("Chargez des transactions (barre latérale) puis lancez l'analyse.")
        return

    if st.button("Analyser", type="primary"):
        try:
            results = detect_fraud(transactions)
        except NotImplementedError:
            st.error("Implémentez d'abord `detect_fraud` dans `fraud_detection.py`.")
            return
        except Exception as exc:
            st.error(f"Erreur : {exc}")
            return

        render_interface(transactions, results)


if __name__ == "__main__":
    main()
