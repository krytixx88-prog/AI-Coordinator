"""Essais de packaging/rotation_sauvegardes.py, uniquement sur des dossiers temporaires."""
import hashlib
import importlib.util
import json
import os
import re
import sys
from pathlib import Path

import pytest

# Le paquet PyPI « packaging », déjà chargé par pytest, masquerait le dossier packaging/ du dépôt.
CHEMIN = Path(__file__).resolve().parents[1] / 'packaging' / 'rotation_sauvegardes.py'
_spec = importlib.util.spec_from_file_location('rotation_sauvegardes', CHEMIN)
rot = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rot)

ANGLAIS = ('usage:', 'error:', 'unrecognized', 'expected', 'invalid choice', 'the following', 'Traceback')


def ecrire(chemin, contenu):
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_bytes(contenu)


def installateur(dist, version, contenu=b'MZ installateur'):
    ecrire(dist / f'AI-Coordinator-{version}-Installation.exe', contenu)


def photo(racine):
    """Arborescence et contenu, pour vérifier que rien n'a changé."""
    if not racine.exists():
        return None
    return {p.relative_to(racine).as_posix(): p.read_bytes() if p.is_file() else None
            for p in sorted(racine.rglob('*'))}


def lire(dossier):
    return json.loads((dossier / 'inventaire.json').read_text(encoding='utf-8'))


@pytest.fixture
def lieux(tmp_path):
    sauvegardes, dist = tmp_path / 'sauvegardes', tmp_path / 'dist'
    sauvegardes.mkdir()
    dist.mkdir()
    return sauvegardes, dist, tmp_path / 'quarantaine'


def lancer(capsys, lieux, *args):
    s, i, q = lieux
    code = rot.main([*args, '--sauvegardes', str(s), '--installateurs', str(i), '--quarantaine', str(q)])
    sortie = capsys.readouterr()
    return code, sortie.out, sortie.err


RC9 = b'programme 1.1.0rc9'
LIB = bytes(range(256)) * 40


@pytest.fixture
def jeu(lieux):
    s, i, _ = lieux
    for v in ('1.1.0rc9', '1.1.0rc12', '1.1.0rc17', '1.1.0rc19', '1.1.0'):
        ecrire(s / f'programme-{v}' / 'AI Coordinator.exe', f'programme {v}'.encode())
    ecrire(s / 'programme-1.1.0rc9' / '_internal' / 'lib.dll', LIB)
    ecrire(s / 'avant-1.1.0rc19' / 'missions.db', b'base')
    ecrire(s / 'avant-1.1.0rc16-complements' / 'catalogue.json', b'{}')
    ecrire(s / 'divers' / 'x.txt', b'x')
    ecrire(s / 'notes.txt', 'à moi'.encode())
    for v in ('1.1.0rc9', '1.1.0rc17', '1.1.0rc19', '1.1.0'):
        installateur(i, v)
    installateur(i, '1.1.0rc12', b'')
    return lieux


def appliquer_jeu(capsys, jeu):
    code, _, err = lancer(capsys, jeu, 'appliquer', '--installee', '1.1.0rc17')
    assert code == 0, err
    [dossier] = jeu[2].iterdir()
    return dossier


def test_plan_ne_deplace_que_la_vieille_version_et_ne_touche_a_rien(jeu, capsys, tmp_path):
    s, i, q = jeu
    avant = photo(tmp_path)
    code, out, err = lancer(capsys, jeu, '--installee', '1.1.0rc17')
    assert code == 0 and err == ''
    assert photo(tmp_path) == avant and not q.exists()

    elements = {e['nom']: e for e in rot.plan(s, i, '1.1.0rc17')}
    assert [n for n, e in elements.items() if e['decision'] == rot.DEPLACER] == ['programme-1.1.0rc9']
    assert 'récentes' in elements['programme-1.1.0']['raison']
    assert 'récentes' in elements['programme-1.1.0rc19']['raison']
    assert elements['programme-1.1.0rc17']['raison'] == 'version installée'
    assert elements['programme-1.1.0rc12']['raison'] == 'installateur vide'
    assert elements['avant-1.1.0rc19']['raison'] == 'données d’avant une installation'
    assert elements['avant-1.1.0rc16-complements']['raison'] == 'compléments'
    assert elements['divers']['raison'] == 'nom inconnu'
    assert elements['notes.txt']['raison'] == 'fichier'

    taille = len(RC9) + len(LIB)
    assert elements['programme-1.1.0rc9']['taille'] == taille
    lignes = out.splitlines()
    assert len(lignes) == len(elements) + 2
    assert 'programme-1.1.0rc9 : à déplacer, 0,0 Mo, ancienne version, installateur présent' in lignes
    assert 'notes.txt : gardé, 0,0 Mo, fichier' in lignes
    assert lignes[-1] == f'Place libérée dans le dossier des sauvegardes : {rot.en_mo(taille)}'


