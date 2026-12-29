"""Bounded public collection for the tool catalogue (lot 4).

Reads public GitHub metadata, releases and security advisories through the
official REST API (HTTPS, stdlib only). No download, no installation, no
execution of third-party code and no paid service: the anonymous API works,
an optional ``GITHUB_TOKEN`` only raises the rate limit and is never logged.

Every response is cached in the catalogue database with its ETag, requests are
capped and stopped when the API quota is exhausted, and a collection always
produces a differential report. The catalogue is only completed on explicit
``appliquer=True``, never overwritten, and never for a validated/rejected tool.
"""
from __future__ import annotations

import argparse
import http.client
import json
import os
import socket
import ssl
import sys
import urllib.error
import urllib.request
from urllib.parse import quote, urlencode, urlsplit
from pathlib import Path

# Exécution directe depuis les sources, sans dépendre d'un .pth installé.
if __name__ == '__main__' and not getattr(sys, 'frozen', False):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from ai_coordinator_paths import activate
    activate()

from catalogue import Catalogue, maintenant, url_canonique

API_DEFAUT = 'https://api.github.com'
MAX_REQUETES_DEFAUT = 30
AGENT = 'AI-Coordinator/1.0'
CHAMPS_SUIVIS = ('licence', 'version_observee', 'activite')
REQUETES_DECOUVERTE = {
    'agents': 'topic:ai-agents',
    'orchestration': 'topic:orchestration',
    'tests': 'topic:testing language:python',
    'qualite': 'topic:code-quality',
    'documentation': 'topic:documentation',
    'quotas': 'topic:rate-limiting',
}


class VeilleErreur(RuntimeError):
    """Explicit collection error; messages never contain a token or raw body."""


class QuotaEpuise(VeilleErreur):
    """The API quota or the local request budget is exhausted."""


class SourceIntrouvable(VeilleErreur):
    """The requested GitHub object does not exist (HTTP 404)."""


class AccesRefuse(VeilleErreur):
    """GitHub refused this source (HTTP 403) without an exhausted quota."""


def depot_github(url):
    """(owner, repo) for a GitHub repository URL, else None."""
    parts = urlsplit(url)
    if (parts.hostname or '').lower() not in ('github.com', 'www.github.com'):
        return None
    morceaux = [p for p in parts.path.split('/') if p]
    if len(morceaux) < 2:
        return None
    return morceaux[0], morceaux[1].removesuffix('.git')


def depot_a_lire(url):
    """Same, without GitHub's own presentation pages, which would waste a request."""
    depot = depot_github(url)
    return None if depot and depot[0].lower() == 'features' else depot


