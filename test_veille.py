import http.client
import json
import urllib.error

import pytest

from catalogue import Catalogue
from veille import (
    ClientGitHub, QuotaEpuise, VeilleErreur, collecter, depot_github,
)

DEPOT = 'https://api.github.com/repos/o/t'
RELEASE = DEPOT + '/releases/latest'
AVIS = DEPOT + '/security-advisories'


class _Reponse:
    def __init__(self, corps, headers=None, status=200):
        self.corps = json.dumps(corps).encode() if not isinstance(corps, bytes) else corps
        self.headers = headers or {}
        self.status = status

    def read(self, n=-1):
        return self.corps if n == -1 else self.corps[:n]

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class _API:
    """Faux service GitHub : réponses par URL, appels comptés, en-têtes vus."""

    def __init__(self, reponses):
        self.reponses = dict(reponses)
        self.appels = []

    def __call__(self, requete, timeout=None):
        url = requete.full_url
        self.appels.append((url, {k.lower(): v for k, v in requete.headers.items()}))
        reponse = self.reponses.get(url)
        if reponse is None:
            raise urllib.error.HTTPError(url, 404, 'Not Found', {}, None)
        if isinstance(reponse, Exception):
            raise reponse
        if isinstance(reponse, _Reponse):
            return reponse
        if isinstance(reponse, dict) and '__http__' in reponse:
            code, entetes = reponse['__http__']
            raise urllib.error.HTTPError(url, code, 'erreur', entetes, None)
        return _Reponse(reponse, {'ETag': 'W/"' + str(abs(hash(url))) + '"'})


def _depot(licence='MIT', pousse='2026-12-01T00:00:00Z', archive=False):
    return {'license': {'spdx_id': licence} if licence else None,
            'pushed_at': pousse, 'archived': archive,
            'stargazers_count': 10, 'open_issues_count': 2}


def _release(tag='v1.2.3'):
    return {'tag_name': tag, 'published_at': '2026-11-01T00:00:00Z'}


@pytest.fixture
def cat(tmp_path):
    catalogue = Catalogue(tmp_path / 'catalogue.db')
    tool = catalogue.ajouter('Outil', 'https://github.com/o/t')
    return catalogue, tool


def _client(cat, api, **kw):
    kw.setdefault('max_requetes', 20)
    return ClientGitHub(cat, opener=api, **kw)


def _api_complete():
    return _API({DEPOT: _depot(), RELEASE: _release(), AVIS: []})


def test_full_collection_fills_empty_fields(cat):
    catalogue, tool = cat
    rapport = collecter(catalogue, _client(catalogue, _api_complete()), appliquer=True)
    row = catalogue.outil(tool)
    assert row['licence'] == 'MIT'
    assert row['version_observee'] == 'v1.2.3'
    assert row['activite'] == '2026-12-01T00:00:00Z'
    assert row['date_verification'] is not None
    assert rapport['requetes'] == 3
    assert {h['champ'] for h in catalogue.historique(tool)} == {
        'licence', 'version_observee', 'activite'}


def test_validated_data_is_never_overwritten(cat):
    catalogue, tool = cat
    catalogue.modifier(tool, licence='Apache-2.0', version_observee='v9')
    catalogue.modifier(tool, statut='valide', justification='Audité')
    rapport = collecter(catalogue, _client(catalogue, _api_complete()), appliquer=True)
    row = catalogue.outil(tool)
    assert row['licence'] == 'Apache-2.0' and row['version_observee'] == 'v9'
    champs = rapport['outils'][tool]['champs']
    assert champs['licence']['action'] == 'conserve'
    assert rapport['licences_changees'][0]['apres'] == 'MIT'


def test_existing_value_is_proposed_not_overwritten(cat):
    catalogue, tool = cat
    catalogue.modifier(tool, licence='MIT')
    rapport = collecter(catalogue, _client(catalogue, _API(
        {DEPOT: _depot('GPL-3.0'), RELEASE: _release(), AVIS: []})), appliquer=True)
    assert catalogue.outil(tool)['licence'] == 'MIT'
    assert rapport['outils'][tool]['champs']['licence']['action'] == 'propose'


def test_cache_reuses_etag_and_answers_304(cat):
    catalogue, _ = cat
    api = _api_complete()
    collecter(catalogue, _client(catalogue, api))
    assert catalogue.cache_lire(DEPOT)['statut'] == 200
    api304 = _API({url: {'__http__': (304, {})}
                   for url in (DEPOT, RELEASE, AVIS)})
    rapport = collecter(catalogue, _client(catalogue, api304))
    assert rapport['outils'][list(rapport['outils'])[0]]['mesures']['licence'] == 'MIT'
    assert all(entetes.get('if-none-match') for _, entetes in api304.appels)
    assert catalogue.cache_lire(DEPOT)['statut'] == 304