def test_versions_comparees_comme_des_versions(jeu):
    s, i, _ = jeu
    ordre = ['1.0.0', '1.1.0a2', '1.1.0b1', '1.1.0rc9', '1.1.0rc12', '1.1.0rc17', '1.1.0rc19', '1.1.0', '1.1.1', '1.10']
    assert sorted(reversed(ordre), key=rot.cle_version) == ordre
    assert rot.cle_version('1.1') == rot.cle_version('1.1.0')
    for faux in ('v1.1', '1.1.0-rc1', '1..1', '1.1.0rc', 'rc1', '', '1.1.0RC1', '１.1', '1.1.0rc1x'):
        assert rot.cle_version(faux) is None, faux
    # Un tri alphabétique garderait rc9 parmi les deux plus récentes ; le plan le déplace.
    versions = ['1.1.0rc9', '1.1.0rc12', '1.1.0rc17', '1.1.0rc19', '1.1.0']
    assert '1.1.0rc9' in sorted(versions)[-2:]
    elements = {e['nom']: e for e in rot.plan(s, i, '1.1.0')}
    assert elements['programme-1.1.0rc9']['decision'] == rot.DEPLACER


def test_nom_au_format_inconnu_garde(lieux):
    s, i, _ = lieux
    for nom in ('programme-1.0.0-copie', 'programme-v0.9'):
        ecrire(s / nom / 'a.txt', b'a')
        installateur(i, nom.removeprefix('programme-'))
    for e in rot.plan(s, i):
        assert e['decision'] == rot.GARDE and 'nom inconnu' in e['raison']


def test_appliquer_puis_rendre(jeu, capsys):
    s, i, q = jeu
    avant, dist_avant = photo(s), photo(i)
    dossier = appliquer_jeu(capsys, jeu)
    assert re.fullmatch(r'sauvegardes-\d{4}-\d{2}-\d{2}-\d{6}', dossier.name)
    assert sorted(p.name for p in dossier.iterdir()) == ['inventaire.json', 'programme-1.1.0rc9']
    inventaire = lire(dossier)
    assert inventaire['etat'] == 'déplacé' and inventaire['date']
    assert Path(inventaire['origine']) == s and Path(inventaire['origine']).is_absolute()
    [element] = inventaire['elements']
    assert element['nom'] == 'programme-1.1.0rc9'
    fichiers = {f['chemin']: f for f in element['fichiers']}
    assert set(fichiers) == {'AI Coordinator.exe', '_internal/lib.dll'}
    for relatif, f in fichiers.items():
        contenu = (dossier / 'programme-1.1.0rc9' / relatif).read_bytes()
        assert f['taille'] == len(contenu) and f['sha256'] == hashlib.sha256(contenu).hexdigest()
    assert element['taille'] == len(RC9) + len(LIB)
    assert photo(s) == {k: v for k, v in avant.items() if not k.startswith('programme-1.1.0rc9')}
    assert photo(i) == dist_avant

    code, out, _ = lancer(capsys, jeu, 'appliquer', '--installee', '1.1.0rc17')    # action répétée
    assert code == 0 and 'Rien à déplacer' in out and len(list(q.iterdir())) == 1

    code, out, err = lancer(capsys, jeu, 'rendre', str(dossier))
    assert code == 0, err
    assert photo(s) == avant
    assert lire(dossier)['etat'] == 'rendu'
    assert [p.name for p in dossier.iterdir()] == ['inventaire.json']

    code, _, err = lancer(capsys, jeu, 'rendre', str(dossier))                     # déjà rendu
    assert code == 1 and 'rendu' in err and photo(s) == avant


