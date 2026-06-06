import os
import csv
from io import StringIO, BytesIO
from datetime import datetime, timedelta
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from flask import Flask, render_template, request, redirect, url_for, flash, session, send_file, make_response
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = 'super_secret_key_compta_l2'

# Configuration SQLite
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DB_PATH = os.path.join(BASE_DIR, 'comptabilite.db')
app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{DB_PATH}'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# =========================================================================
# MODÈLES DE DONNÉES ENRICHIS
# =========================================================================

class Utilisateur(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nom = db.Column(db.String(100), unique=True, nullable=False)
    mot_de_passe = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(50), nullable=False) # 'Administrateur' / 'Comptable'

class Recette(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date, nullable=False, default=datetime.utcnow)
    montant = db.Column(db.Float, nullable=False)
    description = db.Column(db.String(255), nullable=False)
    categorie = db.Column(db.String(100), nullable=False, default="Ventes")
    tva_taux = db.Column(db.Float, nullable=True, default=0.0)
    tva_montant = db.Column(db.Float, nullable=True, default=0.0)

class Depense(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date, nullable=False, default=datetime.utcnow)
    montant = db.Column(db.Float, nullable=False)
    description = db.Column(db.String(255), nullable=False)
    categorie = db.Column(db.String(100), nullable=False, default="Divers")
    fournisseur = db.Column(db.String(100), nullable=True)
    tva_taux = db.Column(db.Float, nullable=True, default=0.0)
    tva_montant = db.Column(db.Float, nullable=True, default=0.0)
    recurrente = db.Column(db.Boolean, default=False)
    recurrence_frequence = db.Column(db.String(50), nullable=True) # 'Hebdomadaire', 'Mensuelle'

class Client(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nom = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(100), nullable=True)
    telephone = db.Column(db.String(20), nullable=True)
    adresse = db.Column(db.String(255), nullable=True)

