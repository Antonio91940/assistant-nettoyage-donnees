"""Interface web de l'assistant de nettoyage. Lancement : python -m streamlit run app.py"""
import hashlib, io, json, tempfile
from pathlib import Path

import pandas as pd
import streamlit as st

from assistant_nettoyage import Nettoyeur, lire


class NettoyeurWeb(Nettoyeur):
    """Les questions du terminal deviennent des cases à cocher."""
    def __init__(self, *args, accords, cache, **kwargs):
        super().__init__(*args, **kwargs)
        self.accords, self.cache, self.questions = accords, cache, []

    def confirmer(self, question):
        self.questions.append(question)
        return question in self.accords

    def demander_claude(self, col, valeurs, vocabulaire):
        # évite un second appel payant lorsqu'on applique les validations
        cle = json.dumps([col, valeurs, vocabulaire], ensure_ascii=False)
        if cle not in self.cache:
            self.cache[cle] = super().demander_claude(col, valeurs, vocabulaire)
        return self.cache[cle]


def charger(fichier):
    with tempfile.TemporaryDirectory() as dossier:
        chemin = Path(dossier) / ("donnees" + Path(fichier.name).suffix.lower())
        chemin.write_bytes(fichier.getvalue())
        return lire(chemin)


st.set_page_config(page_title="Assistant de nettoyage de données", page_icon="🧹", layout="wide")
st.title("🧹 Assistant de nettoyage de données")
st.caption("Valeurs manquantes, doublons, formats, orthographe et valeurs aberrantes.")
st.warning("Démo publique : ne déposez pas de données personnelles ou sensibles.")

with st.sidebar:
    st.header("Correction par l'IA")
    ia = st.toggle("Corriger l'orthographe avec Claude")
    api_key = st.text_input("Clé API Anthropic", type="password") if ia else ""
    if ia:
        st.info("Les valeurs distinctes des colonnes catégorielles sont envoyées à l'API.")

fichier = st.file_uploader("Déposez un fichier CSV ou Excel", type=["csv", "tsv", "xlsx", "xls"])
if not fichier:
    st.stop()
try:
    df = charger(fichier)
except (Exception, SystemExit) as e:
    st.error(f"Lecture impossible : {e}")
    st.stop()

st.subheader("Aperçu")
st.write(f"{len(df)} lignes, {df.shape[1]} colonnes")
st.dataframe(df.head(50), hide_index=True)

config = {}
with st.expander("Réglages (facultatifs)"):
    colonnes = list(df.columns)
    config["cle_unique"] = st.multiselect("Clé d'unicité", colonnes)
    config["colonnes_protegees"] = st.multiselect("Colonnes à ne pas modifier", colonnes)
    config["ne_pas_imputer"] = st.multiselect("Colonnes à ne pas compléter", colonnes)
    dates = st.selectbox("Ordre des dates", ["Détection automatique", "Jour/mois", "Mois/jour"])
    if dates != "Détection automatique":
        config["jour_en_premier"] = dates == "Jour/mois"
    st.write("Bornes autorisées (remplir le minimum et le maximum)")
    bornes = st.data_editor(
        pd.DataFrame({"colonne": colonnes, "min": [None] * len(colonnes), "max": [None] * len(colonnes)}),
        column_config={"min": st.column_config.NumberColumn(), "max": st.column_config.NumberColumn()},
        disabled=["colonne"], hide_index=True, key=f"bornes-{fichier.file_id}")
    config["bornes"] = {r["colonne"]: [float(r["min"]), float(r["max"])]
                        for _, r in bornes.iterrows() if pd.notna(r["min"]) and pd.notna(r["max"])}
    vocabulaire = st.text_area("Orthographes de référence", placeholder="ville: Paris, Lyon, Marseille")
    config["vocabulaire"] = {
        c.strip(): [v.strip() for v in valeurs.split(",") if v.strip()]
        for c, sep, valeurs in (ligne.partition(":") for ligne in vocabulaire.splitlines()) if sep}

# tout changement de fichier ou de réglage invalide le résultat précédent
signature = hashlib.sha256(fichier.getvalue() + json.dumps([config, ia]).encode()).hexdigest()
if st.session_state.get("signature") != signature:
    st.session_state.update(signature=signature, resultat=None, accords=set(), cache={})


def nettoyer():
    client = None
    if ia:
        import anthropic
        client = anthropic.Anthropic(api_key=api_key)
    st.session_state.resultat = NettoyeurWeb(
        df.copy(), config, True, client,
        accords=st.session_state.accords, cache=st.session_state.cache).executer()


if st.button("Nettoyer les données", type="primary"):
    if ia and not api_key:
        st.error("Saisissez une clé API ou désactivez la correction par l'IA.")
    else:
        with st.spinner("Nettoyage en cours…"):
            nettoyer()

n = st.session_state.resultat
if n is None:
    st.stop()

if n.questions:
    st.subheader("À valider")
    with st.form("validation"):
        choix = {q: st.checkbox(q, value=q in st.session_state.accords, key=f"{signature}{q}")
                 for q in dict.fromkeys(n.questions)}
        if st.form_submit_button("Appliquer mes choix"):
            st.session_state.accords = {q for q, coche in choix.items() if coche}
            nettoyer()
            st.rerun()

st.subheader("Résultat")
a, b, c = st.columns(3)
a.metric("Lignes conservées", len(n.df), len(n.df) - n.initial[0])
b.metric("Corrections", len(n.journal))
c.metric("Signalements", sum(s["signalees"] for s in n.stats.values()))

propre = n.df.copy()
propre["drapeau_qualite"] = ["; ".join(sorted(n.drapeaux[i])) for i in propre.index]
journal = pd.DataFrame(n.journal, columns=["ligne", "colonne", "avant", "apres", "regle", "confiance"]).astype(str)

t1, t2, t3 = st.tabs(["Données nettoyées", "Journal", "Rapport"])
t1.dataframe(propre, hide_index=True)
t2.dataframe(journal, hide_index=True)
t3.markdown(n.rapport())

excel = io.BytesIO()
propre.to_excel(excel, index=False)
x, y, z, w = st.columns(4)
x.download_button("Données (CSV)", propre.to_csv(index=False).encode("utf-8-sig"), "donnees_nettoyees.csv")
y.download_button("Données (Excel)", excel.getvalue(), "donnees_nettoyees.xlsx")
z.download_button("Journal (CSV)", journal.to_csv(index=False).encode("utf-8-sig"), "journal.csv")
w.download_button("Rapport (Markdown)", n.rapport().encode("utf-8"), "rapport.md")