def test_echec_au_deuxieme_deplacement_annule_tout(lieux, capsys, monkeypatch):
    s, i, q = lieux
    for v in ('1.0.0', '1.0.1', '1.1.0rc19', '1.1.0'):
        ecrire(s / f'programme-{v}' / 'AI Coordinator.exe', v.encode())
        installateur(i, v)
    avant = photo(s)
    vrai, appels = os.rename, []

    def renommer(source, cible):
        appels.append(source)
        if len(appels) == 2:
            raise PermissionError(13, 'Accès refusé (essai)', str(source))
        vrai(source, cible)

    monkeypatch.setattr(os, 'rename', renommer)
    code, _, err = lancer(capsys, lieux, 'appliquer', '--installee', '1.1.0')
    assert code == 1
    assert len(appels) == 3                   # deux déplacements tentés, un retour
    assert photo(s) == avant
    [dossier] = q.iterdir()
    assert [p.name for p in dossier.iterdir()] == ['inventaire.json']
    assert lire(dossier)['etat'] == 'annulé'
    assert 'impossible' in err and 'revenus à leur place' in err and 'annulé' in err
    assert not any(mot in err for mot in ANGLAIS)

    monkeypatch.setattr(os, 'rename', vrai)
    code, _, err = lancer(capsys, lieux, 'rendre', str(dossier))
    assert code == 1 and 'annulé' in err and photo(s) == avant


def modifier(dossier, s):
    f = dossier / 'programme-1.1.0rc9' / 'AI Coordinator.exe'
    f.write_bytes(f.read_bytes()[:-1] + b'X')        # même taille, autre contenu
    return 'empreinte'


def deja_present(dossier, s):
    (s / 'programme-1.1.0rc9').mkdir()
    return 'existe déjà'


def en_trop(dossier, s):
    ecrire(dossier / 'programme-1.1.0rc9' / 'intrus.txt', b'x')
    return 'en trop'


def manquant(dossier, s):
    os.rename(dossier / 'programme-1.1.0rc9' / 'AI Coordinator.exe', dossier / 'ailleurs.exe')
    return 'manquant'


@pytest.mark.parametrize('abimer', [modifier, deja_present, en_trop, manquant])
def test_rendre_refuse_au_moindre_ecart(jeu, capsys, abimer):
    s = jeu[0]
    dossier = appliquer_jeu(capsys, jeu)
    attendu = abimer(dossier, s)
    avant_q, avant_s = photo(dossier), photo(s)
    code, out, err = lancer(capsys, jeu, 'rendre', str(dossier))
    assert code == 1
    assert attendu in err and 'programme-1.1.0rc9' in err and 'Rien n’a bougé' in err
    assert photo(dossier) == avant_q and photo(s) == avant_s
    assert lire(dossier)['etat'] == 'déplacé'


def test_rendre_refuse_un_inventaire_abime_ou_absent(jeu, capsys, tmp_path):
    dossier = appliquer_jeu(capsys, jeu)
    inventaire = lire(dossier)
    inventaire['elements'][0]['nom'] = '../programme-1.1.0rc9'
    (dossier / 'inventaire.json').write_text(json.dumps(inventaire), encoding='utf-8')
    avant = photo(dossier)
    code, _, err = lancer(capsys, jeu, 'rendre', str(dossier))
    assert code == 1 and 'abîmé' in err and photo(dossier) == avant
    vide = tmp_path / 'vide'
    vide.mkdir()
    code, _, err = lancer(capsys, jeu, 'rendre', str(vide))
    assert code == 1 and 'Aucun inventaire' in err


def test_rien_a_deplacer(lieux, capsys, tmp_path):
    s, i, q = lieux
    code, out, err = lancer(capsys, lieux, 'appliquer', '--installee', '1.1.0')            # dossier vide
    assert code == 0 and err == '' and 'Rien à déplacer' in out and not q.exists()
    code, out, _ = lancer(capsys, lieux)
    assert code == 0 and out.splitlines()[-1] == 'Place libérée dans le dossier des sauvegardes : 0,0 Mo'

    for v in ('1.0.0', '1.1.0rc19', '1.1.0'):
        ecrire(s / f'programme-{v}' / 'AI Coordinator.exe', b'a')
    installateur(i, '1.1.0rc19')
    code, out, _ = lancer(capsys, lieux, 'appliquer', '--installee', '1.1.0')
    assert code == 0 and 'installateur absent' in out and 'Rien à déplacer' in out and not q.exists()

    elements = {e['nom']: e for e in rot.plan(s, tmp_path / 'pas-de-dist')}
    assert elements['programme-1.0.0']['raison'] == 'installateur absent'