class ClientGitHub:
    """One bounded, cached request at a time against the official API."""

    def __init__(self, catalogue, api=API_DEFAUT, token=None, opener=None,
                 max_requetes=MAX_REQUETES_DEFAUT, timeout_s=20.0):
        self.catalogue = catalogue
        self.api = api.rstrip('/')
        self._token = token if token is not None else os.environ.get('GITHUB_TOKEN')
        self._opener = opener or self._ouvrir_https
        self.max_requetes = max_requetes
        self.timeout_s = timeout_s
        self.requetes = 0
        self.restant = None
        self.reinitialisation = None
        self.retry_after = None
        self.limite = None          # 'primaire' | 'secondaire' | None
        self.epuise = False

    def __repr__(self):
        return f'ClientGitHub(api={self.api!r}, requetes={self.requetes!r})'
    __str__ = __repr__

    @staticmethod
    def _ouvrir_https(request, timeout):
        import certifi
        context = ssl.create_default_context(cafile=certifi.where())
        return urllib.request.urlopen(request, timeout=timeout, context=context)

    def _lire_quota(self, headers):
        if not headers:
            return
        restant = headers.get('X-RateLimit-Remaining')
        reset = headers.get('X-RateLimit-Reset')
        retry = headers.get('Retry-After')
        try:
            if restant is not None:
                self.restant = int(restant)
                if self.restant <= 0:
                    self.epuise = True
                    self.limite = self.limite or 'primaire'
            if reset is not None:
                self.reinitialisation = int(reset)
        except (TypeError, ValueError):
            pass                    # en-tête illisible : quota partiel, pas une panne
        try:
            if retry is not None:
                self.retry_after = int(float(retry))
                self.epuise = True  # limite secondaire : attendre avant de réessayer
                self.limite = self.limite or 'secondaire'
        except (TypeError, ValueError):
            pass

    def requete(self, url):
        if self.epuise:
            raise QuotaEpuise('quota API épuisé ; réessayer après réinitialisation')
        if self.requetes >= self.max_requetes:
            raise QuotaEpuise(f'budget de {self.max_requetes} requêtes atteint')
        cache = self.catalogue.cache_lire(url)
        entetes = {'Accept': 'application/vnd.github+json', 'User-Agent': AGENT,
                   'X-GitHub-Api-Version': '2022-11-28'}
        if cache and cache.get('etag'):
            entetes['If-None-Match'] = cache['etag']
        if self._token:
            entetes['Authorization'] = 'Bearer ' + self._token
        requete = urllib.request.Request(url, headers=entetes)
        self.requetes += 1
        try:
            with self._opener(requete, timeout=self.timeout_s) as reponse:
                corps = reponse.read(2_000_001)
                if len(corps) > 2_000_000:
                    raise VeilleErreur('réponse GitHub trop longue')
                self._lire_quota(getattr(reponse, 'headers', None))
                etag = (getattr(reponse, 'headers', None) or {}).get('ETag')
                statut = getattr(reponse, 'status', 200)
        except urllib.error.HTTPError as exc:
            self._lire_quota(exc.headers)
            if exc.code == 304 and cache and cache.get('corps') is not None:
                self.catalogue.cache_ecrire(url, cache.get('etag'), 304, cache['corps'])
                return json.loads(cache['corps'])
            if exc.fp is not None:
                exc.close()
            if exc.code in (403, 429):
                # 403 couvre aussi un dépôt interdit : seule une vraie limite
                # (primaire ou secondaire) doit arrêter toute la collecte.
                if exc.code == 429 or self.epuise:
                    if self.limite is None:
                        self.limite = 'primaire' if self.restant == 0 else 'secondaire'
                    self.epuise = True
                    detail = ''
                    if self.retry_after is not None:
                        detail = f', réessayer dans {self.retry_after} s'
                    elif self.reinitialisation is not None:
                        detail = f', réinitialisation à {self.reinitialisation}'
                    raise QuotaEpuise(
                        f'quota GitHub épuisé (limite {self.limite}{detail})') from None
                raise AccesRefuse(f'accès GitHub refusé (HTTP {exc.code})') from None
            if exc.code == 404:
                self.catalogue.cache_ecrire(url, None, 404, None)
                raise SourceIntrouvable('source introuvable (HTTP 404)') from None
            raise VeilleErreur(f'erreur GitHub (HTTP {exc.code})') from None
        except (TimeoutError, socket.timeout):
            raise VeilleErreur('délai GitHub dépassé') from None
        except (OSError, http.client.HTTPException):      # injoignable, ou coupé pendant la réponse
            raise VeilleErreur('GitHub injoignable') from None
        try:
            texte = corps.decode('utf-8')
            donnees = json.loads(texte)
        except (UnicodeDecodeError, ValueError):
            raise VeilleErreur('réponse GitHub illisible') from None
        self.catalogue.cache_ecrire(url, etag, statut, texte)
        return donnees


def _mesures_depot(client, owner, repo):
    """Public measurements for one repository; each source error is explicit."""
    mesures, erreurs, sources, alertes = {}, [], [], []
    base = f'{client.api}/repos/{quote(owner)}/{quote(repo)}'
    try:
        depot = client.requete(base)
        sources.append(base)
        if not isinstance(depot, dict):
            raise VeilleErreur('réponse dépôt invalide')
        mesures.update({
            'licence': ((depot.get('license') or {}).get('spdx_id') or None),
            'activite': depot.get('pushed_at') or None,
            'archive': bool(depot.get('archived')),
            'etoiles': depot.get('stargazers_count'),
            'tickets_ouverts': depot.get('open_issues_count'),
        })
    except QuotaEpuise:
        raise
    except VeilleErreur as exc:
        # Sans dépôt lisible, la release et les avis dépenseraient le quota
        # pour la même erreur : une seule requête par outil en échec.
        erreurs.append({'source': base, 'erreur': str(exc)})
        return mesures, erreurs, sources, alertes
    try:
        release = client.requete(base + '/releases/latest')
        sources.append(base + '/releases/latest')
        if not isinstance(release, dict):
            raise VeilleErreur('réponse release invalide')
        mesures['version_observee'] = release.get('tag_name') or None
        mesures['release_publiee'] = release.get('published_at')
    except QuotaEpuise:
        raise
    except VeilleErreur as exc:
        # A repository without any release is a normal 404: version unknown.
        erreurs.append({'source': base + '/releases/latest', 'erreur': str(exc)})
    try:
        avis = client.requete(base + '/security-advisories')
        sources.append(base + '/security-advisories')
        for avis_item in avis if isinstance(avis, list) else []:
            alertes.append({'tool': f'{owner}/{repo}',
                            'id': avis_item.get('ghsa_id'),
                            'severite': avis_item.get('severity'),
                            'resume': avis_item.get('summary'),
                            'publie': avis_item.get('published_at')})
    except QuotaEpuise:
        raise
    except VeilleErreur as exc:
        erreurs.append({'source': base + '/security-advisories', 'erreur': str(exc)})
    return mesures, erreurs, sources, alertes