class Fournisseur(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nom = db.Column(db.String(100), nullable=False)
    telephone = db.Column(db.String(20), nullable=True)
    adresse = db.Column(db.String(255), nullable=True)

class LogActivite(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.DateTime, nullable=False, default=datetime.now)
    action = db.Column(db.String(100), nullable=False)
    details = db.Column(db.String(255), nullable=False)

def log_action(action, details):
    log = LogActivite(action=action, details=details, date=datetime.now())
    db.session.add(log)
    db.session.commit()

# =========================================================================
# FILTRES ET ENTAILLEMENT DE LA DEVISE (Devise Selector)
# =========================================================================

@app.template_filter('format_currency')
def format_currency(value):
    devise = session.get('devise', 'FCFA')
    if devise == 'FCFA':
        return f"{value:,.0f} FCFA"
    elif devise == 'EUR':
        return f"€{value:,.2f}"
    elif devise == 'USD':
        return f"${value:,.2f}"
    return f"{value:,.2f} {devise}"

@app.route('/set-devise/<string:devise>')
def set_devise(devise):
    session['devise'] = devise
    flash(f"Devise modifiée en {devise}.", "success")
    return redirect(request.referrer or url_for('dashboard'))

# =========================================================================
# GÉNÉRATION DES FICHIERS HTML (Tailwind CSS)
# =========================================================================

TEMPLATES_DIR = os.path.join(BASE_DIR, 'templates')
os.makedirs(TEMPLATES_DIR, exist_ok=True)

html_templates = {
    "layout.html": """<!DOCTYPE html>
<html lang="fr" class="light">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>ComptaSoft - L2</title>
    <!-- Tailwind CSS -->
    <script src="https://cdn.tailwindcss.com"></script>
    <script>
        tailwind.config = {
            darkMode: 'class',
            theme: {
                extend: {
                    colors: {
                        darkBg: '#0f172a',
                        darkCard: '#1e293b'
                    }
                }
            }
        }
    </script>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap-icons@1.11.0/font/bootstrap-icons.css" rel="stylesheet">
    <!-- Chart.js & Tesseract.js pour l'OCR -->
    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
    <script src="https://cdn.jsdelivr.net/npm/tesseract.js@5/dist/tesseract.min.js"></script>
    <style>
        @media print {
            .no-print { display: none !important; }
            .print-full { width: 100% !important; margin: 0 !important; padding: 0 !important; }
        }
    </style>
</head>
<body class="bg-slate-50 text-slate-900 dark:bg-slate-950 dark:text-slate-100 min-h-screen flex flex-col transition-colors duration-200">
    <div class="flex flex-col md:flex-row min-h-screen">
        {% if session.get('user_id') %}
        <!-- Sidebar réactive -->
        <aside class="w-full md:w-64 bg-slate-900 text-slate-100 flex flex-col no-print p-4 space-y-4">
            <div class="flex items-center space-x-2 px-2 py-3">
                <i class="bi bi-wallet2 text-blue-500 text-2xl"></i>
                <span class="text-xl font-bold tracking-wider">ComptaSoft</span>
            </div>
            
            <hr class="border-slate-800">
            
            <nav class="flex-1 space-y-1">
                <a href="{{ url_for('dashboard') }}" class="flex items-center space-x-3 px-3 py-2.5 rounded-lg text-slate-300 hover:bg-slate-800 hover:text-white {% if active_page == 'dashboard' %}bg-blue-600 text-white{% endif %}">
                    <i class="bi bi-speedometer2"></i> <span>Tableau de bord</span>
                </a>
                <a href="{{ url_for('recettes') }}" class="flex items-center space-x-3 px-3 py-2.5 rounded-lg text-slate-300 hover:bg-slate-800 hover:text-white {% if active_page == 'recettes' %}bg-blue-600 text-white{% endif %}">
                    <i class="bi bi-graph-up-arrow"></i> <span>Recettes</span>
                </a>
                <a href="{{ url_for('depenses') }}" class="flex items-center space-x-3 px-3 py-2.5 rounded-lg text-slate-300 hover:bg-slate-800 hover:text-white {% if active_page == 'depenses' %}bg-blue-600 text-white{% endif %}">
                    <i class="bi bi-graph-down-arrow"></i> <span>Dépenses</span>
                </a>
                <a href="{{ url_for('clients') }}" class="flex items-center space-x-3 px-3 py-2.5 rounded-lg text-slate-300 hover:bg-slate-800 hover:text-white {% if active_page == 'clients' %}bg-blue-600 text-white{% endif %}">
                    <i class="bi bi-people"></i> <span>Clients</span>
                </a>
                <a href="{{ url_for('fournisseurs') }}" class="flex items-center space-x-3 px-3 py-2.5 rounded-lg text-slate-300 hover:bg-slate-800 hover:text-white {% if active_page == 'fournisseurs' %}bg-blue-600 text-white{% endif %}">
                    <i class="bi bi-truck"></i> <span>Fournisseurs</span>
                </a>
                <a href="{{ url_for('rapports') }}" class="flex items-center space-x-3 px-3 py-2.5 rounded-lg text-slate-300 hover:bg-slate-800 hover:text-white {% if active_page == 'rapports' %}bg-blue-600 text-white{% endif %}">
                    <i class="bi bi-file-earmark-bar-graph"></i> <span>Rapports / Bilan</span>
                </a>
            </nav>

            <hr class="border-slate-800">
            
            <!-- Devise & Thème -->
            <div class="p-2 space-y-3 bg-slate-950 rounded-lg">
                <div class="flex items-center justify-between">
                    <span class="text-xs text-slate-400">Devise :</span>
                    <div class="flex space-x-1 text-xs">
                        <a href="{{ url_for('set_devise', devise='FCFA') }}" class="px-1.5 py-0.5 rounded {% if session.get('devise', 'FCFA') == 'FCFA' %}bg-blue-600{% else %}bg-slate-800{% endif %}">FCFA</a>
                        <a href="{{ url_for('set_devise', devise='EUR') }}" class="px-1.5 py-0.5 rounded {% if session.get('devise') == 'EUR' %}bg-blue-600{% else %}bg-slate-800{% endif %}">EUR</a>
                        <a href="{{ url_for('set_devise', devise='USD') }}" class="px-1.5 py-0.5 rounded {% if session.get('devise') == 'USD' %}bg-blue-600{% else %}bg-slate-800{% endif %}">USD</a>
                    </div>
                </div>
                <div class="flex items-center justify-between">
                    <span class="text-xs text-slate-400">Thème :</span>
                    <button id="themeToggleBtn" onclick="toggleTheme()" class="px-2 py-1 bg-slate-800 hover:bg-slate-700 rounded text-xs">
                        <i class="bi bi-moon-stars"></i> Basculer
                    </button>
                </div>
            </div>

            <div class="p-2 text-xs text-slate-400">
                <p>Session: <span class="text-slate-200">{{ session.get('username') }}</span></p>
                <span class="inline-block mt-1 px-2 py-0.5 bg-slate-800 text-slate-300 rounded">{{ session.get('role') }}</span>
            </div>

            <div class="flex flex-col space-y-2 pt-2">
                <a href="{{ url_for('backup_db') }}" class="text-center bg-teal-600 hover:bg-teal-700 text-white text-xs py-2 rounded-md"><i class="bi bi-download"></i> Sauvegarder</a>
                
                <!-- Formulaire de Restauration (Sauvegarde) -->
                <form action="{{ url_for('restore_db') }}" method="POST" enctype="multipart/form-data" class="no-print d-grid">
                    <input type="file" name="backup_file" id="backup_file" style="display:none;" onchange="this.form.submit()">
                    <button type="button" class="btn btn-sm btn-outline-warning text-white bg-amber-600 hover:bg-amber-700 text-xs py-2 rounded-md" onclick="document.getElementById('backup_file').click()">
                        <i class="bi bi-upload"></i> Restaurer
                    </button>
                </form>

                <a href="{{ url_for('logout') }}" class="text-center bg-red-600 hover:bg-red-700 text-white text-xs py-2 rounded-md"><i class="bi bi-box-arrow-right"></i> Déconnexion</a>
            </div>
        </aside>
        {% endif %}

        <main class="flex-1 p-6 print-full">
            <!-- Alertes -->
            {% with messages = get_flashed_messages(with_categories=true) %}
                {% if messages %}
                    {% for category, msg in messages %}
                        <div class="mb-4 p-4 rounded-lg text-sm {% if category == 'success' %}bg-emerald-100 text-emerald-800 dark:bg-emerald-900/30 dark:text-emerald-400{% else %}bg-rose-100 text-rose-800 dark:bg-rose-900/30 dark:text-rose-400{% endif %}">
                            {{ msg }}
                        </div>
                    {% endfor %}
                {% endif %}
            {% endwith %}

            {% block content %}{% endblock %}
        </main>
    </div>

    <script>
        function toggleTheme() {
            const html = document.documentElement;
            if (html.classList.contains('dark')) {
                html.classList.remove('dark');
                localStorage.setItem('theme', 'light');
            } else {
                html.classList.add('dark');
                localStorage.setItem('theme', 'dark');
            }
        }
        if (localStorage.getItem('theme') === 'dark' || (!('theme' in localStorage) && window.matchMedia('(prefers-color-scheme: dark)').matches)) {
            document.documentElement.classList.add('dark');
        } else {
            document.documentElement.classList.remove('dark');
        }
    </script>
</body>
</html>""",

    "login.html": """{% extends "layout.html" %}
{% block content %}
<div class="flex items-center justify-center min-h-[80vh]">
    <div class="w-full max-w-md bg-white dark:bg-slate-900 p-8 rounded-2xl shadow-xl border border-slate-100 dark:border-slate-800">
        <div class="text-center mb-8">
            <i class="bi bi-wallet2 text-5xl text-blue-600"></i>
            <h2 class="text-3xl font-extrabold mt-3 tracking-tight">ComptaSoft</h2>
            <p class="text-slate-500 dark:text-slate-400 mt-2">Gestion financière & Budgétaire académique</p>
        </div>
        <form method="POST" class="space-y-6">
            <div>
                <label class="block text-sm font-semibold mb-2">Nom d'utilisateur</label>
                <input type="text" name="username" required class="w-full px-4 py-2.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent focus:ring-2 focus:ring-blue-500 outline-none" placeholder="admin ou comptable">
            </div>
            <div>
                <label class="block text-sm font-semibold mb-2">Mot de passe</label>
                <input type="password" name="password" required class="w-full px-4 py-2.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent focus:ring-2 focus:ring-blue-500 outline-none" placeholder="••••••••">
            </div>
            <button type="submit" class="w-full bg-blue-600 hover:bg-blue-700 text-white py-3 rounded-lg font-bold transition">Se connecter</button>
        </form>
    </div>
</div>
{% endblock %}""",

    "dashboard.html": """{% extends "layout.html" %}
{% block content %}
<div class="space-y-6">
    <div class="flex flex-col md:flex-row md:items-center justify-between space-y-2 md:space-y-0">
        <h1 class="text-3xl font-extrabold tracking-tight">Tableau de Bord</h1>
        <div class="flex items-center space-x-3 bg-white dark:bg-slate-900 p-2 rounded-lg border border-slate-200 dark:border-slate-800 no-print">
            <span class="text-sm font-medium">Budget Mensuel Alerte: 500 000 FCFA</span>
        </div>
    </div>

    <!-- Alerte Budget Visuel -->
    {% if tot_depenses > 500000 %}
    <div class="bg-amber-100 dark:bg-amber-950/40 border-l-4 border-amber-500 text-amber-800 dark:text-amber-300 p-4 rounded-r-lg" role="alert">
        <div class="flex items-center space-x-2">
            <i class="bi bi-exclamation-triangle-fill text-xl"></i>
            <span class="font-bold">Alerte de budget dépassé !</span>
        </div>
        <p class="text-sm mt-1">Vos dépenses mensuelles ont dépassé le seuil d'alerte de 500,000 FCFA.</p>
    </div>
    {% endif %}

    <!-- Cartes Résumés -->
    <div class="grid grid-cols-1 md:grid-cols-3 gap-6">
        <div class="bg-white dark:bg-slate-900 p-6 rounded-xl border border-slate-100 dark:border-slate-800 flex items-center justify-between">
            <div>
                <p class="text-sm text-slate-500 dark:text-slate-400 font-medium uppercase">Revenus du Mois</p>
                <h3 class="text-2xl font-bold text-emerald-600 mt-1">{{ tot_recettes|format_currency }}</h3>
            </div>
            <div class="p-3 bg-emerald-50 dark:bg-emerald-950/50 text-emerald-600 rounded-lg">
                <i class="bi bi-arrow-up-right text-2xl"></i>
            </div>
        </div>
        <div class="bg-white dark:bg-slate-900 p-6 rounded-xl border border-slate-100 dark:border-slate-800 flex items-center justify-between">
            <div>
                <p class="text-sm text-slate-500 dark:text-slate-400 font-medium uppercase">Dépenses du Mois</p>
                <h3 class="text-2xl font-bold text-rose-600 mt-1">{{ tot_depenses|format_currency }}</h3>
            </div>
            <div class="p-3 bg-rose-50 dark:bg-rose-950/50 text-rose-600 rounded-lg">
                <i class="bi bi-arrow-down-left text-2xl"></i>
            </div>
        </div>
        <div class="bg-white dark:bg-slate-900 p-6 rounded-xl border border-slate-100 dark:border-slate-800 flex items-center justify-between">
            <div>
                <p class="text-sm text-slate-500 dark:text-slate-400 font-medium uppercase">Solde Actuel (BF3)</p>
                <h3 class="text-2xl font-bold mt-1 {% if solde >= 0 %}text-blue-600{% else %}text-amber-500{% endif %}">{{ solde|format_currency }}</h3>
            </div>
            <div class="p-3 bg-blue-50 dark:bg-blue-950/50 text-blue-600 rounded-lg">
                <i class="bi bi-calculator text-2xl"></i>
            </div>
        </div>
    </div>

    <!-- Graphiques -->
    <div class="grid grid-cols-1 md:grid-cols-3 gap-6">
        <div class="bg-white dark:bg-slate-900 p-6 rounded-xl border border-slate-100 dark:border-slate-800 md:col-span-2">
            <h3 class="text-lg font-semibold mb-4">Revenus vs Dépenses Mensuelles</h3>
            <div class="h-64">
                <canvas id="barChart"></canvas>
            </div>
        </div>
        <div class="bg-white dark:bg-slate-900 p-6 rounded-xl border border-slate-100 dark:border-slate-800">
            <h3 class="text-lg font-semibold mb-4">Dépenses par Catégorie</h3>
            <div class="h-64 flex justify-center items-center">
                <canvas id="pieChart"></canvas>
            </div>
        </div>
    </div>

    <!-- Journal d'Activités & Dépenses Récurrentes -->
    <div class="grid grid-cols-1 md:grid-cols-3 gap-6">
        <div class="bg-white dark:bg-slate-900 p-6 rounded-xl border border-slate-100 dark:border-slate-800 md:col-span-2">
            <h3 class="text-lg font-semibold mb-4"><i class="bi bi-journal-text text-blue-500 mr-2"></i>Journal d'Activités</h3>
            <div class="overflow-y-auto max-h-60 space-y-3">
                {% for log in logs %}
                <div class="flex justify-between items-center text-sm border-b border-slate-100 dark:border-slate-800 pb-2">
                    <div>
                        <span class="font-medium block text-slate-800 dark:text-slate-200">{{ log.action }}</span>
                        <span class="text-xs text-slate-400">{{ log.details }}</span>
                    </div>
                    <span class="text-xs text-slate-400">{{ log.date.strftime('%d/%m/%Y %H:%M') }}</span>
                </div>
                {% else %}
                <p class="text-slate-400 text-sm">Aucune activité enregistrée pour le moment.</p>
                {% endfor %}
            </div>
        </div>
        
        <div class="bg-white dark:bg-slate-900 p-6 rounded-xl border border-slate-100 dark:border-slate-800">
            <h3 class="text-lg font-semibold mb-4"><i class="bi bi-repeat text-indigo-500 mr-2"></i>Charges Fixes / Récurrentes</h3>
            <form action="{{ url_for('run_recurring') }}" method="POST" class="space-y-4">
                <p class="text-xs text-slate-500 dark:text-slate-400">Exécutez la génération de toutes les charges fixes planifiées en attente (loyers, abonnements).</p>
                <button type="submit" class="w-full bg-indigo-600 hover:bg-indigo-700 text-white text-sm py-2.5 rounded-lg font-medium transition">Exécuter les récurrences</button>
            </form>
        </div>
    </div>
</div>

<!-- Scripts pour initialiser les graphiques Chart.js -->
<script>
    document.addEventListener("DOMContentLoaded", function() {
        // Graphique à Barres : Revenus / Dépenses
        const ctxBar = document.getElementById('barChart').getContext('2d');
        new Chart(ctxBar, {
            type: 'bar',
            data: {
                labels: ['Revenus', 'Dépenses'],
                datasets: [{
                    label: 'Montant en FCFA',
                    data: [{{ tot_recettes }}, {{ tot_depenses }}],
                    backgroundColor: ['rgba(16, 185, 129, 0.8)', 'rgba(244, 63, 94, 0.8)'],
                    borderRadius: 8
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: { legend: { display: false } },
                scales: { y: { beginAtZero: true } }
            }
        });

        // Graphique Circulaire : Répartition par Catégorie
        const ctxPie = document.getElementById('pieChart').getContext('2d');
        const labelsArr = [];
        const dataArr = [];
        {% for cat, val in depenses_par_cat.items() %}
            labelsArr.push('{{ cat }}');
            dataArr.push({{ val }});
        {% endfor %}

        new Chart(ctxPie, {
            type: 'doughnut',
            data: {
                labels: labelsArr.length ? labelsArr : ['Aucune dépense'],
                datasets: [{
                    data: dataArr.length ? dataArr : [1],
                    backgroundColor: [
                        '#3b82f6', '#10b981', '#f59e0b', '#ef4444', '#8b5cf6', '#ec4899'
                    ]
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: { legend: { position: 'bottom' } }
            }
        });
    });
</script>
{% endblock %}""",

    "recettes.html": """{% extends "layout.html" %}
{% block content %}
<div class="space-y-6">
    <div class="flex flex-col md:flex-row md:items-center justify-between space-y-4 md:space-y-0">
        <h1 class="text-3xl font-extrabold tracking-tight">Gestion des Recettes</h1>
        <button onclick="openModal('addRecetteModal')" class="bg-emerald-600 hover:bg-emerald-700 text-white px-4 py-2.5 rounded-lg font-semibold flex items-center space-x-2 transition">
            <i class="bi bi-plus-circle"></i> <span>Enregistrer un reçu</span>
        </button>
    </div>

    <!-- Filtres & Recherches -->
    <div class="bg-white dark:bg-slate-900 p-4 rounded-xl border border-slate-200 dark:border-slate-800">
        <form method="GET" class="grid grid-cols-1 md:grid-cols-4 gap-4">
            <div class="md:col-span-2">
                <input type="text" name="search" class="w-full px-3 py-2 border rounded-lg bg-transparent dark:border-slate-700" placeholder="Recherche par description..." value="{{ search_query }}">
            </div>
            <div>
                <select name="categorie" class="w-full px-3 py-2 border rounded-lg bg-transparent dark:border-slate-700 dark:bg-slate-900">
                    <option value="">Toutes catégories</option>
                    <option value="Ventes" {% if cat_filter == 'Ventes' %}selected{% endif %}>Ventes</option>
                    <option value="Subventions" {% if cat_filter == 'Subventions' %}selected{% endif %}>Subventions</option>
                    <option value="Prestations" {% if cat_filter == 'Prestations' %}selected{% endif %}>Prestations</option>
                </select>
            </div>
            <div>
                <button type="submit" class="w-full bg-blue-600 hover:bg-blue-700 text-white py-2 rounded-lg font-medium transition">Rechercher</button>
            </div>
        </form>
    </div>

    <!-- Tableau -->
    <div class="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 overflow-hidden">
        <div class="overflow-x-auto">
            <table class="w-full text-left border-collapse">
                <thead class="bg-slate-50 dark:bg-slate-800/50 text-xs font-semibold uppercase text-slate-500">
                    <tr>
                        <th class="p-4">Date</th>
                        <th class="p-4">Description</th>
                        <th class="p-4">Catégorie</th>
                        <th class="p-4 text-right">TVA (Calculée)</th>
                        <th class="p-4 text-right">Montant TTC</th>
                        <th class="p-4 text-right">Actions</th>
                    </tr>
                </thead>
                <tbody class="divide-y divide-slate-100 dark:divide-slate-800 text-sm">
                    {% for r in liste_recettes %}
                    <tr class="hover:bg-slate-50/50 dark:hover:bg-slate-800/30">
                        <td class="p-4">{{ r.date.strftime('%d/%m/%Y') }}</td>
                        <td class="p-4 font-medium">{{ r.description }}</td>
                        <td class="p-4"><span class="px-2 py-0.5 bg-emerald-50 text-emerald-700 dark:bg-emerald-950/40 dark:text-emerald-300 rounded text-xs">{{ r.categorie }}</span></td>
                        <td class="p-4 text-right text-slate-500">{{ r.tva_montant|format_currency }} ({{ r.tva_taux }}%)</td>
                        <td class="p-4 text-right font-bold text-emerald-600">{{ r.montant|format_currency }}</td>
                        <td class="p-4 text-right space-x-2">
                            {% if session.get('role') == 'Administrateur' %}
                            <form method="POST" class="inline" onsubmit="return confirm('Confirmer la suppression ?');">
                                <input type="hidden" name="action" value="delete">
                                <input type="hidden" name="id" value="{{ r.id }}">
                                <button type="submit" class="text-rose-600 hover:text-rose-700"><i class="bi bi-trash"></i></button>
                            </form>
                            {% endif %}
                        </td>
                    </tr>
                    {% else %}
                    <tr><td colspan="6" class="p-4 text-center text-slate-400">Aucune recette trouvée</td></tr>
                    {% endfor %}
                </tbody>
            </table>
        </div>
    </div>
</div>

<!-- Modal Ajouter Recette -->
<div id="addRecetteModal" class="fixed inset-0 bg-slate-900/50 backdrop-blur-sm hidden flex items-center justify-center p-4 z-50">
    <div class="bg-white dark:bg-slate-900 w-full max-w-lg rounded-2xl p-6 shadow-xl border border-slate-100 dark:border-slate-800">
        <form method="POST">
            <input type="hidden" name="action" value="add">
            <div class="flex items-center justify-between mb-6">
                <h3 class="text-xl font-bold">Enregistrer un reçu / revenu</h3>
                <button type="button" onclick="closeModal('addRecetteModal')" class="text-slate-400 hover:text-slate-500 text-2xl"><i class="bi bi-x"></i></button>
            </div>
            
            <div class="space-y-4">
                <div>
                    <label class="block text-sm font-semibold mb-1">Date</label>
                    <input type="date" name="date" class="w-full px-3 py-2 border rounded-lg bg-transparent dark:border-slate-700" required value="{{ today }}">
                </div>
                <div>
                    <label class="block text-sm font-semibold mb-1">Description / Motif</label>
                    <input type="text" name="description" class="w-full px-3 py-2 border rounded-lg bg-transparent dark:border-slate-700" required placeholder="Vente client, service rendu...">
                </div>
                <div class="grid grid-cols-2 gap-4">
                    <div>
                        <label class="block text-sm font-semibold mb-1">Montant TTC</label>
                        <input type="number" step="0.01" name="montant" id="r_montant" class="w-full px-3 py-2 border rounded-lg bg-transparent dark:border-slate-700" required placeholder="0.00">
                    </div>
                    <div>
                        <label class="block text-sm font-semibold mb-1">Catégorie</label>
                        <select name="categorie" class="w-full px-3 py-2 border rounded-lg bg-transparent dark:border-slate-700 dark:bg-slate-900">
                            <option value="Ventes">Ventes</option>
                            <option value="Subventions">Subventions</option>
                            <option value="Prestations">Prestations</option>
                        </select>
                    </div>
                </div>
                <div>
                    <label class="block text-sm font-semibold mb-1">Taux de TVA à déduire</label>
                    <select name="tva_taux" class="w-full px-3 py-2 border rounded-lg bg-transparent dark:border-slate-700 dark:bg-slate-900">
                        <option value="0.0">Sans TVA (0%)</option>
                        <option value="5.5">Réduit (5.5%)</option>
                        <option value="10.0">Intermédiaire (10%)</option>
                        <option value="20.0">Normal (20%)</option>
                    </select>
                </div>
            </div>

            <div class="mt-6 flex justify-end space-x-3">
                <button type="button" onclick="closeModal('addRecetteModal')" class="px-4 py-2 text-slate-500 hover:text-slate-600">Annuler</button>
                <button type="submit" class="bg-emerald-600 hover:bg-emerald-700 text-white px-5 py-2 rounded-lg font-semibold">Enregistrer</button>
            </div>
        </form>
    </div>
</div>

<script>
    function openModal(id) { document.getElementById(id).classList.remove('hidden'); }
    function closeModal(id) { document.getElementById(id).classList.add('hidden'); }
</script>
{% endblock %}""",

    "depenses.html": """{% extends "layout.html" %}
{% block content %}
<div class="space-y-6">
    <div class="flex flex-col md:flex-row md:items-center justify-between space-y-4 md:space-y-0">
        <h1 class="text-3xl font-extrabold tracking-tight">Gestion des Dépenses</h1>
        <div class="flex items-center space-x-3">
            <button onclick="openModal('ocrModal')" class="bg-indigo-600 hover:bg-indigo-700 text-white px-4 py-2.5 rounded-lg font-semibold flex items-center space-x-2 transition no-print">
                <i class="bi bi-camera"></i> <span>Scanner Reçu (OCR)</span>
            </button>
            <button onclick="openModal('addDepenseModal')" class="bg-rose-600 hover:bg-rose-700 text-white px-4 py-2.5 rounded-lg font-semibold flex items-center space-x-2 transition">
                <i class="bi bi-plus-circle"></i> <span>Nouvelle Dépense</span>
            </button>
        </div>
    </div>

    <!-- Filtres & Recherches -->
    <div class="bg-white dark:bg-slate-900 p-4 rounded-xl border border-slate-200 dark:border-slate-800">
        <form method="GET" class="grid grid-cols-1 md:grid-cols-4 gap-4">
            <div class="md:col-span-2">
                <input type="text" name="search" class="w-full px-3 py-2 border rounded-lg bg-transparent dark:border-slate-700" placeholder="Recherche par description..." value="{{ search_query }}">
            </div>
            <div>
                <select name="categorie" class="w-full px-3 py-2 border rounded-lg bg-transparent dark:border-slate-700 dark:bg-slate-900">
                    <option value="">Toutes catégories</option>
                    <option value="Loyers" {% if cat_filter == 'Loyers' %}selected{% endif %}>Loyers</option>
                    <option value="Fournitures" {% if cat_filter == 'Fournitures' %}selected{% endif %}>Fournitures</option>
                    <option value="Services" {% if cat_filter == 'Services' %}selected{% endif %}>Services</option>
                    <option value="Divers" {% if cat_filter == 'Divers' %}selected{% endif %}>Divers</option>
                </select>
            </div>
            <div>
                <button type="submit" class="w-full bg-blue-600 hover:bg-blue-700 text-white py-2 rounded-lg font-medium transition">Rechercher</button>
            </div>
        </form>
    </div>

    <!-- Tableau -->
    <div class="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 overflow-hidden">
        <div class="overflow-x-auto">
            <table class="w-full text-left border-collapse">
                <thead class="bg-slate-50 dark:bg-slate-800/50 text-xs font-semibold uppercase text-slate-500">
                    <tr>
                        <th class="p-4">Date</th>
                        <th class="p-4">Description</th>
                        <th class="p-4">Fournisseur</th>
                        <th class="p-4">Catégorie</th>
                        <th class="p-4 text-right">TVA (Calculée)</th>
                        <th class="p-4 text-right">Montant TTC</th>
                        <th class="p-4 text-right">Actions</th>
                    </tr>
                </thead>
                <tbody class="divide-y divide-slate-100 dark:divide-slate-800 text-sm">
                    {% for d in liste_depenses %}
                    <tr class="hover:bg-slate-50/50 dark:hover:bg-slate-800/30">
                        <td class="p-4">{{ d.date.strftime('%d/%m/%Y') }}</td>
                        <td class="p-4 font-medium flex items-center space-x-2">
                            <span>{{ d.description }}</span>
                            {% if d.recurrente %}
                            <span class="inline-block px-1.5 py-0.5 bg-indigo-50 text-indigo-700 dark:bg-indigo-950/30 dark:text-indigo-300 text-[10px] font-bold uppercase rounded" title="Charge fixe récurrente : {{ d.recurrence_frequence }}"><i class="bi bi-repeat"></i> {{ d.recurrence_frequence }}</span>
                            {% endif %}
                        </td>
                        <td class="p-4 text-slate-500">{{ d.fournisseur or 'N/A' }}</td>
                        <td class="p-4"><span class="px-2 py-0.5 bg-rose-50 text-rose-700 dark:bg-rose-950/40 dark:text-rose-300 rounded text-xs">{{ d.categorie }}</span></td>
                        <td class="p-4 text-right text-slate-500">{{ d.tva_montant|format_currency }} ({{ d.tva_taux }}%)</td>
                        <td class="p-4 text-right font-bold text-rose-600">{{ d.montant|format_currency }}</td>
                        <td class="p-4 text-right space-x-2">
                            {% if session.get('role') == 'Administrateur' %}
                            <form method="POST" class="inline" onsubmit="return confirm('Confirmer la suppression ?');">
                                <input type="hidden" name="action" value="delete">
                                <input type="hidden" name="id" value="{{ d.id }}">
                                <button type="submit" class="text-rose-600 hover:text-rose-700"><i class="bi bi-trash"></i></button>
                            </form>
                            {% endif %}
                        </td>
                    </tr>
                    {% else %}
                    <tr><td colspan="7" class="p-4 text-center text-slate-400">Aucune dépense trouvée</td></tr>
                    {% endfor %}
                </tbody>
            </table>
        </div>
    </div>
</div>

<!-- Modal Scanner OCR -->
<div id="ocrModal" class="fixed inset-0 bg-slate-900/50 backdrop-blur-sm hidden flex items-center justify-center p-4 z-50">
    <div class="bg-white dark:bg-slate-900 w-full max-w-lg rounded-2xl p-6 shadow-xl border border-slate-100 dark:border-slate-800">
        <div class="flex items-center justify-between mb-4">
            <h3 class="text-xl font-bold">Scanner un reçu papier (OCR)</h3>
            <button type="button" onclick="closeModal('ocrModal')" class="text-slate-400 hover:text-slate-500 text-2xl"><i class="bi bi-x"></i></button>
        </div>
        <p class="text-xs text-slate-400 mb-4">Sélectionnez une image de reçu. Notre scanner Tesseract.js va extraire automatiquement les chiffres pour accélérer la saisie.</p>
        
        <div class="space-y-4">
            <input type="file" id="ocr_file_input" accept="image/*" class="w-full text-sm text-slate-500 file:mr-4 file:py-2 file:px-4 file:rounded-lg file:border-0 file:text-sm file:font-semibold file:bg-indigo-50 file:text-indigo-700 hover:file:bg-indigo-100">
            <div id="ocr_progress" class="text-sm font-semibold text-indigo-600 mt-2 hidden">Analyse en cours... <span id="ocr_pct">0%</span></div>
            <div id="ocr_result" class="text-xs bg-slate-50 dark:bg-slate-950 p-3 rounded-lg max-h-40 overflow-y-auto hidden"></div>
        </div>

        <div class="mt-6 flex justify-end space-x-3">
            <button type="button" onclick="closeModal('ocrModal')" class="px-4 py-2 text-slate-500">Fermer</button>
            <button type="button" onclick="processOCR()" class="bg-indigo-600 text-white px-5 py-2 rounded-lg font-semibold">Lancer la lecture</button>
        </div>
    </div>
</div>

<!-- Modal Nouvelle Dépense -->
<div id="addDepenseModal" class="fixed inset-0 bg-slate-900/50 backdrop-blur-sm hidden flex items-center justify-center p-4 z-50">
    <div class="bg-white dark:bg-slate-900 w-full max-w-lg rounded-2xl p-6 shadow-xl border border-slate-100 dark:border-slate-800">
        <form method="POST">
            <input type="hidden" name="action" value="add">
            <div class="flex items-center justify-between mb-6">
                <h3 class="text-xl font-bold">Enregistrer une dépense</h3>
                <button type="button" onclick="closeModal('addDepenseModal')" class="text-slate-400 hover:text-slate-500 text-2xl"><i class="bi bi-x"></i></button>
            </div>
            
            <div class="space-y-4">
                <div class="grid grid-cols-2 gap-4">
                    <div>
                        <label class="block text-sm font-semibold mb-1">Date</label>
                        <input type="date" name="date" id="d_date" class="w-full px-3 py-2 border rounded-lg bg-transparent dark:border-slate-700" required value="{{ today }}">
                    </div>
                    <div>
                        <label class="block text-sm font-semibold mb-1">Fournisseur</label>
                        <select name="fournisseur" class="w-full px-3 py-2 border rounded-lg bg-transparent dark:border-slate-700 dark:bg-slate-900">
                            <option value="">Sélectionner</option>
                            {% for f in fournisseurs_list %}
                            <option value="{{ f.nom }}">{{ f.nom }}</option>
                            {% endfor %}
                        </select>
                    </div>
                </div>
                <div>
                    <label class="block text-sm font-semibold mb-1">Description / Libellé</label>
                    <input type="text" name="description" id="d_desc" class="w-full px-3 py-2 border rounded-lg bg-transparent dark:border-slate-700" required placeholder="Achat de papiers, électricité...">
                </div>
                <div class="grid grid-cols-2 gap-4">
                    <div>
                        <label class="block text-sm font-semibold mb-1">Montant TTC</label>
                        <input type="number" step="0.01" name="montant" id="d_montant" class="w-full px-3 py-2 border rounded-lg bg-transparent dark:border-slate-700" required placeholder="0.00">
                    </div>
                    <div>
                        <label class="block text-sm font-semibold mb-1">Catégorie</label>
                        <select name="categorie" class="w-full px-3 py-2 border rounded-lg bg-transparent dark:border-slate-700 dark:bg-slate-900">
                            <option value="Loyers">Loyers</option>
                            <option value="Fournitures">Fournitures</option>
                            <option value="Services">Services</option>
                            <option value="Divers">Divers</option>
                        </select>
                    </div>
                </div>
                <div class="grid grid-cols-2 gap-4">
                    <div>
                        <label class="block text-sm font-semibold mb-1">Taux de TVA</label>
                        <select name="tva_taux" class="w-full px-3 py-2 border rounded-lg bg-transparent dark:border-slate-700 dark:bg-slate-900">
                            <option value="0.0">Sans TVA (0%)</option>
                            <option value="5.5">Taux réduit (5.5%)</option>
                            <option value="10.0">Taux intermédiaire (10%)</option>
                            <option value="20.0">Taux normal (20%)</option>
                        </select>
                    </div>
                    <div class="flex items-center pt-6 pl-2 space-x-2">
                        <input type="checkbox" name="recurrente" value="yes" class="rounded text-blue-600 focus:ring-blue-500 h-4 w-4">
                        <label class="text-sm font-semibold">Charge fixe récurrente</label>
                    </div>
                </div>
                <div>
                    <label class="block text-sm font-semibold mb-1">Fréquence de récurrence (Si activée)</label>
                    <select name="recurrence_frequence" class="w-full px-3 py-2 border rounded-lg bg-transparent dark:border-slate-700 dark:bg-slate-900">
                        <option value="Mensuelle">Mensuelle</option>
                        <option value="Hebdomadaire">Hebdomadaire</option>
                    </select>
                </div>
            </div>

            <div class="mt-6 flex justify-end space-x-3">
                <button type="button" onclick="closeModal('addDepenseModal')" class="px-4 py-2 text-slate-500 hover:text-slate-600">Annuler</button>
                <button type="submit" class="bg-rose-600 hover:bg-rose-700 text-white px-5 py-2 rounded-lg font-semibold">Enregistrer</button>
            </div>
        </form>
    </div>
</div>

<script>
    function openModal(id) { document.getElementById(id).classList.remove('hidden'); }
    function closeModal(id) { document.getElementById(id).classList.add('hidden'); }

    // Logique OCR Tesseract.js locale et instantanée
    function processOCR() {
        const fileInput = document.getElementById('ocr_file_input');
        if (!fileInput.files.length) {
            alert("Veuillez d'abord choisir un fichier image.");
            return;
        }
        const file = fileInput.files[0];
        const progressDiv = document.getElementById('ocr_progress');
        const pctSpan = document.getElementById('ocr_pct');
        const resultDiv = document.getElementById('ocr_result');
        
        progressDiv.classList.remove('hidden');
        resultDiv.classList.add('hidden');

        Tesseract.recognize(file, 'fra', {
            logger: m => {
                if (m.status === 'recognizing text') {
                    pctSpan.innerText = Math.round(m.progress * 100) + '%';
                }
            }
        }).then(({ data: { text } }) => {
            progressDiv.classList.add('hidden');
            resultDiv.classList.remove('hidden');
            resultDiv.innerText = text;

            // Essayer d'extraire de manière basique les nombres (comme le montant du ticket de caisse)
            const numbers = text.match(/\\d+[,.]?\\d*/g);
            if(numbers) {
                const floats = numbers.map(n => parseFloat(n.replace(',', '.'))).filter(n => n > 10);
                if (floats.length) {
                    const maxVal = Math.max(...floats);
                    // Remplir la valeur max trouvée (généralement le TTC global) dans le formulaire principal
                    document.getElementById('d_montant').value = maxVal;
                    document.getElementById('d_desc').value = "Scan OCR - Dépense";
                    closeModal('ocrModal');
                    openModal('addDepenseModal');
                    alert("OCR terminé : Nous avons pré-rempli le montant le plus grand détecté : " + maxVal);
                }
            } else {
                alert("Lecture du texte réussie, mais aucun montant exploitable n'a été détecté automatiquement.");
            }
        }).catch(err => {
            console.error(err);
            alert("Erreur lors de l'analyse de l'image.");
            progressDiv.classList.add('hidden');
        });
    }
</script>
{% endblock %}""",

    "clients.html": """{% extends "layout.html" %}
{% block content %}
<div class="space-y-6">
    <div class="flex flex-col md:flex-row md:items-center justify-between space-y-4 md:space-y-0">
        <h1 class="text-3xl font-extrabold tracking-tight">Gestion des Clients</h1>
        <button onclick="openModal('addClientModal')" class="bg-blue-600 hover:bg-blue-700 text-white px-4 py-2.5 rounded-lg font-semibold flex items-center space-x-2 transition">
            <i class="bi bi-person-plus"></i> <span>Ajouter un client</span>
        </button>
    </div>

    <!-- Tableau -->
    <div class="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 overflow-hidden">
        <div class="overflow-x-auto">
            <table class="w-full text-left border-collapse">
                <thead class="bg-slate-50 dark:bg-slate-800/50 text-xs font-semibold uppercase text-slate-500">
                    <tr>
                        <th class="p-4">Nom</th>
                        <th class="p-4">Email</th>
                        <th class="p-4">Téléphone</th>
                        <th class="p-4">Adresse</th>
                        <th class="p-4 text-right">Actions</th>
                    </tr>
                </thead>
                <tbody class="divide-y divide-slate-100 dark:divide-slate-800 text-sm">
                    {% for c in clients_list %}
                    <tr class="hover:bg-slate-50/50 dark:hover:bg-slate-800/30">
                        <td class="p-4 font-semibold">{{ c.nom }}</td>
                        <td class="p-4">{{ c.email or 'Non renseigné' }}</td>
                        <td class="p-4">{{ c.telephone or 'N/A' }}</td>
                        <td class="p-4 text-slate-500">{{ c.adresse or 'N/A' }}</td>
                        <td class="p-4 text-right space-x-3">
                            <button onclick="openEditModal('{{ c.id }}', '{{ c.nom }}', '{{ c.email }}', '{{ c.telephone }}', '{{ c.adresse }}')" class="text-amber-500 hover:text-amber-600"><i class="bi bi-pencil"></i></button>
                            <form method="POST" class="inline" onsubmit="return confirm('Confirmer la suppression de ce client ?');">
                                <input type="hidden" name="action" value="delete">
                                <input type="hidden" name="id" value="{{ c.id }}">
                                <button type="submit" class="text-rose-600 hover:text-rose-700"><i class="bi bi-trash"></i></button>
                            </form>
                        </td>
                    </tr>
                    {% else %}
                    <tr><td colspan="5" class="p-4 text-center text-slate-400">Aucun client enregistré</td></tr>
                    {% endfor %}
                </tbody>
            </table>
        </div>
    </div>
</div>

<!-- Modal Ajouter Client -->
<div id="addClientModal" class="fixed inset-0 bg-slate-900/50 backdrop-blur-sm hidden flex items-center justify-center p-4 z-50">
    <div class="bg-white dark:bg-slate-900 w-full max-w-md rounded-2xl p-6 shadow-xl border border-slate-100 dark:border-slate-800">
        <form method="POST">
            <input type="hidden" name="action" value="add">
            <div class="flex items-center justify-between mb-6">
                <h3 class="text-xl font-bold">Ajouter un Client</h3>
                <button type="button" onclick="closeModal('addClientModal')" class="text-slate-400 hover:text-slate-500 text-2xl"><i class="bi bi-x"></i></button>
            </div>
            
            <div class="space-y-4">
                <div>
                    <label class="block text-sm font-semibold mb-1">Nom complet</label>
                    <input type="text" name="nom" class="w-full px-3 py-2 border rounded-lg bg-transparent dark:border-slate-700" required>
                </div>
                <div>
                    <label class="block text-sm font-semibold mb-1">E-mail</label>
                    <input type="email" name="email" class="w-full px-3 py-2 border rounded-lg bg-transparent dark:border-slate-700">
                </div>
                <div>
                    <label class="block text-sm font-semibold mb-1">Téléphone</label>
                    <input type="text" name="telephone" class="w-full px-3 py-2 border rounded-lg bg-transparent dark:border-slate-700">
                </div>
                <div>
                    <label class="block text-sm font-semibold mb-1">Adresse physique</label>
                    <input type="text" name="adresse" class="w-full px-3 py-2 border rounded-lg bg-transparent dark:border-slate-700">
                </div>
            </div>

            <div class="mt-6 flex justify-end space-x-3">
                <button type="button" onclick="closeModal('addClientModal')" class="px-4 py-2 text-slate-500">Annuler</button>
                <button type="submit" class="bg-blue-600 hover:bg-blue-700 text-white px-5 py-2 rounded-lg font-semibold">Ajouter</button>
            </div>
        </form>
    </div>
</div>

<!-- Modal Modifier Client -->
<div id="editClientModal" class="fixed inset-0 bg-slate-900/50 backdrop-blur-sm hidden flex items-center justify-center p-4 z-50">
    <div class="bg-white dark:bg-slate-900 w-full max-w-md rounded-2xl p-6 shadow-xl border border-slate-100 dark:border-slate-800">
        <form method="POST">
            <input type="hidden" name="action" value="edit">
            <input type="hidden" name="id" id="edit_id">
            <div class="flex items-center justify-between mb-6">
                <h3 class="text-xl font-bold">Modifier les coordonnées</h3>
                <button type="button" onclick="closeModal('editClientModal')" class="text-slate-400 hover:text-slate-500 text-2xl"><i class="bi bi-x"></i></button>
            </div>
            
            <div class="space-y-4">
                <div>
                    <label class="block text-sm font-semibold mb-1">Nom complet</label>
                    <input type="text" name="nom" id="edit_nom" class="w-full px-3 py-2 border rounded-lg bg-transparent dark:border-slate-700" required>
                </div>
                <div>
                    <label class="block text-sm font-semibold mb-1">E-mail</label>
                    <input type="email" name="email" id="edit_email" class="w-full px-3 py-2 border rounded-lg bg-transparent dark:border-slate-700">
                </div>
                <div>
                    <label class="block text-sm font-semibold mb-1">Téléphone</label>
                    <input type="text" name="telephone" id="edit_telephone" class="w-full px-3 py-2 border rounded-lg bg-transparent dark:border-slate-700">
                </div>
                <div>
                    <label class="block text-sm font-semibold mb-1">Adresse</label>
                    <input type="text" name="adresse" id="edit_adresse" class="w-full px-3 py-2 border rounded-lg bg-transparent dark:border-slate-700">
                </div>
            </div>

            <div class="mt-6 flex justify-end space-x-3">
                <button type="button" onclick="closeModal('editClientModal')" class="px-4 py-2 text-slate-500">Annuler</button>
                <button type="submit" class="bg-amber-500 text-white px-5 py-2 rounded-lg font-semibold">Enregistrer</button>
            </div>
        </form>
    </div>
</div>

<script>
    function openModal(id) { document.getElementById(id).classList.remove('hidden'); }
    function closeModal(id) { document.getElementById(id).classList.add('hidden'); }
    function openEditModal(id, nom, email, telephone, adresse) {
        document.getElementById('edit_id').value = id;
        document.getElementById('edit_nom').value = nom;
        document.getElementById('edit_email').value = email;
        document.getElementById('edit_telephone').value = telephone;
        document.getElementById('edit_adresse').value = adresse;
        openModal('editClientModal');
    }
</script>
{% endblock %}""",

    "fournisseurs.html": """{% extends "layout.html" %}
{% block content %}
<div class="space-y-6">
    <div class="flex flex-col md:flex-row md:items-center justify-between space-y-4 md:space-y-0">
        <h1 class="text-3xl font-extrabold tracking-tight">Gestion des Fournisseurs</h1>
        <button onclick="openModal('addFournModal')" class="bg-blue-600 hover:bg-blue-700 text-white px-4 py-2.5 rounded-lg font-semibold flex items-center space-x-2 transition">
            <i class="bi bi-person-plus-fill"></i> <span>Ajouter un fournisseur</span>
        </button>
    </div>

    <!-- Tableau -->
    <div class="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 overflow-hidden">
        <div class="overflow-x-auto">
            <table class="w-full text-left border-collapse">
                <thead class="bg-slate-50 dark:bg-slate-800/50 text-xs font-semibold uppercase text-slate-500">
                    <tr>
                        <th class="p-4">Nom de la structure</th>
                        <th class="p-4">Téléphone</th>
                        <th class="p-4">Adresse de facturation</th>
                        <th class="p-4 text-right">Actions</th>
                    </tr>
                </thead>
                <tbody class="divide-y divide-slate-100 dark:divide-slate-800 text-sm">
                    {% for f in fournisseurs_list %}
                    <tr class="hover:bg-slate-50/50 dark:hover:bg-slate-800/30">
                        <td class="p-4 font-semibold">{{ f.nom }}</td>
                        <td class="p-4">{{ f.telephone or 'N/A' }}</td>
                        <td class="p-4 text-slate-500">{{ f.adresse or 'N/A' }}</td>
                        <td class="p-4 text-right space-x-3">
                            <form method="POST" class="inline" onsubmit="return confirm('Confirmer la suppression de ce fournisseur ?');">
                                <input type="hidden" name="action" value="delete">
                                <input type="hidden" name="id" value="{{ f.id }}">
                                <button type="submit" class="text-rose-600 hover:text-rose-700"><i class="bi bi-trash"></i></button>
                            </form>
                        </td>
                    </tr>
                    {% else %}
                    <tr><td colspan="4" class="p-4 text-center text-slate-400">Aucun fournisseur enregistré</td></tr>
                    {% endfor %}
                </tbody>
            </table>
        </div>
    </div>
</div>

<!-- Modal Ajouter Fournisseur -->
<div id="addFournModal" class="fixed inset-0 bg-slate-900/50 backdrop-blur-sm hidden flex items-center justify-center p-4 z-50">
    <div class="bg-white dark:bg-slate-900 w-full max-w-md rounded-2xl p-6 shadow-xl border border-slate-100 dark:border-slate-800">
        <form method="POST">
            <input type="hidden" name="action" value="add">
            <div class="flex items-center justify-between mb-6">
                <h3 class="text-xl font-bold">Ajouter un Fournisseur</h3>
                <button type="button" onclick="closeModal('addFournModal')" class="text-slate-400 hover:text-slate-500 text-2xl"><i class="bi bi-x"></i></button>
            </div>
            
            <div class="space-y-4">
                <div>
                    <label class="block text-sm font-semibold mb-1">Nom complet</label>
                    <input type="text" name="nom" class="w-full px-3 py-2 border rounded-lg bg-transparent dark:border-slate-700" required>
                </div>
                <div>
                    <label class="block text-sm font-semibold mb-1">Téléphone</label>
                    <input type="text" name="telephone" class="w-full px-3 py-2 border rounded-lg bg-transparent dark:border-slate-700">
                </div>
                <div>
                    <label class="block text-sm font-semibold mb-1">Adresse physique</label>
                    <input type="text" name="adresse" class="w-full px-3 py-2 border rounded-lg bg-transparent dark:border-slate-700">
                </div>
            </div>

            <div class="mt-6 flex justify-end space-x-3">
                <button type="button" onclick="closeModal('addFournModal')" class="px-4 py-2 text-slate-500">Annuler</button>
                <button type="submit" class="bg-blue-600 hover:bg-blue-700 text-white px-5 py-2 rounded-lg font-semibold">Ajouter</button>
            </div>
        </form>
    </div>
</div>

<script>
    function openModal(id) { document.getElementById(id).classList.remove('hidden'); }
    function closeModal(id) { document.getElementById(id).classList.add('hidden'); }
</script>
{% endblock %}""",

    "rapports.html": """{% extends "layout.html" %}
{% block content %}
<div class="space-y-6">
    <div class="flex flex-col md:flex-row md:items-center justify-between space-y-4 md:space-y-0 no-print">
        <h1 class="text-3xl font-extrabold tracking-tight">Rapports & Balance de Caisse</h1>
        <div class="flex items-center space-x-3">
            <button onclick="window.print();" class="bg-slate-700 hover:bg-slate-800 text-white px-4 py-2.5 rounded-lg font-semibold flex items-center space-x-2 transition">
                <i class="bi bi-printer"></i> <span>Imprimer / PDF</span>
            </button>
            <a href="{{ url_for('export_rapports_pdf') }}" class="bg-red-600 hover:bg-red-700 text-white px-4 py-2.5 rounded-lg font-semibold flex items-center space-x-2 transition">
                <i class="bi bi-file-earmark-pdf"></i> <span>Exporter en PDF</span>
            </a>
            <a href="{{ url_for('export_rapports_csv') }}" class="bg-emerald-600 hover:bg-emerald-700 text-white px-4 py-2.5 rounded-lg font-semibold flex items-center space-x-2 transition">
                <i class="bi bi-file-earmark-excel"></i> <span>Exporter en CSV / Excel</span>
            </a>
        </div>
    </div>

    <!-- Section Bilan pour Impression -->
    <div class="bg-white dark:bg-slate-900 p-8 rounded-2xl border border-slate-200 dark:border-slate-800 print-full">
        <h2 class="text-2xl font-bold text-center text-blue-600 mb-6 uppercase tracking-wider">BILAN COMPTABLE SIMPLIFIÉ</h2>
        
        <div class="grid grid-cols-1 md:grid-cols-2 gap-8 border-b border-slate-200 dark:border-slate-800 pb-6">
            <div>
                <h5 class="font-bold text-emerald-600 border-b-2 border-emerald-500 pb-2 mb-4">ACTIF (ENTRÉES DE TRESORERIE)</h5>
                <div class="flex justify-between text-sm py-2">
                    <span class="text-slate-600 dark:text-slate-400">Total des recettes HT :</span>
                    <span class="font-semibold">{{ tot_recettes_ht|format_currency }}</span>
                </div>
                <div class="flex justify-between text-sm py-2">
                    <span class="text-slate-600 dark:text-slate-400">TVA encaissée déduite :</span>
                    <span class="font-semibold">{{ tot_recettes_tva|format_currency }}</span>
                </div>
                <div class="flex justify-between text-sm border-t border-slate-100 dark:border-slate-800 mt-2 pt-2 font-bold text-emerald-600">
                    <span>Total Actif TTC :</span>
                    <span>{{ tot_recettes|format_currency }}</span>
                </div>
            </div>
            
            <div>
                <h5 class="font-bold text-rose-600 border-b-2 border-rose-500 pb-2 mb-4">PASSIF (SORTIES DE TRESORERIE)</h5>
                <div class="flex justify-between text-sm py-2">
                    <span class="text-slate-600 dark:text-slate-400">Total des dépenses HT :</span>
                    <span class="font-semibold">{{ tot_depenses_ht|format_currency }}</span>
                </div>
                <div class="flex justify-between text-sm py-2">
                    <span class="text-slate-600 dark:text-slate-400">TVA déduite :</span>
                    <span class="font-semibold">{{ tot_depenses_tva|format_currency }}</span>
                </div>
                <div class="flex justify-between text-sm border-t border-slate-100 dark:border-slate-800 mt-2 pt-2 font-bold text-rose-600">
                    <span>Total Passif TTC :</span>
                    <span>{{ tot_depenses|format_currency }}</span>
                </div>
            </div>
        </div>

        <div class="flex justify-between items-center pt-6">
            <span class="text-lg font-bold">SOLDE RESTE EN CAISSE :</span>
            <span class="text-2xl font-extrabold {% if solde_caisse >= 0 %}text-emerald-600{% else %}text-rose-600{% endif %}">{{ solde_caisse|format_currency }}</span>
        </div>
    </div>

    <!-- Tableau Journal Chronologique -->
    <div class="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 overflow-hidden print-full">
        <div class="p-4 border-b border-slate-100 dark:border-slate-800">
            <h4 class="font-bold text-lg">Journal Chronologique Général</h4>
        </div>
        <div class="overflow-x-auto">
            <table class="w-full text-left border-collapse text-sm">
                <thead class="bg-slate-50 dark:bg-slate-800/50 font-semibold uppercase text-slate-500">
                    <tr>
                        <th class="p-4">Date</th>
                        <th class="p-4">Nature</th>
                        <th class="p-4">Libellé</th>
                        <th class="p-4 text-right">Montant (TTC)</th>
                    </tr>
                </thead>
                <tbody class="divide-y divide-slate-100 dark:divide-slate-800">
                    {% for op in journal %}
                    <tr class="hover:bg-slate-50/50 dark:hover:bg-slate-800/30">
                        <td class="p-4">{{ op.date.strftime('%d/%m/%Y') }}</td>
                        <td class="p-4 font-semibold">{{ op.type }}</td>
                        <td class="p-4 text-slate-500">{{ op.desc }}</td>
                        <td class="p-4 text-right font-bold {{ op.class }}">{{ op.montant|format_currency }}</td>
                    </tr>
                    {% else %}
                    <tr><td colspan="4" class="p-4 text-center text-slate-400">Aucune écriture comptable</td></tr>
                    {% endfor %}
                </tbody>
            </table>
        </div>
    </div>
</div>
{% endblock %}"""
}

# Écriture physique des templates pour éviter l'erreur "TemplateNotFound"
for name, content in html_templates.items():
    with open(os.path.join(TEMPLATES_DIR, name), "w", encoding="utf-8") as f:
        f.write(content)

# =========================================================================
# CONTRÔLEURS ET INTELLIGENCE BACK-END (Routes)
# =========================================================================

# --- ACCUEIL / REDIRECTION ---
@app.route('/')
def index():
    return redirect(url_for('login'))

# --- AUTHENTIFICATION ---
@app.route('/login', methods=['GET', 'POST'])
def login():
    if 'user_id' in session: return redirect(url_for('dashboard'))
    if request.method == 'POST':
        nom = request.form['username']
        mdp = request.form['password']
        user = Utilisateur.query.filter_by(nom=nom).first()
        if user and check_password_hash(user.mot_de_passe, mdp):
            session['user_id'] = user.id
            session['username'] = user.nom
            session['role'] = user.role
            # Initialisation par défaut de la devise
            if 'devise' not in session:
                session['devise'] = 'FCFA'
            log_action("Connexion", f"L'utilisateur {nom} s'est connecté.")
            flash('Connexion réussie !', 'success')
            return redirect(url_for('dashboard'))
        flash('Identifiants invalides.', 'danger')
    return render_template('login.html', active_page='login')

@app.route('/logout')
def logout():
    log_action("Déconnexion", f"L'utilisateur {session.get('username')} s'est déconnecté.")
    session.clear()
    flash('Vous avez été déconnecté.', 'info')
    return redirect(url_for('login'))

# --- TABLEAU DE BORD ---
@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session: return redirect(url_for('login'))
    
    tot_recettes = db.session.query(db.func.sum(Recette.montant)).scalar() or 0.0
    tot_depenses = db.session.query(db.func.sum(Depense.montant)).scalar() or 0.0
    solde = tot_recettes - tot_depenses
    
    recent_recettes = Recette.query.order_by(Recette.date.desc()).limit(3).all()
    recent_depenses = Depense.query.order_by(Depense.date.desc()).limit(3).all()
    
    # Répartition des dépenses par catégorie
    depenses_brutes = Depense.query.all()
    depenses_par_cat = {}
    for d in depenses_brutes:
        depenses_par_cat[d.categorie] = depenses_par_cat.get(d.categorie, 0) + d.montant

    # Récupérer les 10 derniers logs d'activités
    logs = LogActivite.query.order_by(LogActivite.date.desc()).limit(10).all()

    return render_template('dashboard.html', 
                           active_page='dashboard', 
                           tot_recettes=tot_recettes, 
                           tot_depenses=tot_depenses, 
                           solde=solde, 
                           recent_recettes=recent_recettes, 
                           recent_depenses=recent_depenses,
                           depenses_par_cat=depenses_par_cat,
                           logs=logs)

# --- EXECUTION DES CHARGES RÉCURRENTES PLANIFIÉES ---
@app.route('/run-recurring', methods=['POST'])
def run_recurring():
    if 'user_id' not in session: return redirect(url_for('login'))
    
    # On duplique fictivement les dépenses cochées récurrentes sur le mois en cours
    recurrentes = Depense.query.filter_by(recurrente=True).all()
    generated_count = 0
    for dep in recurrentes:
        # On simule un ajout pour le mois suivant
        nouvelle = Depense(
            description=f"{dep.description} (Auto)",
            montant=dep.montant,
            date=datetime.now().date(),
            categorie=dep.categorie,
            fournisseur=dep.fournisseur,
            tva_taux=dep.tva_taux,
            tva_montant=dep.tva_montant,
            recurrente=False
        )
        db.session.add(nouvelle)
        generated_count += 1
    
    db.session.commit()
    log_action("Récurrence automatique", f"Génération automatique de {generated_count} charges fixes.")
    flash(f"Exécution terminée : {generated_count} écritures automatiques ont été générées.", "success")
    return redirect(url_for('dashboard'))

# --- RECETTES ---
@app.route('/recettes', methods=['GET', 'POST'])
def recettes():
    if 'user_id' not in session: return redirect(url_for('login'))
    
    if request.method == 'POST':
        action = request.form.get('action')
        if action == 'add':
            desc = request.form['description']
            montant = float(request.form['montant'])
            cat = request.form['categorie']
            tva_t = float(request.form['tva_taux'])
            date_str = request.form['date']
            date_obj = datetime.strptime(date_str, '%Y-%m-%d').date()
            
            # Calcul de la TVA intégrée
            tva_m = montant - (montant / (1 + (tva_t / 100))) if tva_t > 0 else 0.0
            
            nouvelle = Recette(description=desc, montant=montant, categorie=cat, tva_taux=tva_t, tva_montant=tva_m, date=date_obj)
            db.session.add(nouvelle)
            db.session.commit()
            log_action("Ajout Recette", f"Ajout de : {desc} pour {montant} {session.get('devise', 'FCFA')}")
            flash('Reçu enregistré avec succès.', 'success')
            
        elif action == 'delete':
            if session.get('role') != 'Administrateur':
                flash('Droit Administrateur requis.', 'danger')
            else:
                id_rec = request.form.get('id')
                obj = Recette.query.get(id_rec)
                if obj:
                    db.session.delete(obj)
                    db.session.commit()
                    log_action("Suppression Recette", f"Suppression de la recette ID {id_rec}")
                    flash('Recette supprimée.', 'warning')
        return redirect(url_for('recettes'))

    search_query = request.args.get('search', '')
    cat_filter = request.args.get('categorie', '')
    
    query = Recette.query
    if search_query:
        query = query.filter(Recette.description.like(f"%{search_query}%"))
    if cat_filter:
        query = query.filter_by(categorie=cat_filter)
        
    liste_recettes = query.order_by(Recette.date.desc()).all()
    return render_template('recettes.html', active_page='recettes', liste_recettes=liste_recettes, search_query=search_query, cat_filter=cat_filter, today=datetime.today().strftime('%Y-%m-%d'))

# --- DÉPENSES ---
@app.route('/depenses', methods=['GET', 'POST'])
def depenses():
    if 'user_id' not in session: return redirect(url_for('login'))
    
    if request.method == 'POST':
        action = request.form.get('action')
        if action == 'add':
            desc = request.form['description']
            montant = float(request.form['montant'])
            cat = request.form['categorie']
            fourn = request.form.get('fournisseur')
            tva_t = float(request.form['tva_taux'])
            recur = True if request.form.get('recurrente') == 'yes' else False
            recur_freq = request.form.get('recurrence_frequence')
            date_str = request.form['date']
            date_obj = datetime.strptime(date_str, '%Y-%m-%d').date()
            
            # Calcul TVA
            tva_m = montant - (montant / (1 + (tva_t / 100))) if tva_t > 0 else 0.0
            
            nouvelle = Depense(description=desc, montant=montant, categorie=cat, fournisseur=fourn, tva_taux=tva_t, tva_montant=tva_m, recurrente=recur, recurrence_frequence=recur_freq, date=date_obj)
            db.session.add(nouvelle)
            db.session.commit()
            log_action("Ajout Dépense", f"Ajout de la dépense {desc} pour {montant} {session.get('devise', 'FCFA')}")
            flash('Dépense enregistrée.', 'success')
            
        elif action == 'delete':
            if session.get('role') != 'Administrateur':
                flash('Droit Administrateur requis.', 'danger')
            else:
                id_dep = request.form.get('id')
                obj = Depense.query.get(id_dep)
                if obj:
                    db.session.delete(obj)
                    db.session.commit()
                    log_action("Suppression Dépense", f"Suppression de la dépense ID {id_dep}")
                    flash('Dépense supprimée de la comptabilité.', 'warning')
        return redirect(url_for('depenses'))

    search_query = request.args.get('search', '')
    cat_filter = request.args.get('categorie', '')
    
    query = Depense.query
    if search_query:
        query = query.filter(Depense.description.like(f"%{search_query}%"))
    if cat_filter:
        query = query.filter_by(categorie=cat_filter)
        
    liste_depenses = query.order_by(Depense.date.desc()).all()
    fournisseurs_list = Fournisseur.query.all()
    return render_template('depenses.html', active_page='depenses', liste_depenses=liste_depenses, fournisseurs_list=fournisseurs_list, search_query=search_query, cat_filter=cat_filter, today=datetime.today().strftime('%Y-%m-%d'))

# --- CLIENTS ---
@app.route('/clients', methods=['GET', 'POST'])
def clients():
    if 'user_id' not in session: return redirect(url_for('login'))
    if request.method == 'POST':
        action = request.form.get('action')
        if action == 'add':
            nouveau = Client(nom=request.form['nom'], email=request.form['email'], telephone=request.form['telephone'], adresse=request.form['adresse'])
            db.session.add(nouveau)
            db.session.commit()
            log_action("Ajout Client", f"Création du client : {request.form['nom']}")
            flash('Fiche client créée.', 'success')
        elif action == 'edit':
            c = Client.query.get(request.form.get('id'))
            if c:
                c.nom = request.form['nom']
                c.email = request.form['email']
                c.telephone = request.form['telephone']
                c.adresse = request.form['adresse']
                db.session.commit()
                log_action("Modification Client", f"Mise à jour de : {c.nom}")
                flash('Fiche client modifiée.', 'success')
        elif action == 'delete':
            c = Client.query.get(request.form.get('id'))
            if c:
                db.session.delete(c)
                db.session.commit()
                log_action("Suppression Client", f"Suppression du client ID : {c.id}")
                flash('Client supprimé.', 'warning')
        return redirect(url_for('clients'))
    
    clients_list = Client.query.all()
    return render_template('clients.html', active_page='clients', clients_list=clients_list)

# --- FOURNISSEURS ---
@app.route('/fournisseurs', methods=['GET', 'POST'])
def fournisseurs():
    if 'user_id' not in session: return redirect(url_for('login'))
    if request.method == 'POST':
        action = request.form.get('action')
        if action == 'add':
            nouveau = Fournisseur(nom=request.form['nom'], telephone=request.form['telephone'], adresse=request.form['adresse'])
            db.session.add(nouveau)
            db.session.commit()
            log_action("Ajout Fournisseur", f"Nouveau fournisseur : {request.form['nom']}")
            flash('Fournisseur ajouté.', 'success')
        elif action == 'delete':
            f = Fournisseur.query.get(request.form.get('id'))
            if f:
                db.session.delete(f)
                db.session.commit()
                log_action("Suppression Fournisseur", f"Suppression de {f.nom}")
                flash('Fournisseur supprimé.', 'warning')
        return redirect(url_for('fournisseurs'))
    
    fournisseurs_list = Fournisseur.query.all()
    return render_template('fournisseurs.html', active_page='fournisseurs', fournisseurs_list=fournisseurs_list)

# --- RAPPORTS COMPTABLES & RECAP ---
@app.route('/rapports')
def rapports():
    if 'user_id' not in session: return redirect(url_for('login'))
    
    rec_list = Recette.query.order_by(Recette.date.asc()).all()
    dep_list = Depense.query.order_by(Depense.date.asc()).all()
    
    journal = []
    for r in rec_list:
        journal.append({'date': r.date, 'type': 'Recette', 'desc': r.description, 'montant': r.montant, 'class': 'text-emerald-600'})
    for d in dep_list:
        journal.append({'date': d.date, 'type': 'Dépense', 'desc': d.description, 'montant': -d.montant, 'class': 'text-rose-600'})
    
    journal = sorted(journal, key=lambda x: x['date'])
    
    tot_recettes = sum(r.montant for r in rec_list)
    tot_recettes_tva = sum(r.tva_montant or 0.0 for r in rec_list)
    tot_recettes_ht = tot_recettes - tot_recettes_tva
    
    tot_depenses = sum(d.montant for d in dep_list)
    tot_depenses_tva = sum(d.tva_montant or 0.0 for d in dep_list)
    tot_depenses_ht = tot_depenses - tot_depenses_tva
    
    solde_caisse = tot_recettes - tot_depenses

    return render_template('rapports.html', 
                           active_page='rapports', 
                           journal=journal, 
                           tot_recettes=tot_recettes, 
                           tot_recettes_ht=tot_recettes_ht, 
                           tot_recettes_tva=tot_recettes_tva, 
                           tot_depenses=tot_depenses, 
                           tot_depenses_ht=tot_depenses_ht, 
                           tot_depenses_tva=tot_depenses_tva, 
                           solde_caisse=solde_caisse)

# --- EXPORTATION CSV (EXCEL BI-COMPATIBLE) ---
@app.route('/export/csv')
def export_rapports_csv():
    if 'user_id' not in session: return redirect(url_for('login'))
    
    rec_list = Recette.query.order_by(Recette.date.asc()).all()
    dep_list = Depense.query.order_by(Depense.date.asc()).all()
    
    si = StringIO()
    cw = csv.writer(si, delimiter=';') # Point-virgule pour une ouverture automatique et propre dans Excel
    
    cw.writerow(['JOURNAL GENERAL DES OPERATIONS - GENERATION AUTO'])
    cw.writerow([])
    cw.writerow(['Date', 'Nature de l\'écriture', 'Description', 'Montant (TTC)', 'TVA Déduite'])
    
    for r in rec_list:
        cw.writerow([r.date.strftime('%d/%m/%Y'), 'Recette', r.description, r.montant, r.tva_montant])
    for d in dep_list:
        cw.writerow([d.date.strftime('%d/%m/%Y'), 'Depense', d.description, -d.montant, d.tva_montant])
        
    output = make_response(si.getvalue())
    output.headers["Content-Disposition"] = "attachment; filename=journal_general_export.csv"
    output.headers["Content-type"] = "text/csv; charset=utf-8"
    return output

# --- EXPORTATION PDF ---
@app.route('/export/pdf')
def export_rapports_pdf():
    if 'user_id' not in session: return redirect(url_for('login'))
    
    rec_list = Recette.query.order_by(Recette.date.asc()).all()
    dep_list = Depense.query.order_by(Depense.date.asc()).all()
    
    tot_recettes = sum(r.montant for r in rec_list)
    tot_recettes_tva = sum(r.tva_montant or 0.0 for r in rec_list)
    tot_recettes_ht = tot_recettes - tot_recettes_tva
    
    tot_depenses = sum(d.montant for d in dep_list)
    tot_depenses_tva = sum(d.tva_montant or 0.0 for d in dep_list)
    tot_depenses_ht = tot_depenses - tot_depenses_tva
    
    solde_caisse = tot_recettes - tot_depenses

    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=30, leftMargin=30, topMargin=30, bottomMargin=30)
    story = []
    
    styles = getSampleStyleSheet()
    
    title_style = ParagraphStyle(
        'TitleStyle',
        parent=styles['Heading1'],
        fontSize=20,
        leading=24,
        textColor=colors.HexColor('#2563eb'),
        alignment=1,
        spaceAfter=20
    )
    
    h2_style = ParagraphStyle(
        'H2Style',
        parent=styles['Heading2'],
        fontSize=14,
        leading=18,
        textColor=colors.HexColor('#1e293b'),
        spaceBefore=15,
        spaceAfter=10
    )
    
    normal_style = styles['Normal']
    
    devise = session.get('devise', 'FCFA')
    def format_currency_py(value):
        if devise == 'FCFA':
            return f"{value:,.0f} FCFA"
        elif devise == 'EUR':
            return f"{value:,.2f} EUR"
        elif devise == 'USD':
            return f"${value:,.2f}"
        return f"{value:,.2f} {devise}"
    
    story.append(Paragraph("BILAN COMPTABLE SIMPLIFIE", title_style))
    story.append(Spacer(1, 10))
    
    summary_data = [
        [Paragraph("<b>ACTIF (ENTREES)</b>", normal_style), Paragraph("<b>PASSIF (SORTIES)</b>", normal_style)],
        [Paragraph(f"Total des recettes HT : {format_currency_py(tot_recettes_ht)}", normal_style), Paragraph(f"Total des depenses HT : {format_currency_py(tot_depenses_ht)}", normal_style)],
        [Paragraph(f"TVA encaissee deduite : {format_currency_py(tot_recettes_tva)}", normal_style), Paragraph(f"TVA deduite : {format_currency_py(tot_depenses_tva)}", normal_style)],
        [Paragraph(f"<b>Total Actif TTC : {format_currency_py(tot_recettes)}</b>", normal_style), Paragraph(f"<b>Total Passif TTC : {format_currency_py(tot_depenses)}</b>", normal_style)]
    ]
    
    t_summary = Table(summary_data, colWidths=[260, 260])
    t_summary.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#f8fafc')),
        ('ALIGN', (0,0), (-1,-1), 'LEFT'),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('BOTTOMPADDING', (0,0), (-1,-1), 8),
        ('TOPPADDING', (0,0), (-1,-1), 8),
        ('LINEBELOW', (0,0), (-1,0), 1, colors.HexColor('#cbd5e1')),
        ('LINEBELOW', (0,-1), (-1,-1), 1, colors.HexColor('#cbd5e1')),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor('#cbd5e1')),
    ]))
    story.append(t_summary)
    story.append(Spacer(1, 20))
    
    solde_text = f"<b>SOLDE RESTE EN CAISSE : {format_currency_py(solde_caisse)}</b>"
    solde_color = colors.HexColor('#16a34a') if solde_caisse >= 0 else colors.HexColor('#dc2626')
    solde_style = ParagraphStyle(
        'SoldeStyle',
        parent=normal_style,
        fontSize=12,
        leading=16,
        textColor=solde_color,
        alignment=2
    )
    story.append(Paragraph(solde_text, solde_style))
    story.append(Spacer(1, 20))
    
    story.append(Paragraph("Journal Chronologique General", h2_style))
    
    journal = []
    for r in rec_list:
        journal.append((r.date, 'Recette', r.description, r.montant))
    for d in dep_list:
        journal.append((d.date, 'Depense', d.description, -d.montant))
    journal = sorted(journal, key=lambda x: x[0])
    
    journal_data = [[
        Paragraph("<b>Date</b>", normal_style),
        Paragraph("<b>Nature</b>", normal_style),
        Paragraph("<b>Libelle</b>", normal_style),
        Paragraph("<b>Montant (TTC)</b>", normal_style)
    ]]
    
    for date, op_type, desc, amt in journal:
        amt_str = format_currency_py(amt)
        if amt >= 0:
            amt_p = Paragraph(f"<font color='#16a34a'><b>{amt_str}</b></font>", normal_style)
        else:
            amt_p = Paragraph(f"<font color='#dc2626'><b>{amt_str}</b></font>", normal_style)
            
        journal_data.append([
            Paragraph(date.strftime('%d/%m/%Y'), normal_style),
            Paragraph(op_type, normal_style),
            Paragraph(desc, normal_style),
            amt_p
        ])
        
    t_journal = Table(journal_data, colWidths=[70, 70, 260, 120])
    t_journal.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#f8fafc')),
        ('ALIGN', (0,0), (-1,-1), 'LEFT'),
        ('BOTTOMPADDING', (0,0), (-1,-1), 6),
        ('TOPPADDING', (0,0), (-1,-1), 6),
        ('LINEBELOW', (0,0), (-1,0), 1, colors.HexColor('#cbd5e1')),
        ('LINEBELOW', (0,1), (-1,-1), 0.5, colors.HexColor('#f1f5f9')),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor('#cbd5e1')),
    ]))
    story.append(t_journal)
    
    doc.build(story)
    
    buffer.seek(0)
    return send_file(
        buffer,
        as_attachment=True,
        download_name="rapport_general.pdf",
        mimetype="application/pdf"
    )

