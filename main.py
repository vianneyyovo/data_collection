import streamlit as st
import requests
from bs4 import BeautifulSoup as bs
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import time

# Page streamlit
st.set_page_config(page_title="Dashboard Immobilier - M1 DIT", layout="wide")

st.title("Application de Collecte et d'Analyse de Données Immobilières")
st.write("Projet Master 1 - Data Collection | Dakar Institute of Technology")

# ---------------------------------------------------------
# SIDEBAR : Membres du Groupe & Intégration KoboToolbox
# ---------------------------------------------------------
with st.sidebar:
    st.header("Membres du Groupe")
    st.markdown("""
    - **Don SILAS**
    - **Koffi Vianney YOVO**
    """)

    st.markdown("---")
    st.header("Formulaire Client (KoboToolbox)")
    kobo_iframe_url = "https://ee.kobotoolbox.org/i/T68m1W1n"
    st.components.v1.iframe(kobo_iframe_url, height=500, scrolling=True)

# Les onglets principaux
tab1, tab2, tab3 = st.tabs(["Scraping & Données", "Nettoyage des Données", "Visualisations"])

# Initialisation des états de session pour les datasets (Persistance des données)
if 'df_brute' not in st.session_state:
    st.session_state['df_brute'] = None
if 'df_nettoye' not in st.session_state:
    st.session_state['df_nettoye'] = None

# ---------------------------------------------------------
# TAB 1 : SCRAPING & DONNÉES BRUTES
# ---------------------------------------------------------
with tab1:
    st.header("Collecte de données sur CoinAfrique")

    # Choix du nombre de pages à scraper
    nb_pages_input = st.number_input("Nombre de pages à scraper :", min_value=1, max_value=50, value=2, step=1)

    if st.button("Démarrer le Scraping en 1 clic"):
        brute_data = []
        progress_bar = st.progress(0)

        nb_pages = int(nb_pages_input) if nb_pages_input and int(nb_pages_input) >= 1 else 1
        base_url = "https://sn.coinafrique.com/categorie/immobilier?page={}"

        for page in range(1, nb_pages + 1):
            url = base_url.format(page)
            try:
                response = requests.get(url, timeout=10)
                soup = bs(response.text)

                # Extraction des liens depuis la page principale
                info_all = soup.find_all('div', class_="col s6 m4 l3")
                links = ['https://sn.coinafrique.com' + a.find('a')['href'] for a in info_all if a.find('a')]

                for link in links:
                    try:
                        res_link = requests.get(link, timeout=5)
                        soup_link = bs(res_link.text)

                        prix = soup_link.find('p', class_="price").text.replace(" ", "").replace("CFA", "").strip()
                        description = soup_link.find('h1', class_="title title-ad hide-on-large-and-down").text.strip()

                        info_sup = soup_link.find_all('span', class_="valign-wrapper")

                        localisation = "Dakar"
                        type_bien = "Inconnu"

                        for item in info_sup:
                            texte_item = item.text.strip()
                            if "Sénégal" in texte_item or "Dakar" in texte_item:
                                localisation = texte_item

                            elif item.find('i', class_="g-icon-category") or any(
                                    keyword in texte_item.lower() for keyword in
                                    ["appartement", "maison", "terrain", "studio", "chambre", "bureau"]):
                                type_bien = texte_item

                        info1 = soup_link.find_all('span', class_="qt")
                        nombre_de_pieces = info1[0].text.strip() if len(info1) > 0 else "0"
                        nombre_salle_bain = info1[1].text.strip() if len(info1) > 1 else "0"
                        superficie = info1[2].text.strip() if len(info1) > 2 else "0"

                        # Ajout au dataset global
                        brute_data.append({
                            'Prix': prix,
                            'Description': description,
                            'Localisation': localisation,
                            'Type_de_bien': type_bien,
                            'Nombre_pieces': nombre_de_pieces,
                            'Nombre_salle_de_bain': nombre_salle_bain,
                            'Superficie': superficie,
                            'url': link
                        })

                    except Exception:
                        continue

                avancement = float(page / nb_pages)
                progress_bar.progress(min(avancement, 1.0))
                time.sleep(1)

            except Exception as e:
                st.error(f"Erreur sur la page {page}: {e}")

        if brute_data:
            df_brut = pd.DataFrame(brute_data)
            st.session_state['df_brute'] = df_brut

            #Nettoyage
            df_temp = df_brut.copy()

            # Nettoyage des prix
            df_temp['Prix_Clean'] = df_temp['Prix'].astype(str).str.replace(r'\D+', '', regex=True)
            df_temp['Prix_Clean'] = pd.to_numeric(df_temp['Prix_Clean'], errors='coerce')

            # Nettoyage de la superficie
            df_temp['Superficie_Clean'] = df_temp['Superficie'].astype(str).str.replace(r'\D+', '', regex=True)
            df_temp['Superficie_Clean'] = pd.to_numeric(df_temp['Superficie_Clean'], errors='coerce')

            # Extraction du quartier
            df_temp['Quartier_Clean'] = df_temp['Localisation'].apply(lambda x: str(x).split(',')[0].strip())

            df_temp['Type_de_bien'] = df_temp['Type_de_bien'].apply(lambda x: "Inconnu" if "Sénégal" in str(x) else x)

            # Suppression des lignes sans prix
            df_temp = df_temp.dropna(subset=['Prix_Clean'])

            # Sauvegarde du dataframe nettoyé
            st.session_state['df_nettoye'] = df_temp
            st.rerun()
        else:
            st.warning("Aucune donnée collectée. Vérifie l'état des sélecteurs HTML.")

    if st.session_state['df_brute'] is not None:
        st.markdown("---")
        df = st.session_state['df_brute']
        st.metric(label="Nombre total de biens scrapés (Brut)", value=len(df))
        st.dataframe(df)

        csv = df.to_csv(index=False).encode('utf-8')
        st.download_button(
            label="Télécharger le dataset brut (CSV)",
            data=csv,
            file_name="immobilier_coinafrique_brut.csv",
            mime="text/csv"
        )