def _comparer(outil, mesures, appliquer, catalogue):
    champs = {}
    for champ in CHAMPS_SUIVIS:
        avant, apres = outil.get(champ), mesures.get(champ)
        if apres is None or apres == avant:
            continue
        if outil['statut'] in ('valide', 'rejete'):
            action = 'conserve'          # une décision validée n'est jamais écrasée
        elif avant:
            action = 'propose'           # valeur existante : décision humaine
        elif appliquer:
            catalogue.modifier(outil['id'], **{champ: apres,
                                              'date_verification': maintenant()})
            catalogue.journaliser(outil['id'], champ, avant, apres,
                                  outil['url_canonique'])
            action = 'rempli'
        else:
            action = 'propose'
        champs[champ] = {'avant': avant, 'apres': apres, 'action': action}
    return champs


def collecter(catalogue, client=None, decouverte=False, requetes=None,
              appliquer=False):
    """Collect public data and return a differential report.

    ``appliquer=True`` only completes empty fields of non-decided tools; every
    change is journaled. Existing values and validated tools are never changed.
    """
    client = client or ClientGitHub(catalogue)
    precedent = catalogue.derniere_collecte()
    rapport = {'date': maintenant(), 'api': client.api, 'requetes': 0,
               'quota_restant': None, 'quota_reinitialisation': None,
               'depuis': precedent['date'] if precedent else None,
               'outils': {}, 'nouveaux': [], 'licences_changees': [],
               'alertes': [], 'erreurs': []}
    for outil in catalogue.lister():
        depot = depot_a_lire(outil['url_canonique'])
        if depot is None:
            rapport['outils'][outil['id']] = {
                'nom': outil['nom'], 'depot': None,
                'erreurs': [{'source': outil['url_canonique'],
                             'erreur': 'pas une URL de dépôt GitHub'}],
                'champs': {}, 'sources': []}
            continue
        try:
            mesures, erreurs, sources, alertes = _mesures_depot(client, *depot)
        except QuotaEpuise as exc:
            rapport['erreurs'].append({'outil': outil['nom'], 'erreur': str(exc)})
            break
        champs = _comparer(outil, mesures, appliquer, catalogue)
        rapport['outils'][outil['id']] = {
            'nom': outil['nom'], 'depot': '/'.join(depot), 'mesures': mesures,
            'champs': champs, 'erreurs': erreurs, 'sources': sources}
        rapport['erreurs'].extend({'outil': outil['nom'], **e} for e in erreurs)
        rapport['alertes'].extend(alertes)
        if (outil.get('licence') and mesures.get('licence')
                and outil['licence'] != mesures['licence']):
            rapport['licences_changees'].append(
                {'outil': outil['nom'], 'avant': outil['licence'],
                 'apres': mesures['licence']})
        precedent_outil = ((precedent or {}).get('resume', {}).get('outils', {})
                           .get(outil['id'], {}).get('mesures') or {})
        evolution = {c: {'avant': precedent_outil.get(c), 'apres': mesures.get(c)}
                     for c in set(precedent_outil) & set(mesures)      # une source non lue n'est pas un changement
                     if precedent_outil.get(c) != mesures.get(c)}
        if evolution:
            rapport['outils'][outil['id']]['evolution_depuis'] = evolution

    if decouverte:
        vus = {outil['url_canonique'] for outil in catalogue.lister()}
        for categorie, requete in (requetes or REQUETES_DECOUVERTE).items():
            url = (f'{client.api}/search/repositories?'
                   + urlencode({'q': requete, 'sort': 'stars', 'order': 'desc',
                                'per_page': 5}))
            try:
                trouve = client.requete(url)
            except QuotaEpuise as exc:
                rapport['erreurs'].append({'source': url, 'erreur': str(exc)})
                break
            except VeilleErreur as exc:
                rapport['erreurs'].append({'source': url, 'erreur': str(exc)})
                continue
            for row in (trouve.get('items') or []) if isinstance(trouve, dict) else []:
                html = row.get('html_url')
                if not html:
                    continue
                canonique = url_canonique(html)
                if canonique in vus:
                    continue
                vus.add(canonique)
                candidat = {'nom': row.get('full_name') or canonique,
                            'url': canonique, 'categorie': categorie,
                            'usage': row.get('description'),
                            'etoiles': row.get('stargazers_count'),
                            'licence': ((row.get('license') or {}).get('spdx_id')
                                        or None)}
                rapport['nouveaux'].append(candidat)
                if appliquer:
                    catalogue.ajouter(candidat['nom'], canonique,
                                      categorie=categorie,
                                      usage=candidat['usage'] or None)

    rapport['requetes'] = client.requetes
    rapport['quota_restant'] = client.restant
    rapport['quota_reinitialisation'] = client.reinitialisation
    rapport['quota_limite'] = client.limite
    rapport['quota_reessayer_dans_s'] = client.retry_after
    catalogue.enregistrer_collecte(rapport)
    return rapport