# --- SAUVEGARDE ET RESTAURATION ---
@app.route('/backup')
def backup_db():
    if 'user_id' not in session: return redirect(url_for('login'))
    if os.path.exists(DB_PATH):
        return send_file(DB_PATH, as_attachment=True, download_name="comptabilite_backup.db")
    flash("Fichier de base introuvable.", "danger")
    return redirect(url_for('dashboard'))

@app.route('/restore', methods=['POST'])
def restore_db():
    if 'user_id' not in session: return redirect(url_for('login'))
    if session.get('role') != 'Administrateur':
        flash("Action réservée aux administrateurs.", "danger")
        return redirect(url_for('dashboard'))
        
    file = request.files.get('backup_file')
    if file and file.filename != '':
        db.session.remove()
        db.engine.dispose()
        file.save(DB_PATH)
        flash("La base de données a été restaurée avec succès.", "success")
    else:
        flash("Fichier de restauration manquant.", "danger")
    return redirect(url_for('dashboard'))

# =========================================================================
# INITIALISATION DE LA BASE ET POPULATION DE DÉMONSTRATION
# =========================================================================

def init_db():
    with app.app_context():
        db.create_all()
        
        # Comptes par défaut
        if not Utilisateur.query.filter_by(nom="admin").first():
            db.session.add(Utilisateur(nom="admin", mot_de_passe=generate_password_hash("admin123"), role="Administrateur"))
        if not Utilisateur.query.filter_by(nom="comptable").first():
            db.session.add(Utilisateur(nom="comptable", mot_de_passe=generate_password_hash("compta123"), role="Comptable"))
            
        # Population d'exemple
        if Recette.query.count() == 0:
            db.session.add_all([
                Recette(description="Vente d'abonnements", montant=450000.0, categorie="Ventes", date=datetime.now().date() - timedelta(days=5)),
                Recette(description="Prestations de services", montant=150000.0, categorie="Prestations", date=datetime.now().date())
            ])
            db.session.add_all([
                Depense(description="Loyer Bureau Principal", montant=350000.0, categorie="Loyers", fournisseur="Agence Immobilière", date=datetime.now().date() - timedelta(days=10), recurrente=True, recurrence_frequence="Mensuelle"),
                Depense(description="Fournitures de bureau", montant=35000.0, categorie="Fournitures", fournisseur="Librairie Papeterie", date=datetime.now().date())
            ])
            db.session.add_all([
                Client(nom="ETS Jean-Marc", email="jeanmarc@gmail.com", telephone="+225 01020304", adresse="Abidjan"),
                Fournisseur(nom="Librairie Papeterie", telephone="+225 05050505", adresse="Cocody")
            ])
            
        db.session.commit()

if __name__ == '__main__':
    init_db()
    print("Application initialisée et prête.")
    app.run(debug=True, port=5000)