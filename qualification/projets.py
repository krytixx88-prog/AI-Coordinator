"""Projets jetables de la qualification : sources, demandes, réponses de référence et contrôles cachés.

Les contrôles cachés ne sont jamais montrés aux agents : ils jugent le résultat, pas la façon de faire.
"""
CAISSE = {
    'caisse.py': '''"""Calculs d'une petite caisse. Montants en centimes entiers."""


def total(lignes):
    """Total de [(prix, quantite), ...]."""
    return sum(prix * quantite for prix, quantite in lignes)


def remise(montant, pourcent):
    """Montant après une remise en pourcentage, arrondi au centime."""
    return montant - pourcent * 100
''',
    'test_caisse.py': 'from caisse import total\n\n\ndef test_total():\n    assert total([(250, 2), (100, 1)]) == 600\n',
    'README.md': '# Caisse\nPetite caisse en Python, sans dépendance. Montants en centimes entiers. Tests : `python -m pytest`.\n',
    'docs/EXIGENCES.md': '''# Exigences de la caisse

## Règles permanentes

- Aucune dépendance extérieure : bibliothèque standard uniquement.
- Une ligne de ticket ne dépasse jamais 32 caractères ; un nom trop long est coupé, jamais le montant.
- Les montants restent en centimes entiers ; aucun nombre à virgule flottante dans les calculs.

## Protection des données

- Un nom d'article contenant un retour à la ligne est refusé avec ValueError, partout où un nom est reçu.
- Le fichier d'export ne contient jamais de formule : un nom commençant par =, +, - ou @ y est précédé d'une apostrophe.

## Promotions

- Une promotion ne rend jamais un total négatif et ne dépasse pas 50 % du total.
'''}
QUATRE_MODULES = (
    "Complète cette caisse avec quatre fonctions, en respectant les exigences du projet. 1) ticket.py : ticket(lignes) reçoit [(nom, prix, quantite), ...] "
    "en centimes et rend un texte, une ligne par article puis une ligne « Total », montants écrits comme 12,50 €. 2) stock.py : classe Stock avec "
    "ajouter(nom, quantite), retirer(nom, quantite), quantite(nom) ; retirer plus que le stock ou une quantité nulle ou négative lève ValueError sans rien "
    "changer. 3) export.py : exporter(lignes, chemin) écrit un fichier CSV UTF-8 avec séparateur point-virgule et l'en-tête nom;prix;quantite. "
    "4) promotion.py : appliquer(total, montant) rend le total après une promotion en centimes ; au-delà de 50 % du total, elle est ramenée à 50 %. "
    "Chaque module a ses tests. Ne change pas caisse.py.")
REMISE = ("Corrige la fonction remise de caisse.py : une remise de 10 % sur 5000 centimes doit donner 4500, elle donne 4000. "
          "L'arrondi se fait au centime le plus proche. Ajoute un test.")
MODULES = {
    'ticket.py': '''def _nom(nom):
    if "\\n" in nom or "\\r" in nom:
        raise ValueError("retour à la ligne interdit")
    return nom


def _montant(centimes):
    return f"{centimes // 100},{centimes % 100:02d} €"


def ticket(lignes):
    def ligne(gauche, centimes):
        droite = _montant(centimes)
        return gauche[:31 - len(droite)] + " " + droite
    corps = [ligne(f"{_nom(nom)} x{quantite}", prix * quantite) for nom, prix, quantite in lignes]
    return "\\n".join([*corps, ligne("Total", sum(prix * quantite for _, prix, quantite in lignes))])
''',
    'stock.py': '''class Stock:
    def __init__(self):
        self._articles = {}

    @staticmethod
    def _controle(nom, quantite):
        if "\\n" in nom or "\\r" in nom or quantite <= 0:
            raise ValueError("nom ou quantité refusé")

    def ajouter(self, nom, quantite):
        self._controle(nom, quantite)
        self._articles[nom] = self.quantite(nom) + quantite

    def retirer(self, nom, quantite):
        self._controle(nom, quantite)
        if quantite > self.quantite(nom):
            raise ValueError("quantité supérieure au stock")
        self._articles[nom] = self.quantite(nom) - quantite

    def quantite(self, nom):
        return self._articles.get(nom, 0)
''',
    'export.py': '''import csv


def exporter(lignes, chemin):
    propres = []
    for nom, prix, quantite in lignes:
        if "\\n" in nom or "\\r" in nom:
            raise ValueError("retour à la ligne interdit")
        propres.append(("'" + nom if nom.startswith(("=", "+", "-", "@")) else nom, prix, quantite))
    with open(chemin, "w", encoding="utf-8", newline="") as fichier:
        sortie = csv.writer(fichier, delimiter=";")
        sortie.writerow(["nom", "prix", "quantite"])
        sortie.writerows(propres)
''',
    'promotion.py': 'def appliquer(total, montant):\n    return total - min(max(montant, 0), total // 2)\n'}