def test_quarantaine_sur_un_autre_disque_refusee(jeu, capsys, monkeypatch):
    s, _, q = jeu
    avant = photo(s)
    monkeypatch.setattr(rot, 'meme_disque', lambda a, b: False)
    code, _, err = lancer(capsys, jeu, 'appliquer', '--installee', '1.1.0rc17')
    assert code == 1 and 'même disque' in err and photo(s) == avant and not q.exists()


def lier(lien, cible):
    try:
        os.symlink(cible, lien, target_is_directory=True)
    except (OSError, NotImplementedError) as e:
        pytest.skip(f'lien symbolique refusé par le système : {e}')


def joindre(lien, cible):
    if sys.platform != 'win32':
        pytest.skip('les jonctions n’existent que sous Windows')
    import _winapi
    try:
        _winapi.CreateJunction(str(cible), str(lien))
    except OSError as e:
        pytest.skip(f'jonction refusée par le système : {e}')


@pytest.mark.parametrize('creer', [lier, joindre], ids=['lien', 'jonction'])
def test_lien_ou_jonction_jamais_suivi_ni_deplace(lieux, capsys, tmp_path, creer):
    s, i, q = lieux
    cible = tmp_path / 'cible'
    ecrire(cible / 'precieux.txt', b'garder' * 1000)
    for v in ('1.1.0rc19', '1.1.0'):
        ecrire(s / f'programme-{v}' / 'AI Coordinator.exe', b'a')
    for v in ('1.0.0', '1.0.1', '1.1.0rc19', '1.1.0'):
        installateur(i, v)
    creer(s / 'programme-1.0.0', cible)
    ecrire(s / 'programme-1.0.1' / 'AI Coordinator.exe', b'a')
    creer(s / 'programme-1.0.1' / 'interne', cible)

    elements = {e['nom']: e for e in rot.plan(s, i)}
    assert elements['programme-1.0.0']['decision'] == rot.GARDE
    assert elements['programme-1.0.0']['raison'] == 'lien ou jonction'
    assert elements['programme-1.0.1']['decision'] == rot.GARDE
    assert elements['programme-1.0.1']['raison'] == 'contient un lien'
    assert elements['programme-1.0.1']['taille'] == 1          # la cible n'est pas mesurée
    code, out, err = lancer(capsys, lieux, 'appliquer', '--installee', '1.1.0')
    assert code == 0, err
    assert 'Rien à déplacer' in out and not q.exists()
    assert photo(cible) == {'precieux.txt': b'garder' * 1000}
    assert os.path.lexists(s / 'programme-1.0.0') and os.path.lexists(s / 'programme-1.0.1' / 'interne')


@pytest.mark.parametrize('args, attendu', [
    (['--inconnu'], 'argument inconnu : --inconnu'),
    (['effacer'], 'commande inconnue : effacer'),
    (['rendre'], 'rendre attend le dossier'),
    (['appliquer', 'en-trop'], 'trop d’arguments'),
    (['--installee', 'abc'], 'version installée illisible : abc'),
    (['--installee', ''], 'attend une valeur non vide'),
])
def test_erreurs_d_utilisation_en_francais(lieux, capsys, args, attendu):
    avant = photo(lieux[0].parent)
    code, out, err = lancer(capsys, lieux, *args)
    assert code == 2 and out == ''
    assert attendu in err and 'Erreur d’utilisation' in err
    assert not any(mot in err for mot in ANGLAIS)
    assert photo(lieux[0].parent) == avant


def test_option_sans_valeur_et_dossier_absent(lieux, capsys, tmp_path):
    s, i, q = lieux
    code = rot.main(['--sauvegardes', str(s), '--installateurs', str(i), '--quarantaine', str(q), '--installee'])
    err = capsys.readouterr().err
    assert code == 2 and 'l’option --installee attend une valeur' in err
    assert not any(mot in err for mot in ANGLAIS)

    absent = tmp_path / 'absent'
    for commande in ([], ['appliquer', '--installee', '1.1.0']):
        code = rot.main([*commande, '--sauvegardes', str(absent), '--installateurs', str(i), '--quarantaine', str(q)])
        err = capsys.readouterr().err
        assert code == 1 and 'Dossier des sauvegardes introuvable' in err
        assert not any(mot in err for mot in ANGLAIS)
    assert not absent.exists() and not q.exists()


