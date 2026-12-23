import json

import pytest

from catalogue import Catalogue, verificateur_projets
from coordinator import Store
from framing import analyze
from framing_catalogue import catalogue_evidence

def test_project_catalogue_isolation(tmp_path):
    store = Store(tmp_path / 'state.db')
    p = store.add_project('A', 'owner/a')
    q = store.add_project('B', 'owner/b')
    cat = Catalogue(tmp_path / 'catalogue.db')
    a = cat.ajouter('Candidate', 'https://example.org/a')
    b = cat.ajouter('Other', 'https://example.org/b')
    cat.associer(a, p, verifier=verificateur_projets(store))
    cat.associer(b, q, verifier=verificateur_projets(store))
    before = cat.lister()
    evidence = catalogue_evidence(cat, p)
    assert evidence == catalogue_evidence(cat, p)
    body = json.loads(next(iter(evidence.values())))
    assert [t['nom'] for t in body['tools']] == ['Candidate']
    assert body['tools'][0]['statut'] == 'candidat'
    assert body['tools'][0]['licence'] is None
    def provider(rules, data):
        request = json.loads(data)
        assert request['sources']['S2']['text'] == next(iter(evidence.values()))
        payload = {field: [] for field in Store.FRAMING_FIELDS}
        payload.update(objective='Evaluate candidate', sources=['S2'])
        return json.dumps(payload)
    analyze(store, p, 'Evaluate tools', {'spec':'Scope'}, [], provider, catalogue=cat)
    assert store.framings(p)[0]['payload']['sources'] == list(evidence)
    assert cat.lister() == before
    assert not store.missions(p)

def test_invalid_limits_are_refused(tmp_path):
    cat = Catalogue(tmp_path / 'catalogue.db')
    for kw in ({'max_tools': 0}, {'max_tools': 101}, {'max_chars': 255},
               {'max_chars': 16001}):
        with pytest.raises(ValueError):
            catalogue_evidence(cat, 'p', **kw)


def test_unknown_project_gives_an_empty_snapshot(tmp_path):
    cat = Catalogue(tmp_path / 'catalogue.db')
    body = json.loads(next(iter(catalogue_evidence(cat, 'inconnu').values())))
    assert body['tools'] == [] and body['truncated'] is False


def test_catalogue_budget(tmp_path):
    cat = Catalogue(tmp_path / 'catalogue.db')
    for i in range(3):
        a = cat.ajouter(str(i), 'https://example.org/' + str(i), usage='x'*1000)
        cat.associer(a, 'p')
    body = json.loads(next(iter(catalogue_evidence(cat, 'p', max_tools=1).values())))
    assert len(body['tools']) == 1 and body['truncated']
    body = json.loads(next(iter(catalogue_evidence(cat, 'p', max_chars=256).values())))
    assert not body['tools'] and body['truncated']