# ---------------------------------------------------------
# TAB 2 : NETTOYAGE DES DONNÉES (FILTRÉ)
# ---------------------------------------------------------
with tab2:
    st.header("Étape de Nettoyage & Données Filtrées")

    if st.session_state['df_nettoye'] is not None:
        df_clean = st.session_state['df_nettoye']

        st.subheader("Aperçu des données nettoyées et prêtes pour l'analyse")
        st.write(f"Nombre de lignes après nettoyage : **{len(df_clean)}**")

        # Sélection
        colonnes_a_afficher = [
            'Description',
            'Quartier_Clean',
            'Type_de_bien',
            'Nombre_pieces',
            'Nombre_salle_de_bain',
            'Superficie_Clean',
            'Prix_Clean',
            'url'
        ]

        df_affichage = df_clean[colonnes_a_afficher]

        df_affichage = df_affichage.rename(columns={
            'Quartier_Clean': 'Localisation(Quartier)',
            'Superficie_Clean': 'Superficie (m²)',
            'Prix_Clean': 'Prix (CFA)'
        })

        # Affichage du tableau filtré permanent
        st.dataframe(df_affichage)

        # Bouton de téléchargement du dataset propre
        csv_clean = df_clean.to_csv(index=False).encode('utf-8')
        st.download_button(
            label="Télécharger le dataset nettoyé (CSV)",
            data=csv_clean,
            file_name="immobilier_coinafrique_clean.csv",
            mime="text/csv"
        )
    else:
        st.info("Veuillez d'abord lancer le traitement depuis l'onglet 'Scraping & Données'.")

# ---------------------------------------------------------
# TAB 3 : VISUALISATIONS GRAPHIQUES
# ---------------------------------------------------------
with tab3:
    st.header("Analyses Graphiques des Biens")

    if st.session_state['df_nettoye'] is not None:
        df_clean = st.session_state['df_nettoye']

        col1, col2 = st.columns(2)

        with col1:
            st.subheader("1. Répartition des types de biens")
            fig, ax = plt.subplots(figsize=(6, 4))
            type_counts = df_clean['Type_de_bien'].value_counts()
            sns.barplot(x=type_counts.index, y=type_counts.values, ax=ax, palette="viridis", hue=type_counts.index,
                        legend=False)
            plt.xticks(rotation=45, ha='right')
            ax.set_ylabel("Nombre d'annonces")
            st.pyplot(fig)
            plt.close(fig)

        with col2:
            st.subheader("2. Top des quartiers les plus chers (Moyenne CFA)")

            top_quartiers = df_clean.groupby('Quartier_Clean')['Prix_Clean'].mean().sort_values(ascending=False).head(5)

            fig2, ax2 = plt.subplots(figsize=(6, 4))
            sns.barplot(
                x=top_quartiers.values,
                y=top_quartiers.index,
                ax=ax2,
                palette="Reds_r",
                hue=top_quartiers.index,
                legend=False
            )
            ax2.set_xlabel("Prix Moyen (CFA)")
            ax2.set_ylabel("Localisation(Quartier)")
            st.pyplot(fig2)
            plt.close(fig2)

        st.markdown("---")
        st.subheader("3. Volume d'annonces par Quartier (Top 10)")
        fig3, ax3 = plt.subplots(figsize=(10, 4))

        loc_counts = df_clean['Quartier_Clean'].value_counts().head(10)

        sns.lineplot(x=loc_counts.index, y=loc_counts.values, marker="o", color="blue", ax=ax3)
        plt.xticks(rotation=45, ha='right')
        ax3.set_xlabel("Localisation(Quartiers)")
        ax3.set_ylabel("Nombre d'annonces")
        st.pyplot(fig3)
        plt.close(fig3)

    else:
        st.info("Veuillez lancer le scraping dans le premier onglet pour générer les graphiques d'analyse.")