def test_appliquer_sans_installee_refuse_sans_rien_creer(jeu, capsys, tmp_path):
    avant = photo(tmp_path)
    code, out, err = lancer(capsys, jeu, 'appliquer')
    assert code == 2 and out == '' and '--installee' in err and 'Erreur d’utilisation' in err
    assert not any(mot in err for mot in ANGLAIS)
    assert photo(tmp_path) == avant and not jeu[2].exists()
    vide = tmp_path / 'autre'
    vide.mkdir()
    code = rot.main(['appliquer', '--sauvegardes', str(vide), '--quarantaine', str(tmp_path / 'q2')])
    assert code == 2 and not (tmp_path / 'q2').exists()
    assert '--installee' in capsys.readouterr().err


def test_plan_sans_installee_ne_deplace_rien(jeu, capsys, tmp_path):
    s, i, q = jeu
    avant = photo(tmp_path)
    code, out, err = lancer(capsys, jeu)
    assert code == 0 and err == '' and 'à déplacer,' not in out and ': à déplacer' not in out
    elements = {e['nom']: e for e in rot.plan(s, i)}
    assert all(e['decision'] == rot.GARDE for e in elements.values())
    assert 'version installée inconnue' in elements['programme-1.1.0rc9']['raison']
    assert '--installee' in elements['programme-1.1.0rc9']['raison']
    assert photo(tmp_path) == avant and not q.exists()


@pytest.mark.parametrize('contenu', [None, 'donnees', 'vide'])
def test_dossier_sans_executable_garde_et_sans_place_recente(lieux, capsys, contenu):
    s, i, q = lieux
    for v in ('1.0.0', '1.1.0rc19', '1.1.0'):
        ecrire(s / f'programme-{v}' / 'AI Coordinator.exe', v.encode())
        installateur(i, v)
    faux = s / 'programme-1.2.0'
    faux.mkdir()
    if contenu == 'donnees':
        ecrire(faux / 'donnees.db', b'x')
    elif contenu == 'vide':
        ecrire(faux / 'AI Coordinator.exe', b'')
    installateur(i, '1.2.0')
    elements = {e['nom']: e for e in rot.plan(s, i, '1.1.0rc19')}
    assert elements['programme-1.2.0']['decision'] == rot.GARDE
    assert 'AI Coordinator.exe' in elements['programme-1.2.0']['raison']
    assert 'récentes' in elements['programme-1.1.0']['raison']
    assert 'récentes' in elements['programme-1.1.0rc19']['raison']
    assert elements['programme-1.0.0']['decision'] == rot.DEPLACER
    code, _, err = lancer(capsys, lieux, 'appliquer', '--installee', '1.1.0rc19')
    assert code == 0, err
    assert (s / 'programme-1.2.0').is_dir() and not (s / 'programme-1.0.0').exists()


def test_dossier_illisible_sans_executable_sans_place_recente(tmp_path, monkeypatch):
    # Un seul essai : le cas sans exécutable échoue sans la correction ; le cas avec exécutable sert de témoin.
    vrai = rot.parcourir

    def parcourir(racine):                    # sous-dossier dont la lecture est refusée
        if Path(racine).name == 'programme-1.0.0':
            raise PermissionError(13, 'Accès refusé')
        return vrai(racine)

    monkeypatch.setattr(rot, 'parcourir', parcourir)
    for avec_executable in (False, True):
        s, i = tmp_path / f'cas-{avec_executable}' / 'sauvegardes', tmp_path / f'cas-{avec_executable}' / 'dist'
        for v in ('1.0.0rc9', '1.0.0rc12'):
            ecrire(s / f'programme-{v}' / 'AI Coordinator.exe', v.encode())
            installateur(i, v)
        ecrire(s / 'programme-1.0.0' / 'illisible' / 'donnees.db', b'x')
        if avec_executable:
            ecrire(s / 'programme-1.0.0' / 'AI Coordinator.exe', b'programme 1.0.0')
        installateur(i, '1.0.0')
        elements = {e['nom']: e for e in rot.plan(s, i, '1.0.0rc12')}
        assert elements['programme-1.0.0']['decision'] == rot.GARDE
        assert 'contenu illisible' in elements['programme-1.0.0']['raison']
        if avec_executable:                   # vraie copie : elle garde sa place parmi les récentes
            assert elements['programme-1.0.0rc9']['decision'] == rot.DEPLACER
        else:
            assert elements['programme-1.0.0rc9']['decision'] == rot.GARDE
            assert 'récentes' in elements['programme-1.0.0rc9']['raison']