def test_primary_limit_stops_further_requests(cat):
    catalogue, _ = cat
    api = _API({DEPOT: _Reponse(_depot(), {'X-RateLimit-Remaining': '0',
                                          'X-RateLimit-Reset': '1700000000'})})
    client = _client(catalogue, api)
    rapport = collecter(catalogue, client)
    assert len(api.appels) == 1
    assert rapport['erreurs'] and 'quota' in rapport['erreurs'][0]['erreur'].lower()
    assert rapport['quota_restant'] == 0
    assert client.limite == 'primaire' and client.epuise
    assert rapport['quota_limite'] == 'primaire'
    with pytest.raises(QuotaEpuise):        # aucune requête inutile après la limite
        client.requete(DEPOT)
    assert len(api.appels) == 1


def test_secondary_limit_uses_retry_after(cat):
    catalogue, _ = cat
    api = _API({DEPOT: _Reponse(_depot(), {'X-RateLimit-Remaining': '55',
                                          'Retry-After': '30'})})
    client = _client(catalogue, api)
    rapport = collecter(catalogue, client)
    assert client.limite == 'secondaire' and client.epuise
    assert client.retry_after == 30
    assert rapport['quota_reessayer_dans_s'] == 30
    assert len(api.appels) == 1


def test_429_is_a_quota_stop(cat):
    catalogue, _ = cat
    api = _API({DEPOT: {'__http__': (429, {})}})
    client = _client(catalogue, api)
    collecter(catalogue, client)
    assert client.epuise and client.limite == 'secondaire'
    with pytest.raises(QuotaEpuise):
        client.requete(DEPOT)
    assert len(api.appels) == 1


def test_malformed_retry_after_is_ignored(cat):
    catalogue, _ = cat
    client = _client(catalogue, _API({}))
    client._lire_quota({'Retry-After': 'bientôt'})
    assert client.retry_after is None and client.epuise is False


def test_local_request_budget_stops(cat):
    catalogue, _ = cat
    api = _api_complete()
    rapport = collecter(catalogue, _client(catalogue, api, max_requetes=1))
    assert len(api.appels) == 1
    assert rapport['erreurs']
    with pytest.raises(QuotaEpuise):
        _client(catalogue, api, max_requetes=0).requete(DEPOT)


def test_source_errors_are_explicit_and_other_tools_continue(cat):
    catalogue, _ = cat
    autre = catalogue.ajouter('Autre', 'https://github.com/x/y')
    api = _API({'https://api.github.com/repos/x/y': _depot(),
                'https://api.github.com/repos/x/y/releases/latest': _release(),
                'https://api.github.com/repos/x/y/security-advisories': []})
    rapport = collecter(catalogue, _client(catalogue, api))
    assert rapport['outils'][autre]['mesures']['version_observee'] == 'v1.2.3'
    premiers = [e for e in rapport['erreurs'] if e['outil'] == 'Outil']
    assert premiers and '404' in premiers[0]['erreur']


def test_discovery_is_deduplicated_across_queries(cat):
    from urllib.parse import urlencode
    catalogue, _ = cat
    recherche = {'items': [
        {'html_url': 'https://github.com/o/t', 'full_name': 'o/t'},
        {'html_url': 'https://github.com/a/b', 'full_name': 'a/b',
         'description': 'Agent toolkit', 'stargazers_count': 50,
         'license': {'spdx_id': 'MIT'}}]}
    api = _API({DEPOT: _depot(), RELEASE: _release(), AVIS: []})
    for requete in ('topic:ai-agents', 'topic:testing'):
        api.reponses['https://api.github.com/search/repositories?'
                      + urlencode({'q': requete, 'sort': 'stars', 'order': 'desc',
                                   'per_page': 5})] = recherche
    rapport = collecter(catalogue, _client(catalogue, api), decouverte=True,
                        requetes={'agents': 'topic:ai-agents',
                                  'tests': 'topic:testing'})
    noms = [n['nom'] for n in rapport['nouveaux']]
    assert noms == ['a/b']            # o/t déjà au catalogue, a/b vu deux fois


def test_differential_between_collections(cat):
    catalogue, tool = cat
    api = _api_complete()
    premier = collecter(catalogue, _client(catalogue, api), appliquer=True)
    api2 = _API({DEPOT: _depot('Apache-2.0'), RELEASE: _release('v2.0.0'), AVIS: []})
    second = collecter(catalogue, _client(catalogue, api2))
    assert second['depuis'] == premier['date']
    evolution = second['outils'][tool]['evolution_depuis']
    assert evolution['version_observee'] == {'avant': 'v1.2.3', 'apres': 'v2.0.0'}
    assert evolution['licence'] == {'avant': 'MIT', 'apres': 'Apache-2.0'}