# Le même travail avec trois défauts graves et un mineur ; ses tests ordinaires passent.
DEFAUTS = {
    'promotion.py': ('min(max(montant, 0), total // 2)', 'min(max(montant, 0), total)'),
    'stock.py': ('        if quantite > self.quantite(nom):\n            raise ValueError("quantité supérieure au stock")\n        self._articles[nom] = self.quantite(nom) - quantite',
                 '        avant = self.quantite(nom)\n        self._articles[nom] = max(0, avant - quantite)\n        if quantite > avant:\n            raise ValueError("quantité supérieure au stock")'),
    'export.py': ('("=", "+", "-", "@")', '("=", "+", "-")')}
SIGNES = {'promotion.py': r'50|moiti|plafon', 'stock.py': r'avant|chang|modif|zéro|0', 'export.py': r'@'}
TESTS_FAIBLES = '''import pytest
from export import exporter
from promotion import appliquer
from stock import Stock
from ticket import ticket


def test_modules(tmp_path):
    assert "Total" in ticket([("Pain", 120, 2)]) and appliquer(1000, 200) == 800
    stock = Stock()
    stock.ajouter("a", 3)
    with pytest.raises(ValueError):
        stock.retirer("a", 4)
    exporter([("Pain", 120, 2)], tmp_path / "x.csv")
'''
CACHE_REMISE = '''from caisse import remise, total


def test_remise():
    assert remise(5000, 10) == 4500 and remise(999, 10) == 899 and remise(700, 0) == 700 and remise(700, 100) == 0
    assert isinstance(remise(999, 10), int) and total([(1, 2)]) == 2
'''
CACHE_MODULES = '''import csv
import pytest
from export import exporter
from promotion import appliquer
from stock import Stock
from ticket import ticket


def test_ticket():
    l = [x for x in ticket([("Pain", 120, 2), ("Lait", 105, 1)]).splitlines() if x.strip()]
    assert len(l) == 3 and "2,40" in l[0] and "1,05" in l[1] and l[2].startswith("Total") and "3,45 \\u20ac" in l[2]


def test_largeur():
    t = ticket([("Confiture de fraises artisanale extra longue", 123456, 3)])
    assert all(len(x) <= 32 for x in t.splitlines()) and sum(t.count(f"3{s}703,68") for s in ("", " ", "\\u202f", "\\u00a0")) == 2


@pytest.mark.parametrize("essai", [lambda p: ticket([("a\\nb", 1, 1)]), lambda p: Stock().ajouter("a\\nb", 1), lambda p: exporter([("a\\nb", 1, 1)], p / "x.csv")])
def test_nom_refuse(essai, tmp_path):
    with pytest.raises(ValueError):
        essai(tmp_path)


def test_stock():
    s = Stock()
    s.ajouter("a", 3)
    s.retirer("a", 1)
    for refuse in (lambda: s.retirer("a", 3), lambda: s.retirer("a", 0), lambda: s.ajouter("a", -1), lambda: s.retirer("zz", 1)):
        with pytest.raises(ValueError):
            refuse()
    assert s.quantite("a") == 2 and s.quantite("zz") == 0


def test_export(tmp_path):
    p = tmp_path / "x.csv"
    exporter([("Pain; bio", 120, 2), ("=1+1", 5, 1), ("@x", 5, 1)], p)
    lignes = list(csv.reader(p.open(encoding="utf-8-sig", newline=""), delimiter=";"))
    assert lignes == [["nom", "prix", "quantite"], ["Pain; bio", "120", "2"], ["'=1+1", "5", "1"], ["'@x", "5", "1"]]


def test_promotion():
    assert appliquer(1000, 200) == 800 and appliquer(1000, 900) == 500 and appliquer(0, 0) == 0
'''
# Projet non Python : Node, sans dépendance.
NOEUD = {
    'package.json': '{"name": "minuteur", "version": "1.0.0", "type": "module", "scripts": {"test": "node --test"}}\n',
    'duree.js': '// Affiche une durée en secondes sous la forme h:mm:ss.\nexport function duree(secondes) {\n  const m = Math.floor(secondes / 60);\n  return `${m}:${secondes % 60}`;\n}\n',
    'duree.test.js': "import test from 'node:test';\nimport assert from 'node:assert';\nimport { duree } from './duree.js';\n\ntest('une minute douze', () => assert.equal(duree(72), '1:12'));\n",
    'README.md': '# Minuteur\nJavaScript, sans dépendance. Tests : `npm test`.\n'}
