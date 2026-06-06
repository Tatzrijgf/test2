# 💼 ComptaSoft Desktop

> Application de comptabilité et gestion budgétaire, conçue comme une application de bureau multi-plateforme (Windows / macOS / Linux) grâce à la combinaison **Electron** + **Python Flask**.

---

## 📋 Table des matières

- [Présentation](#-présentation)
- [Fonctionnalités](#-fonctionnalités)
- [Architecture technique](#-architecture-technique)
- [Prérequis](#-prérequis)
- [Installation](#-installation)
- [Lancement de l'application](#-lancement-de-lapplication)
- [Comptes par défaut](#-comptes-par-défaut)
- [Structure du projet](#-structure-du-projet)
- [Modules & Pages](#-modules--pages)
- [Exportations & Rapports](#-exportations--rapports)
- [Gestion des données](#-gestion-des-données)

---

## 🎯 Présentation

**ComptaSoft** est une application desktop de gestion financière et budgétaire. Elle permet de suivre en temps réel les recettes, les dépenses, les clients et les fournisseurs, tout en générant des rapports professionnels en PDF. L'interface, basée sur Tailwind CSS avec mode sombre, est servie localement par un backend Flask et affichée dans une fenêtre Electron.

---

## ✨ Fonctionnalités

### 📊 Tableau de bord
- Vue synthétique des **revenus**, **dépenses** et **solde du mois**
- Graphique à barres **Revenus vs Dépenses** (Chart.js)
- Graphique circulaire de **répartition des dépenses par catégorie**
- **Journal d'activités** horodaté (actions récentes)
- **Alerte visuelle** lorsque le budget mensuel dépasse 500 000 FCFA
- Génération des **charges fixes récurrentes** (loyers, abonnements) en un clic

### 💰 Recettes
- Enregistrement de revenus : ventes, subventions, prestations
- Calcul automatique de la **TVA** (0%, 5,5%, 10%, 20%)
- Recherche et filtrage par description et catégorie
- Suppression réservée aux administrateurs
- Export CSV de toutes les recettes

### 💸 Dépenses
- Enregistrement de dépenses avec lien au **fournisseur**
- Support des **charges fixes récurrentes** (mensuelle / hebdomadaire)
- **Scanner OCR de reçus papier** via Tesseract.js — extraction automatique du montant
- Calcul automatique de la TVA
- Recherche et filtrage par description et catégorie

### 👥 Clients
- Annuaire complet des clients (nom, email, téléphone, adresse)
- Ajout, consultation et suppression de fiches clients

### 🚛 Fournisseurs
- Répertoire des fournisseurs liés aux dépenses
- Ajout et consultation des fiches fournisseurs

### 📄 Rapports & Bilan
- Génération d'un **rapport PDF complet** :
  - Résumé mensuel (recettes, dépenses, solde, TVA)
  - Bilan N-12 mois (tableau comparatif)
  - Journal comptable détaillé
- Export CSV de toutes les données (recettes + dépenses)

### ⚙️ Paramètres & Accessibilité
- **Sélection de devise** : FCFA, EUR, USD (persistée en session)
- **Mode sombre / clair** avec bascule manuelle et détection automatique du système
- **Sauvegarde** de la base de données SQLite en un clic (téléchargement du fichier `.db`)
- **Restauration** de la base depuis un fichier de sauvegarde

---

## 🏗️ Architecture technique

```
Electron (main.js)
    │
    ├── Lance le processus Python (venv\Scripts\python ai_studio_code.py)
    │
    └── Charge http://127.0.0.1:5000 dans la fenêtre BrowserWindow
              │
              └── Flask (Python)
                      ├── Sert les templates HTML (Jinja2 + Tailwind CSS)
                      ├── Gère la logique métier & les routes HTTP
                      └── Persiste les données dans SQLite (via SQLAlchemy)
```

| Couche | Technologie |
|---|---|
| Interface Desktop | **Electron 28** |
| Backend Web | **Python Flask** |
| Templates HTML | **Jinja2** + **Tailwind CSS** (CDN) |
| Base de données | **SQLite** via **Flask-SQLAlchemy** |
| Graphiques | **Chart.js** |
| OCR | **Tesseract.js 5** |
| Génération PDF | **ReportLab** |
| Icônes | **Bootstrap Icons** |

---

## 🔧 Prérequis

- **Python 3.10+**
- **Node.js 18+** et **npm**
- **pip** (gestionnaire de paquets Python)

---

## 🚀 Installation

### 1. Cloner le dépôt

```bash
git clone https://github.com/votre-utilisateur/comptasoft-desktop.git
cd comptasoft-desktop
```

### 2. Créer et activer l'environnement virtuel Python

```bash
# Windows
python -m venv venv
venv\Scripts\activate

# macOS / Linux
python3 -m venv venv
source venv/bin/activate
```

### 3. Installer les dépendances Python

```bash
pip install flask flask-sqlalchemy werkzeug reportlab
```

### 4. Installer les dépendances Node.js (Electron)

```bash
npm install
```

---

## ▶️ Lancement de l'application

### Mode Desktop (Electron)

```bash
npm start
```

> Electron lance automatiquement le serveur Flask en arrière-plan puis ouvre la fenêtre de l'application après 2 secondes.

### Mode Serveur uniquement (développement)

```bash
# Activer l'environnement virtuel au préalable
python ai_studio_code.py
```

L'application sera disponible dans votre navigateur à l'adresse : **http://127.0.0.1:5000**

---

## 🔑 Comptes par défaut

La base de données est automatiquement initialisée avec deux comptes lors du premier lancement :

| Rôle | Identifiant | Mot de passe |
|---|---|---|
| **Administrateur** | `admin` | `admin123` |
| **Comptable** | `comptable` | `compta123` |

> ⚠️ **Important** : Changez ces mots de passe en production. La clé secrète Flask dans `ai_studio_code.py` doit également être remplacée par une valeur sécurisée.

### Différences de rôles

| Fonctionnalité | Comptable | Administrateur |
|---|---|---|
| Voir tableau de bord | ✅ | ✅ |
| Ajouter recettes / dépenses | ✅ | ✅ |
| Supprimer des entrées | ❌ | ✅ |
| Restaurer la base de données | ❌ | ✅ |
| Sauvegarder la base | ✅ | ✅ |

---

## 📁 Structure du projet

```
comptasoft-desktop/
│
├── ai_studio_code.py       # Backend Flask principal (routes, modèles, PDF)
├── main.js                 # Point d'entrée Electron
├── preload.js              # Preload script Electron (sécurité contextIsolation)
├── package.json            # Configuration Node.js / Electron
│
├── templates/              # Templates HTML générés (Jinja2 + Tailwind)
│   ├── layout.html         # Layout principal (sidebar, thème, devise)
│   ├── login.html          # Page de connexion
│   ├── dashboard.html      # Tableau de bord avec graphiques
│   ├── recettes.html       # Gestion des recettes
│   ├── depenses.html       # Gestion des dépenses + OCR
│   ├── clients.html        # Répertoire clients
│   ├── fournisseurs.html   # Répertoire fournisseurs
│   └── rapports.html       # Rapports & bilan PDF/CSV
│
├── comptabilite.db         # Base de données SQLite (non versionnée)
├── .gitignore
└── README.md
```

---

## 📑 Modules & Pages

| Route | Page | Description |
|---|---|---|
| `/` ou `/login` | Connexion | Authentification par nom d'utilisateur et mot de passe |
| `/dashboard` | Tableau de bord | KPIs, graphiques, journal d'activités |
| `/recettes` | Recettes | Liste, ajout, suppression, export CSV |
| `/depenses` | Dépenses | Liste, ajout OCR, charges récurrentes, export CSV |
| `/clients` | Clients | Annuaire clients |
| `/fournisseurs` | Fournisseurs | Annuaire fournisseurs |
| `/rapports` | Rapports | Export PDF et CSV consolidé |
| `/backup` | — | Téléchargement de la BDD |
| `/restore` | — | Restauration de la BDD (Admin) |
| `/set-devise/<devise>` | — | Changement de devise (FCFA/EUR/USD) |

---

## 📤 Exportations & Rapports

### Rapport PDF
Le rapport PDF généré par ReportLab contient :
1. **En-tête** : titre, date de génération
2. **Résumé du mois en cours** : total recettes, total dépenses, solde, TVA collectée
3. **Bilan annuel** : tableau des 12 derniers mois (recettes, dépenses, solde)
4. **Journal comptable** : liste chronologique de toutes les opérations

### Export CSV
- Export de toutes les **recettes** (date, description, catégorie, TVA, montant)
- Export de toutes les **dépenses** (date, description, fournisseur, catégorie, TVA, montant)

---

## 🗄️ Gestion des données

### Sauvegarde
Cliquez sur le bouton **"Sauvegarder"** dans la barre latérale. Le fichier `comptabilite_backup.db` sera téléchargé.

### Restauration
Cliquez sur **"Restaurer"** et sélectionnez un fichier `.db` de sauvegarde. *(Réservé aux Administrateurs)*

> Le fichier `comptabilite.db` est exclu du versioning Git (voir `.gitignore`) pour éviter de committer des données sensibles.

---

## 📄 Licence

Ce projet est destiné à un usage académique et éducatif.