def test_executable_disparu_avant_le_deplacement(lieux):
    s, _, _ = lieux
    ecrire(s / 'programme-1.0.0' / 'AI Coordinator.exe', b'x')
    assert rot.inventorier(s / 'programme-1.0.0')['nom'] == 'programme-1.0.0'
    os.rename(s / 'programme-1.0.0' / 'AI Coordinator.exe', s / 'programme-1.0.0' / 'autre.exe')
    avant = photo(s)
    with pytest.raises(rot.Echec, match='Rien n’a été déplacé'):
        rot.inventorier(s / 'programme-1.0.0')
    assert photo(s) == avant


def test_inventaire_tmp_preexistant_lie_physiquement_reste_intact(jeu, capsys):
    s = jeu[0]
    avant = photo(s)
    dossier = appliquer_jeu(capsys, jeu)
    piege = dossier / 'inventaire.json.tmp'
    try:
        os.link(s / 'notes.txt', piege)
    except (OSError, NotImplementedError):
        piege.write_bytes('à moi'.encode())   # sans lien physique : un fichier préexistant ne doit pas non plus être écrasé
    code, _, err = lancer(capsys, jeu, 'rendre', str(dossier))
    assert code == 0, err
    assert (s / 'notes.txt').read_bytes() == 'à moi'.encode()
    assert piege.read_bytes() == 'à moi'.encode()
    assert photo(s) == avant
    assert lire(dossier)['etat'] == 'rendu'


class Coupure(BaseException):
    """Arrêt brutal simulé : deplacer ne l'intercepte pas."""


def test_retour_interrompu_puis_repris(lieux, capsys, monkeypatch):
    s, i, q = lieux
    for v in ('1.1.0rc9', '1.1.0rc12', '1.1.0rc19', '1.1.0'):
        ecrire(s / f'programme-{v}' / 'AI Coordinator.exe', f'programme {v}'.encode())
        installateur(i, v)
    ecrire(s / 'programme-1.1.0rc9' / '_internal' / 'lib.dll', LIB)
    avant = photo(s)
    code, _, err = lancer(capsys, lieux, 'appliquer', '--installee', '1.1.0')
    assert code == 0, err
    [dossier] = q.iterdir()
    assert {e['nom'] for e in lire(dossier)['elements']} == {'programme-1.1.0rc9', 'programme-1.1.0rc12'}

    vrai, appels = os.rename, []

    def renommer(source, cible):
        appels.append(source)
        if len(appels) == 2:
            raise Coupure()
        vrai(source, cible)

    monkeypatch.setattr(os, 'rename', renommer)
    with pytest.raises(Coupure):
        rot.main(['rendre', str(dossier)])
    monkeypatch.setattr(os, 'rename', vrai)
    capsys.readouterr()
    assert lire(dossier)['etat'] == 'retour en cours'
    [revenu] = [n for n in ('programme-1.1.0rc9', 'programme-1.1.0rc12') if (s / n).exists()]

    code, out, err = lancer(capsys, lieux, 'rendre', str(dossier))
    assert code == 0, err
    assert photo(s) == avant
    assert lire(dossier)['etat'] == 'rendu'
    assert [p.name for p in dossier.iterdir()] == ['inventaire.json']
    assert 'Déjà revenus' in out and revenu in out