def rechercher(catalogue, client, requetes, limite=5):
    """Bounded search of new public tools; writes nothing and never repeats a known tool."""
    connus = {outil['url_canonique'] for outil in catalogue.lister()}
    files, erreurs = [], []
    # Un projet archivé ou sans activité depuis un an n'est pas un candidat sérieux.
    limite_activite = f' archived:false pushed:>{int(maintenant()[:4]) - 1}{maintenant()[4:10]}'
    for besoin, requete in requetes.items():
        url = f'{client.api}/search/repositories?' + urlencode(
            {'q': requete + limite_activite, 'sort': 'stars', 'order': 'desc', 'per_page': 5})
        try:
            trouve = client.requete(url)
        except QuotaEpuise as exc:
            erreurs.append(str(exc))
            break
        except VeilleErreur as exc:
            erreurs.append(f'{besoin} : {exc}')
            continue
        files.append([(besoin, row) for row in (trouve.get('items') or []) if row.get('html_url')]
                     if isinstance(trouve, dict) else [])
    candidats = []
    # Un résultat par besoin à tour de rôle : la popularité seule ne décide pas.
    for rang in range(5):
        for file in files:
            if rang >= len(file) or len(candidats) >= limite:
                continue
            besoin, row = file[rang]
            canonique = url_canonique(row['html_url'])
            if canonique in connus:
                continue
            connus.add(canonique)
            candidats.append({'nom': row.get('full_name') or canonique, 'url': canonique,
                              'besoin': besoin, 'usage': (row.get('description') or '')[:300]})
    from toolbox import assess
    for candidat in candidats:
        try:
            mesures, echecs, sources, alertes = _mesures_depot(client, *depot_github(candidat['url']))
        except QuotaEpuise as exc:
            erreurs.append(str(exc))
            break
        candidat.update(mesures=mesures, sources=sources, evaluation=assess(mesures, alertes, echecs))
    return {'date': maintenant(), 'requetes': requetes, 'candidats': candidats, 'erreurs': erreurs}


def resume(rapport):
    """Short human lines for a collection report."""
    lignes = [f"Collecte du {rapport['date']} : {rapport['requetes']} requête(s), "
              f"quota restant {rapport['quota_restant']}"]
    if rapport.get('quota_limite'):
        lignes.append(f"Limite GitHub {rapport['quota_limite']}"
                      + (f", réessayer dans {rapport['quota_reessayer_dans_s']} s"
                         if rapport.get('quota_reessayer_dans_s') else ""))
    if rapport.get('depuis'):
        lignes.append(f"Depuis la collecte du {rapport['depuis']}")
    for outil in rapport['outils'].values():
        champs = ', '.join(f"{c}: {d['action']}" for c, d in outil.get('champs', {}).items())
        lignes.append(f"- {outil['nom']} ({outil['depot'] or 'sans dépôt'})"
                      + (f" : {champs}" if champs else " : rien de nouveau")
                      + (f" ; {len(outil['erreurs'])} erreur(s)" if outil['erreurs'] else ""))
    if rapport['licences_changees']:
        lignes.append("Licences changées : " + ', '.join(
            f"{x['outil']} {x['avant']}→{x['apres']}" for x in rapport['licences_changees']))
    if rapport['alertes']:
        lignes.append(f"Alertes de sécurité : {len(rapport['alertes'])}")
    if rapport['nouveaux']:
        lignes.append("Nouveaux candidats : " + ', '.join(x['nom'] for x in rapport['nouveaux']))
    if rapport['erreurs']:
        lignes.append(f"Erreurs : {len(rapport['erreurs'])}")
    return '\n'.join(lignes)


def main(argv=None):
    ap = argparse.ArgumentParser(description='Collecte publique bornée du catalogue d’outils.')
    ap.add_argument('--catalogue', required=True, help='chemin de la base catalogue SQLite')
    ap.add_argument('--max-requetes', type=int, default=MAX_REQUETES_DEFAUT)
    ap.add_argument('--decouverte', action='store_true', help='chercher aussi de nouveaux dépôts')
    ap.add_argument('--appliquer', action='store_true',
                    help='compléter les champs vides (jamais écraser)')
    ap.add_argument('--json', action='store_true', help='rapport JSON complet')
    args = ap.parse_args(argv)
    catalogue = Catalogue(args.catalogue)
    rapport = collecter(catalogue, ClientGitHub(catalogue, max_requetes=args.max_requetes),
                        decouverte=args.decouverte, appliquer=args.appliquer)
    print(json.dumps(rapport, ensure_ascii=False, indent=1) if args.json else resume(rapport))
    return 0


if __name__ == '__main__':
    sys.exit(main())