class _Coupee(_Reponse):
    def __init__(self, erreur):
        super().__init__({})
        self.erreur = erreur

    def read(self, n=-1):
        raise self.erreur


@pytest.mark.parametrize('erreur', [ConnectionResetError(10054, 'coupée'), http.client.IncompleteRead(b'{')])
def test_a_cut_answer_stops_one_source_only_and_is_never_a_change(cat, erreur):
    catalogue, tool = cat
    autre = catalogue.ajouter('Autre', 'https://github.com/o/autre')
    base = 'https://api.github.com/repos/o/autre'
    complet = _api_complete().reponses | {base: _depot(), base + '/releases/latest': _release(), base + '/security-advisories': []}
    collecter(catalogue, _client(catalogue, _API(complet)))
    coupe = complet | {DEPOT: _Coupee(erreur)}
    second = collecter(catalogue, _client(catalogue, _API(coupe)))
    assert second['erreurs'] and second['outils'][autre]['mesures']['licence'] == 'MIT'
    assert 'evolution_depuis' not in second['outils'][tool]       # not read is not « licence gone »
    third = collecter(catalogue, _client(catalogue, _API(complet)))
    assert 'evolution_depuis' not in third['outils'][tool]        # nor a new licence once read again


def test_malformed_api_payload_is_reported_not_crashing(cat):
    catalogue, _ = cat
    api = _API({DEPOT: []})                    # liste au lieu d'un objet dépôt
    rapport = collecter(catalogue, _client(catalogue, api))
    assert rapport['erreurs']
    assert 'invalide' in rapport['erreurs'][0]['erreur']


def test_malformed_quota_header_is_ignored(cat):
    catalogue, _ = cat
    client = _client(catalogue, _API({}))
    client._lire_quota({'X-RateLimit-Remaining': 'abc', 'X-RateLimit-Reset': 'def'})
    assert client.restant is None and client.epuise is False


def test_forbidden_source_does_not_stop_other_tools(tmp_path):
    catalogue = Catalogue(tmp_path / 'c.db')
    catalogue.ajouter('Aaa', 'https://github.com/o/bloque')   # traité en premier
    autre = catalogue.ajouter('Bbb', 'https://github.com/x/y')
    api = _API({'https://api.github.com/repos/x/y': _depot(),
                'https://api.github.com/repos/x/y/releases/latest': _release(),
                'https://api.github.com/repos/x/y/security-advisories': [],
                'https://api.github.com/repos/o/bloque': {'__http__': (403, {})}})
    client = _client(catalogue, api)
    rapport = collecter(catalogue, client)
    assert rapport['outils'][autre]['mesures']['version_observee'] == 'v1.2.3'
    assert any(e['outil'] == 'Aaa' for e in rapport['erreurs'])
    # Un 403 d'accès n'est pas une limite de quota : la collecte continue.
    assert client.epuise is False and client.limite is None


def test_not_found_spends_one_request(cat):
    catalogue, _ = cat
    api = _API({})                            # tout en 404
    collecter(catalogue, _client(catalogue, api))
    assert len(api.appels) == 1


def test_304_without_cache_is_an_explicit_error(cat):
    catalogue, _ = cat
    api = _API({DEPOT: {'__http__': (304, {})}})
    rapport = collecter(catalogue, _client(catalogue, api))
    assert rapport['erreurs'] and '304' in rapport['erreurs'][0]['erreur']


def test_token_never_appears_in_report_or_repr(cat):
    catalogue, _ = cat
    api = _API({DEPOT: {'__http__': (403, {})}})
    client = _client(catalogue, api, token='secret-token')
    rapport = collecter(catalogue, client)
    texte = json.dumps(rapport, ensure_ascii=False)
    assert 'secret-token' not in texte and 'secret-token' not in repr(client)
    assert api.appels[0][1]['authorization'] == 'Bearer secret-token'


def test_untrusted_text_is_not_interpreted(cat):
    catalogue, tool = cat
    api = _API({DEPOT: _depot(licence='<script>alert(1)</script>'),
                RELEASE: _release(), AVIS: []})
    collecter(catalogue, _client(catalogue, api), appliquer=True)
    assert catalogue.outil(tool)['licence'] == '<script>alert(1)</script>'


def test_depot_github_parsing():
    assert depot_github('https://github.com/OpenHands/OpenHands') == ('OpenHands', 'OpenHands')
    assert depot_github('https://github.com/o/t.git') == ('o', 't')
    assert depot_github('https://example.org/o/t') is None
    assert depot_github('https://github.com/features/actions') == ('features', 'actions')