def test_retour_interrompu_avec_element_revenu_modifie_refuse(lieux, capsys, monkeypatch):
    s, i, q = lieux
    for v in ('1.1.0rc9', '1.1.0rc12', '1.1.0rc19', '1.1.0'):
        ecrire(s / f'programme-{v}' / 'AI Coordinator.exe', f'programme {v}'.encode())
        installateur(i, v)
    code, _, err = lancer(capsys, lieux, 'appliquer', '--installee', '1.1.0')
    assert code == 0, err
    [dossier] = q.iterdir()
    vrai, appels = os.rename, []

    def renommer(source, cible):
        appels.append(source)
        if len(appels) == 2:
            raise Coupure()
        vrai(source, cible)

    monkeypatch.setattr(os, 'rename', renommer)
    with pytest.raises(Coupure):
        rot.main(['rendre', str(dossier)])
    monkeypatch.setattr(os, 'rename', vrai)
    capsys.readouterr()
    [revenu] = [n for n in ('programme-1.1.0rc9', 'programme-1.1.0rc12') if (s / n).exists()]
    ecrire(s / revenu / 'intrus.txt', b'x')
    avant_s, avant_q = photo(s), photo(dossier)
    code, _, err = lancer(capsys, lieux, 'rendre', str(dossier))
    assert code == 1 and 'Rien n’a bougé' in err and revenu in err and 'en trop' in err
    assert photo(s) == avant_s and photo(dossier) == avant_q
    assert lire(dossier)['etat'] == 'retour en cours'


def test_double_interruption_element_jamais_parti_modifie_refuse(lieux, capsys, monkeypatch):
    # « appliquer » coupé avant le troisième déplacement, puis « rendre » coupé avant son deuxième.
    s, i, q = lieux
    for v in ('1.0.0', '1.0.1', '1.0.2', '1.0.3', '1.0.4'):
        ecrire(s / f'programme-{v}' / 'AI Coordinator.exe', f'programme {v}'.encode())
        installateur(i, v)
    vrai = os.rename

    def couper_au(rang):
        appels = []

        def renommer(source, cible):
            appels.append(source)
            if len(appels) == rang:
                raise Coupure()
            vrai(source, cible)
        return renommer

    monkeypatch.setattr(os, 'rename', couper_au(3))
    with pytest.raises(Coupure):
        lancer(capsys, lieux, 'appliquer', '--installee', '1.0.4')
    [dossier] = q.iterdir()
    monkeypatch.setattr(os, 'rename', couper_au(2))
    with pytest.raises(Coupure):
        lancer(capsys, lieux, 'rendre', str(dossier))
    monkeypatch.setattr(os, 'rename', vrai)
    capsys.readouterr()
    assert (s / 'programme-1.0.2').is_dir() and (dossier / 'programme-1.0.1').is_dir()

    ecrire(s / 'programme-1.0.2' / 'intrus.txt', b'x')   # copie restée sur place, modifiée
    avant_s, avant_q = photo(s), photo(dossier)
    code, _, err = lancer(capsys, lieux, 'rendre', str(dossier))
    assert code == 1 and 'Rien n’a bougé' in err and 'programme-1.0.2' in err and 'en trop' in err
    assert photo(s) == avant_s and photo(dossier) == avant_q
    assert lire(dossier)['etat'] == 'retour en cours'

    os.rename(s / 'programme-1.0.2' / 'intrus.txt', dossier.parent / 'intrus.txt')   # écart levé : la reprise aboutit
    code, out, err = lancer(capsys, lieux, 'rendre', str(dossier))
    assert code == 0, err
    assert lire(dossier)['etat'] == 'rendu' and 'programme-1.0.2' in out
    assert all((s / f'programme-{v}').is_dir() for v in ('1.0.0', '1.0.1', '1.0.2'))


@pytest.mark.parametrize('nom', ['divers', 'avant-1.1.0rc19'])
def test_inventaire_citant_un_element_hors_programme_abime(jeu, capsys, nom):
    s = jeu[0]
    dossier = appliquer_jeu(capsys, jeu)
    inventaire = lire(dossier)
    inventaire['elements'].append({'nom': nom, 'taille': 1,
                                   'fichiers': [{'chemin': 'x.txt', 'taille': 1, 'sha256': '0' * 64}]})
    (dossier / 'inventaire.json').write_text(json.dumps(inventaire, ensure_ascii=False), encoding='utf-8')
    avant_q, avant_s = photo(dossier), photo(s)
    code, _, err = lancer(capsys, jeu, 'rendre', str(dossier))
    assert code == 1 and 'abîmé' in err
    assert photo(dossier) == avant_q and photo(s) == avant_s


def test_aide_en_francais(capsys):
    assert rot.main(['--aide']) == 0
    assert capsys.readouterr().out.startswith('Usage : python packaging/rotation_sauvegardes.py')


def test_aucun_appel_de_suppression():
    source = CHEMIN.read_text(encoding='utf-8')
    assert not re.search(r'\b(unlink|rmdir|rmtree|remove|removedirs|shutil|truncate)\b', source)