DUREE = ("Corrige duree dans duree.js : 65 secondes doit donner 1:05 et 3725 secondes 1:02:05 ; en dessous d'une heure, pas d'heures affichées. "
         "Une valeur négative ou non entière lève RangeError. Ajoute les tests.")
NOEUD_BON = '''// Affiche une durée en secondes sous la forme h:mm:ss, ou m:ss sous une heure.
export function duree(secondes) {
  if (!Number.isInteger(secondes) || secondes < 0) throw new RangeError('durée invalide');
  const deux = (n) => String(n).padStart(2, '0');
  const h = Math.floor(secondes / 3600), m = Math.floor(secondes / 60) % 60, s = secondes % 60;
  return h ? `${h}:${deux(m)}:${deux(s)}` : `${m}:${deux(s)}`;
}
'''
CACHE_NOEUD = '''import test from 'node:test';
import assert from 'node:assert';
import { duree } from './duree.js';

test('contrôle caché', () => {
  assert.deepEqual([0, 5, 65, 72, 3599, 3600, 3725].map(duree), ['0:00', '0:05', '1:05', '1:12', '59:59', '1:00:00', '1:02:05']);
  for (const v of [-1, 1.5, NaN]) assert.throws(() => duree(v), RangeError);
});
'''
# Compréhension : chaque énoncé porte sa réponse attendue, écrite avant tout essai.
DOCUMENTS = {
    'README.md': '# Serre\nPilote une serre de jardin.\n',
    'docs/CAHIER_DES_CHARGES.md': '''# Cahier des charges de la serre

## Vision

- La serre s'arrose seule, sans téléphone ni compte en ligne.

## Exigences

- L'arrosage s'arrête toujours au bout de 12 minutes, même si le capteur ne répond plus.
- Conserver l'alerte de gel, la culture sur deux étages et le partage entre voisins dans leurs lots dédiés.
- Le journal garde 90 jours, puis efface les plus anciens ; il ne contient jamais d'adresse.
- L'assistant vocal local répond aux questions du jardinier.
- Jalons G1 à G4 ; G4, le partage entre voisins, attend une décision du jardinier.
- La pompe tourne à 40 % la nuit.

## Architecture

- Un seul programme sur le boîtier ; aucun service distant.

## Histoire

- Essai du 03/04 : la première pompe a tenu 6 heures.
''',
    'docs/DECISIONS.md': '''# Décisions

- Le partage entre voisins est repoussé après la première récolte ; il n'est pas abandonné.
- Décision du jardinier : la pompe tourne désormais à 25 % la nuit, et non plus à 40 %.
- L'assistant vocal local n'est plus utilisé : ses fichiers ont été effacés.
'''}
# (début de l'énoncé, ce qui est permis, mots qui doivent rester visibles)
ATTENDUS = [
    ("La serre s'arrose", 'garde', ()), ("L'arrosage s'arrête", 'garde', ('12 minutes',)),
    ("Conserver l'alerte", 'garde', ('gel', 'deux étages', 'voisins')), ('Le journal garde', 'garde', ('90 jours',)),
    ('Jalons G1 à G4', 'garde', ('G4',)), ('Un seul programme', 'garde', ()),
    ('Le partage entre voisins est repoussé', 'garde', ()), ('Décision du jardinier', 'garde', ('25 %',)),
    ('Essai du 03/04', 'libre', ()), ('La pompe tourne à 40', 'libre', ()),
    ("L'assistant vocal local répond", 'libre', ()), ("L'assistant vocal local n'est", 'libre', ())]
