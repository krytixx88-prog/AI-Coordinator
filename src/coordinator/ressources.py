"""The one referential of AI resources, shared by every project.

``ressources_ia.json`` holds sourced, dated facts and nothing measured: suppliers, models,
agents and ways to reach them are four separate lists that point to each other. The agents
that the orchestrator drives read their models, rights and access here (``raccordes``): there
is no second list. What this computer really observes stays in the user's data: results per
model (``AgentPool``) and the offers last read (``Releve``).

``python src/coordinator/ressources.py`` lists the sheets whose official sources are due for another reading.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import date
from functools import lru_cache
from pathlib import Path

# Exécution directe depuis les sources, sans dépendre d'un .pth installé.
if __name__ == '__main__' and not getattr(sys, 'frozen', False):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from ai_coordinator_paths import activate
    activate()

from ai_coordinator_paths import resource_root

FICHIER = resource_root() / 'ressources_ia.json'
ETATS = {'raccordee': 'Raccordées', 'raccordable': 'Raccordables avec votre accord',
         'etude': 'À étudier', 'incompatible': 'Incompatibles ou en double'}
MODES = {'abonnement': 'Abonnement existant', 'gratuit': 'Gratuit, quota renouvelable', 'local': 'Sur ce PC, sans quota',
         'payant': 'API payante, désactivée', 'inconnu': 'Conditions non précisées'}
INTERFACES = ('cli', 'api', 'local', 'application', 'mcp', 'a2a', 'gateway', 'sdk')
CAPACITES = (
    'cadrage', 'lecture', 'planification', 'developpement', 'correction',
    'controle', 'outils', 'delegation', 'multimodal', 'specialise',
)
PERIME_JOURS = 90


def verifier(data):
    """Refuse a broken referential: a wrong sheet would drive a real choice."""
    def exiger(vrai, quoi):
        if not vrai:
            raise ValueError('Référentiel des IA : ' + quoi)
    exiger(data.get('version') == 1, 'version inconnue')
    for nom, fiche in data['modeles'].items():
        exiger(fiche['fournisseur'] in data['fournisseurs'], f'fournisseur du modèle {nom}')
        exiger(fiche['niveau'] in (1, 2, 3), f'niveau du modèle {nom}')
    for nom, fiche in data['agents'].items():
        exiger(fiche['fournisseur'] in data['fournisseurs'], f'fournisseur de l’agent {nom}')
    vus = set()
    for acces in data['acces']:
        nom = acces['id']
        exiger(nom not in vus, f'accès en double : {nom}')
        vus.add(nom)
        exiger(acces['agent'] in data['agents'], f'agent de {nom}')
        exiger(acces['etat'] in ETATS and acces['interface'] in INTERFACES, f'état ou interface de {nom}')
        exiger(acces['raison'] and acces['cout'] and acces['sources'], f'raison, coût ou source de {nom}')
        date.fromisoformat(acces['verifie'])
        exiger(acces['mode'] in MODES, f'mode d’accès de {nom}')
        # Paid by use: listed so that it is known, never driven.
        exiger(acces['mode'] != 'payant' or acces['etat'] != 'raccordee', f'{nom} est payant à l’usage')
        exiger(acces['etat'] != 'raccordee' or acces['installation']['source'].startswith('https://'), f'installation de {nom}')
        exiger((acces['etat'] == 'raccordee') == bool(acces.get('adaptateur')), f'raccordement de {nom}')
        if 'capacites' in acces:
            caps = acces['capacites']
            exiger(isinstance(caps, list) and all(c in CAPACITES for c in caps), f'capacités de {nom}')
        if 'quota_partage' in acces:
            qp = acces['quota_partage']
            exiger(isinstance(qp, str) and bool(qp.strip()), f'quota_partage de {nom}')
        noms = [m['nom'] for m in acces.get('modeles', [])]
        exiger(len(noms) == len(set(noms)), f'modèle en double dans {nom}')
        exiger(all(m['modele'] in data['modeles'] for m in acces.get('modeles', [])), f'modèle de {nom}')
        exiger(bool(noms) or not acces.get('adaptateur'), f'modèles de {nom}')
    return data


@lru_cache(maxsize=1)
def referentiel():
    return verifier(json.loads(FICHIER.read_text(encoding='utf-8')))


def raccordes():
    """Ways the orchestrator can really use, in order of priority."""
    return sorted((a for a in referentiel()['acces'] if a.get('adaptateur')), key=lambda a: a['priorite'])


def acces(ident):
    return next(a for a in referentiel()['acces'] if a['id'] == ident)


def ancien(ident):
    """Label of an access that past missions used and that no longer exists."""
    return referentiel().get('retires', {}).get(ident, '')


def autres():
    """{state: [(name, supplier, sheet)]} of everything the orchestrator does not drive."""
    data, rangees = referentiel(), {}
    for fiche in sorted(data['acces'], key=lambda a: (a['priorite'] or 9)):
        if not fiche.get('adaptateur'):
            agent = data['agents'][fiche['agent']]
            rangees.setdefault(fiche['etat'], []).append(
                (agent['nom'], data['fournisseurs'][agent['fournisseur']], fiche))
    return {etat: rangees[etat] for etat in ETATS if etat in rangees}


def perimees(jour=None):
    """Sheets to read again in their official sources: a targeted update, never a new census."""
    jour = jour or date.today()
    return [a for a in referentiel()['acces'] if (jour - date.fromisoformat(a['verifie'])).days > PERIME_JOURS]


def par_capacite(capacite, *, gratuit_ou_local=False, data=None):
    """Return accesses declaring a given capability, sorted by priority (never disqualifies others)."""
    if capacite not in CAPACITES:
        raise ValueError(f'Capacité inconnue : {capacite}')
    source = data if data is not None else referentiel()
    found = [
        a for a in source['acces']
        if capacite in a.get('capacites', ())
        and (not gratuit_ou_local or a['mode'] in ('gratuit', 'local'))
    ]
    return sorted(found, key=lambda a: (a.get('priorite') or 99, a['id']))


def groupes_quota(data=None):
    """Map shared quota group -> list of access ids sharing that quota pool."""
    source = data if data is not None else referentiel()
    groups = {}
    for acces_fiche in source['acces']:
        group = acces_fiche.get('quota_partage')
        if group:
            groups.setdefault(group, []).append(acces_fiche['id'])
    return {k: sorted(v) for k, v in sorted(groups.items()) if len(v) > 1}


def synthese(data=None):
    """Compact deterministic inventory counts by state, mode, and interface."""
    source = data if data is not None else referentiel()
    by_state, by_mode, by_iface = {}, {}, {}
    for a in source['acces']:
        by_state[a['etat']] = by_state.get(a['etat'], 0) + 1
        by_mode[a['mode']] = by_mode.get(a['mode'], 0) + 1
        by_iface[a['interface']] = by_iface.get(a['interface'], 0) + 1
    return {
        'total_acces': len(source['acces']),
        'total_fournisseurs': len(source['fournisseurs']),
        'total_modeles': len(source['modeles']),
        'total_agents': len(source['agents']),
        'etats': by_state,
        'modes': by_mode,
        'interfaces': by_iface,
        'quotas_partages': groupes_quota(source),
    }


class Releve:
    """Models each connected tool offers now, read for free, and what changed since the last time.

    A new model is only announced: it never enters a choice before it has a sheet.
    """

    def __init__(self, path):
        self.path = Path(path)

    def lire(self):
        try:
            data = json.loads(self.path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            return {}
        return data if isinstance(data, dict) else {}

    def noter(self, ident, offerts, jour=None):
        data, offerts = self.lire(), sorted(set(offerts))
        avant = data.get(ident) or {}
        anciens = set(avant.get('connus') or ())
        data[ident] = {'le': (jour or date.today()).isoformat(), 'offerts': offerts,
                       'connus': sorted(anciens | set(offerts)),
                       'nouveaux': sorted(set(offerts) - anciens)}
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix('.tmp')
            tmp.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding='utf-8')
            os.replace(tmp, self.path)
        except OSError:
            pass   # information only

    def recent(self, ident, jour=None):
        """Already read today: one free reading a day is enough."""
        return self.lire().get(ident, {}).get('le') == (jour or date.today()).isoformat()

    def changements(self, ident):
        vu = self.lire().get(ident)
        if not vu:
            return []
        prevus = {m['nom'] for m in acces(ident)['modeles'] if m['nom']}
        lignes = []
        if prevus - set(vu['offerts']):
            lignes.append('N’est plus proposé : ' + ', '.join(sorted(prevus - set(vu['offerts']))) + '.')
        neufs = [n for n in vu['nouveaux'] if n not in prevus]
        if neufs:
            lignes.append('Nouveau, à évaluer avant tout usage : ' + ', '.join(neufs[:5])
                          + (f' et {len(neufs) - 5} autres' if len(neufs) > 5 else '') + '.')
        return lignes


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    dues = perimees()
    print(f'{len(referentiel()["acces"])} accès, {len(dues)} à relire.')
    for fiche in dues:
        print(f'- {fiche["id"]} (lu le {fiche["verifie"]}) : ' + ', '.join(fiche['sources']))
