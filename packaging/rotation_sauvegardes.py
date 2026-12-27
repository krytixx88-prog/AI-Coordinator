"""Rotation réversible des copies d'anciens programmes dans ~/.ai-coordinator/sauvegardes.

Sans commande, montre le plan. « appliquer » met en quarantaine par simple renommage, « rendre » remet tout en place.
Rien n'est jamais effacé : la place n'est rendue au disque qu'une fois la quarantaine vidée par l'utilisateur.
Bibliothèque standard de Python 3.12 seulement.
"""
import argparse
import hashlib
import json
import os
import re
import stat
import sys
import tempfile
from datetime import datetime
from pathlib import Path

MO = 1024 * 1024                      # comme l'Explorateur Windows
GARDEES = 2                           # versions les plus récentes toujours gardées
INVENTAIRE = 'inventaire.json'
PREFIXE = 'programme-'
EXECUTABLE = 'AI Coordinator.exe'     # packaging/ai_coordinator.spec, packaging/installateur.iss
GARDE, DEPLACER = 'gardé', 'à déplacer'
EN_COURS, DEPLACE, ANNULE, RENDU = 'en cours', 'déplacé', 'annulé', 'rendu'
RETOUR_EN_COURS = 'retour en cours'   # publié par « rendre » avant son premier déplacement
VERSION = re.compile(r'([0-9]+(?:\.[0-9]+)*)(?:(a|b|rc)([0-9]+))?')
RANG = {'a': 0, 'b': 1, 'rc': 2}
FINALE = 3
DEPOT = Path(__file__).resolve().parent.parent

AIDE = """Usage : python packaging/rotation_sauvegardes.py [appliquer | rendre <dossier>] [options]

Sans commande : affiche le plan, sans rien créer, déplacer ni écrire.
  appliquer            met en quarantaine les anciens programmes prévus par le plan ; exige --installee
  rendre <dossier>     remet à leur place les éléments d'un dossier de quarantaine

Options :
  --sauvegardes D      dossier des sauvegardes (défaut : ~/.ai-coordinator/sauvegardes)
  --installateurs D    dossier des installateurs (défaut : dist/ à la racine du dépôt)
  --quarantaine D      dossier de quarantaine (défaut : ~/.ai-coordinator/quarantaine)
  --installee V        version installée, toujours gardée (exemple : 1.1.0rc19) ; obligatoire pour appliquer,
                       sans elle le plan n'annonce aucun déplacement
  -h, --aide           affiche cette aide

Rien n'est jamais supprimé : la place n'est rendue au disque qu'une fois la quarantaine vidée par vous."""


class Usage(Exception):
    """Erreur d'utilisation : code 2."""


class Echec(Exception):
    """Échec d'exécution : code 1."""


def cle_version(texte):
    """Clé de tri d'une version (1.1 = 1.1.0 ; a < b < rc < finale), ou None si le format n'est pas reconnu."""
    m = VERSION.fullmatch(texte or '')
    if not m:
        return None
    nombres = [int(n) for n in m[1].split('.')]
    while nombres and nombres[-1] == 0:
        nombres.pop()
    return tuple(nombres), RANG.get(m[2], FINALE), int(m[3] or 0)


def en_mo(octets):
    return 'taille inconnue' if octets is None else f'{octets / MO:.1f}'.replace('.', ',') + ' Mo'


def texte_os(erreur):
    """Une erreur système, lisible, sans trace Python."""
    texte = erreur.strerror or str(erreur) or type(erreur).__name__
    return f'{texte} : {erreur.filename}' if erreur.filename else texte


def est_lien(chemin, st):
    """Lien symbolique, jonction ou autre point d'analyse Windows : jamais suivi."""
    return bool(stat.S_ISLNK(st.st_mode)
                or getattr(st, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
                or Path(chemin).is_junction())


def parcourir(racine):
    """Fichiers d'un dossier réel, sans jamais suivre de lien (os.walk descendrait dans les jonctions).

    Renvoie ({chemin relatif: (Path, taille)}, [chemins relatifs des liens ou éléments spéciaux]).
    OSError si une partie est illisible : un échec n'est jamais pris pour un dossier vide."""
    racine = Path(racine)
    fichiers, liens, pile = {}, [], [racine]
    while pile:
        dossier = pile.pop()
        with os.scandir(dossier) as entrees:
            for entree in entrees:
                chemin = Path(entree.path)
                st = os.lstat(chemin)
                relatif = chemin.relative_to(racine).as_posix()
                if est_lien(chemin, st) or not (stat.S_ISDIR(st.st_mode) or stat.S_ISREG(st.st_mode)):
                    liens.append(relatif)
                elif stat.S_ISDIR(st.st_mode):
                    pile.append(chemin)
                else:
                    fichiers[relatif] = (chemin, st.st_size)
    return fichiers, liens


def empreinte(chemin):
    h = hashlib.sha256()
    with open(chemin, 'rb') as f:
        while bloc := f.read(MO):
            h.update(bloc)
    return h.hexdigest()


def manque_installateur(installateurs, version):
    """Raison de garder un programme faute d'installateur utilisable, ou None si l'installateur est là."""
    chemin = Path(installateurs) / f'AI-Coordinator-{version}-Installation.exe'
    try:
        st = os.lstat(chemin)
    except (FileNotFoundError, NotADirectoryError):
        return 'installateur absent'
    except OSError as e:
        return f'installateur illisible ({texte_os(e)})'
    if est_lien(chemin, st) or not stat.S_ISREG(st.st_mode):
        return 'installateur qui n’est pas un fichier ordinaire'
    if st.st_size == 0:
        return 'installateur vide'
    return None


def executable_present(fichiers):
    """Vrai si la racine d'une copie contient un fichier ordinaire non vide « AI Coordinator.exe »."""
    return EXECUTABLE in fichiers and fichiers[EXECUTABLE][1] > 0


def executable_a_la_racine(dossier):
    """Même règle, vérifiée directement quand le reste du dossier est illisible ; faux au moindre doute."""
    chemin = Path(dossier) / EXECUTABLE
    try:
        st = os.lstat(chemin)
    except OSError:
        return False
    return not est_lien(chemin, st) and stat.S_ISREG(st.st_mode) and st.st_size > 0


def plan(sauvegardes, installateurs, installee=None):
    """Éléments de premier niveau du dossier des sauvegardes, triés par nom : dicts nom, decision, taille, raison.

    Ne crée, ne déplace et n'écrit rien. OSError si le dossier lui-même ne peut pas être lu."""
    sauvegardes = Path(sauvegardes)
    gardee = cle_version(installee) if installee else None
    with os.scandir(sauvegardes) as entrees:
        noms = sorted(e.name for e in entrees)
    elements, programmes = [], []
    for nom in noms:
        chemin = sauvegardes / nom
        element = {'nom': nom, 'decision': GARDE, 'taille': None, 'raison': ''}
        elements.append(element)
        try:
            st = os.lstat(chemin)
        except OSError as e:
            element['raison'] = f'illisible ({texte_os(e)})'
            continue
        if est_lien(chemin, st):
            element['raison'] = 'lien ou jonction'
            continue
        if stat.S_ISREG(st.st_mode):
            element.update(taille=st.st_size, raison='fichier')
            continue
        if not stat.S_ISDIR(st.st_mode):
            element['raison'] = 'élément spécial'
            continue
        version = nom[len(PREFIXE):] if nom.startswith(PREFIXE) else None
        cle = cle_version(version)
        try:
            fichiers, liens = parcourir(chemin)
        except OSError as e:
            if cle is not None and executable_a_la_racine(chemin):   # seule une vraie copie prend une place récente
                programmes.append((cle, version, element))
            element['raison'] = f'contenu illisible ({texte_os(e)})'
            continue
        element['taille'] = sum(taille for _, taille in fichiers.values())
        if cle is None:
            element['raison'] = ('compléments' if nom.endswith('-complements') else
                                 'données d’avant une installation' if nom.startswith('avant-') else 'nom inconnu')
            continue
        if not executable_present(fichiers):    # pas une copie de programme : ne prend pas de place récente
            element['raison'] = 'contient un lien' if liens else f'pas une copie de programme : {EXECUTABLE} absent ou vide'
            continue
        programmes.append((cle, version, element))
        if liens:
            element['raison'] = 'contient un lien'
    recentes = sorted({cle for cle, _, _ in programmes}, reverse=True)[:GARDEES]
    for cle, version, element in programmes:
        if element['raison']:                 # déjà gardé : lien interne ou contenu illisible
            continue
        if cle in recentes:
            element['raison'] = f'parmi les {GARDEES} versions les plus récentes'
        elif cle == gardee:
            element['raison'] = 'version installée'
        else:
            manque = manque_installateur(installateurs, version)
            if manque:
                element['raison'] = manque
            elif gardee is None:
                element['raison'] = 'version installée inconnue : préciser --installee pour permettre le déplacement'
            else:
                element.update(decision=DEPLACER, raison='ancienne version, installateur présent')
    return elements


def afficher_plan(elements, sauvegardes):
    print(f'Plan pour {sauvegardes} :')
    for e in elements:
        print(f"{e['nom']} : {e['decision']}, {en_mo(e['taille'])}, {e['raison']}")
    if not elements:
        print('(dossier vide)')
    total = sum(e['taille'] for e in elements if e['decision'] == DEPLACER)
    print(f'Place libérée dans le dossier des sauvegardes : {en_mo(total)}')


def ecrire_inventaire(dossier, inventaire):
    """Écrit l'inventaire en entier puis le met en place d'un coup : jamais de fichier à moitié écrit.

    Le fichier provisoire est toujours neuf (création exclusive, O_CREAT|O_EXCL) : aucun fichier existant,
    même lié physiquement à un autre, n'est jamais ouvert en écriture. En cas d'échec, il reste en place."""
    descripteur, provisoire = tempfile.mkstemp(prefix=INVENTAIRE + '.', suffix='.tmp', dir=dossier)
    try:
        f = os.fdopen(descripteur, 'w', encoding='utf-8')
    except BaseException:
        os.close(descripteur)
        raise
    with f:
        json.dump(inventaire, f, ensure_ascii=False, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(provisoire, Path(dossier) / INVENTAIRE)


def inventorier(chemin):
    """Nom, taille et fichiers (chemin relatif, taille, SHA-256) d'un élément à déplacer, relu juste avant."""
    st = os.lstat(chemin)
    if est_lien(chemin, st) or not stat.S_ISDIR(st.st_mode):
        raise Echec(f'{chemin.name} a changé depuis le plan : ce n’est plus un dossier ordinaire. Rien n’a été déplacé.')
    fichiers, liens = parcourir(chemin)
    if liens:
        raise Echec(f'{chemin.name} contient désormais un lien ({liens[0]}). Rien n’a été déplacé.')
    if not executable_present(fichiers):
        raise Echec(f'{chemin.name} a changé depuis le plan : {EXECUTABLE} a disparu ou est vide. Rien n’a été déplacé.')
    liste = [{'chemin': r, 'taille': t, 'sha256': empreinte(p)} for r, (p, t) in sorted(fichiers.items())]
    return {'nom': chemin.name, 'taille': sum(f['taille'] for f in liste), 'fichiers': liste}


def meme_disque(a, b):
    """Vrai si b, ou son plus proche parent existant, est sur le même volume que a : un déplacement reste un renommage."""
    b = Path(b)
    while not b.exists() and b.parent != b:
        b = b.parent
    return os.stat(a).st_dev == os.stat(b).st_dev


def deplacer(noms, depuis, vers):
    """Renomme chaque élément de depuis vers vers ; au premier échec, ramène ce qui a bougé (modèle de bases.set_aside).

    Renvoie None si tout a bougé, sinon (nom en échec, erreur, noms restés côté vers faute de retour possible)."""
    faits = []
    for nom in noms:
        try:
            if os.path.lexists(vers / nom):  # sous Linux, un renommage remplacerait un dossier vide
                raise FileExistsError(f'{nom} existe déjà dans {vers}')
            os.rename(depuis / nom, vers / nom)
        except OSError as erreur:
            restes = []
            for fait in reversed(faits):
                try:
                    os.rename(vers / fait, depuis / fait)
                except OSError:
                    restes.append(fait)
            return nom, erreur, restes
        faits.append(nom)
    return None


def appliquer(sauvegardes, installateurs, quarantaine, installee=None):
    elements = plan(sauvegardes, installateurs, installee)
    afficher_plan(elements, sauvegardes)
    prevus = [e['nom'] for e in elements if e['decision'] == DEPLACER]
    if not prevus:
        print('Rien à déplacer : aucun dossier de quarantaine créé.')
        return 0
    sauvegardes, quarantaine = Path(os.path.abspath(sauvegardes)), Path(os.path.abspath(quarantaine))
    if quarantaine == sauvegardes or sauvegardes in quarantaine.parents:
        raise Echec(f'La quarantaine ({quarantaine}) ne peut pas être dans le dossier des sauvegardes. Rien n’a été déplacé.')
    try:
        if not meme_disque(sauvegardes, quarantaine):
            raise Echec(f'La quarantaine ({quarantaine}) n’est pas sur le même disque que les sauvegardes : '
                        'le déplacement serait une copie. Rien n’a été déplacé.')
        contenu = [inventorier(sauvegardes / nom) for nom in prevus]
    except OSError as e:
        raise Echec(f'Lecture impossible ({texte_os(e)}). Rien n’a été déplacé.') from e
    maintenant = datetime.now().astimezone()
    dossier = quarantaine / f'sauvegardes-{maintenant:%Y-%m-%d-%H%M%S}'
    inventaire = {'origine': str(sauvegardes), 'date': maintenant.isoformat(timespec='seconds'),
                  'etat': EN_COURS, 'elements': contenu}
    try:
        quarantaine.mkdir(parents=True, exist_ok=True)
        dossier.mkdir()
    except FileExistsError as e:
        raise Echec(f'{dossier} existe déjà et ne sera pas réutilisé : réessayez dans une seconde. '
                    'Rien n’a été déplacé.') from e
    except OSError as e:
        raise Echec(f'Création de la quarantaine impossible ({texte_os(e)}). Rien n’a été déplacé.') from e
    try:
        ecrire_inventaire(dossier, inventaire)
    except OSError as e:
        raise Echec(f'Écriture de l’inventaire impossible ({texte_os(e)}). Rien n’a été déplacé ; '
                    f'le dossier {dossier} est resté.') from e
    echec = deplacer(prevus, sauvegardes, dossier)
    if echec:
        nom, erreur, restes = echec
        if restes:
            inventaire.update(etat=DEPLACE, elements=[e for e in contenu if e['nom'] in restes])
            suite = (f'Retour impossible pour : {", ".join(restes)}. Ils restent dans {dossier} ; '
                     f'« rendre {dossier} » les remettra en place.')
        else:
            inventaire['etat'] = ANNULE
            suite = f'Les éléments déjà déplacés sont revenus à leur place ; inventaire « annulé » dans {dossier}.'
        try:
            ecrire_inventaire(dossier, inventaire)
        except OSError as e:
            suite += f' L’inventaire n’a pas pu être mis à jour ({texte_os(e)}).'
        raise Echec(f'Déplacement de {nom} impossible ({texte_os(erreur)}). {suite}')
    inventaire['etat'] = DEPLACE
    try:
        ecrire_inventaire(dossier, inventaire)
    except OSError as e:
        raise Echec(f'Éléments déplacés dans {dossier}, mais l’inventaire est resté « en cours » ({texte_os(e)}). '
                    f'« rendre {dossier} » fonctionne quand même.') from e
    total = sum(e['taille'] for e in contenu)
    print(f'{len(prevus)} élément(s) mis en quarantaine dans {dossier} ({en_mo(total)}). Rien n’a été supprimé : '
          'la place ne sera rendue au disque qu’une fois la quarantaine vidée par vous.')
    return 0


def entier(valeur):
    return isinstance(valeur, int) and not isinstance(valeur, bool)


def element_valide(e):
    nom = e.get('nom') if isinstance(e, dict) else None
    return (isinstance(nom, str) and nom not in ('', '.', '..') and not set(nom) & set('/\\:')
            and Path(nom).name == nom and nom.startswith(PREFIXE) and cle_version(nom[len(PREFIXE):]) is not None
            and entier(e.get('taille')) and isinstance(e.get('fichiers'), list)
            and all(isinstance(f, dict) and isinstance(f.get('chemin'), str) and entier(f.get('taille'))
                    and isinstance(f.get('sha256'), str) for f in e['fichiers']))


def lire_inventaire(dossier):
    chemin = dossier / INVENTAIRE
    try:
        brut = chemin.read_bytes()
    except FileNotFoundError as e:
        raise Echec(f'Aucun inventaire dans {dossier} : ce n’est pas un dossier de quarantaine. Rien n’a bougé.') from e
    except OSError as e:
        raise Echec(f'Inventaire illisible ({texte_os(e)}). Rien n’a bougé.') from e
    try:
        inventaire = json.loads(brut.decode('utf-8'))
        valide = (isinstance(inventaire, dict) and isinstance(inventaire.get('origine'), str)
                  and isinstance(inventaire.get('etat'), str) and isinstance(inventaire.get('elements'), list)
                  and all(element_valide(e) for e in inventaire['elements']))
    except ValueError:
        valide = False
    if valide:
        noms = [e['nom'] for e in inventaire['elements']]
        valide = len(noms) == len(set(noms))
    if not valide:
        raise Echec(f'Inventaire abîmé : {chemin}. Rien n’a bougé.')
    return inventaire


def controler(source, element):
    """Écarts entre un élément en quarantaine et son inventaire ; liste vide si tout est identique."""
    nom = element['nom']
    try:
        st = os.lstat(source)
    except FileNotFoundError:
        return [f'{nom} : absent de la quarantaine']
    except OSError as e:
        return [f'{nom} : illisible ({texte_os(e)})']
    if est_lien(source, st) or not stat.S_ISDIR(st.st_mode):
        return [f'{nom} : n’est plus un dossier ordinaire']
    try:
        fichiers, liens = parcourir(source)
    except OSError as e:
        return [f'{nom} : illisible ({texte_os(e)})']
    attendus = {f['chemin']: f for f in element['fichiers']}
    ecarts = [f'{nom}/{r} : lien ou élément spécial en trop' for r in sorted(liens)]
    ecarts += [f'{nom}/{r} : fichier manquant' for r in sorted(attendus.keys() - fichiers.keys())]
    ecarts += [f'{nom}/{r} : fichier en trop' for r in sorted(fichiers.keys() - attendus.keys())]
    for r in sorted(attendus.keys() & fichiers.keys()):
        chemin, taille = fichiers[r]
        if taille != attendus[r]['taille']:
            ecarts.append(f'{nom}/{r} : taille différente ({taille} octets au lieu de {attendus[r]["taille"]})')
            continue
        try:
            if empreinte(chemin) != attendus[r]['sha256']:
                ecarts.append(f'{nom}/{r} : empreinte SHA-256 différente (fichier modifié)')
        except OSError as e:
            ecarts.append(f'{nom}/{r} : illisible ({texte_os(e)})')
    return ecarts


def rendre(dossier):
    dossier = Path(os.path.abspath(dossier))
    inventaire = lire_inventaire(dossier)
    etat = inventaire['etat']
    if etat in (ANNULE, RENDU):
        raise Echec(f'Inventaire à l’état « {etat} » : il n’y a rien à rendre. Rien n’a bougé.')
    if etat not in (EN_COURS, DEPLACE, RETOUR_EN_COURS):
        raise Echec(f'Inventaire abîmé (état « {etat} » inconnu) : {dossier / INVENTAIRE}. Rien n’a bougé.')
    # Reprise d'un retour interrompu : éléments jamais partis notés lors du premier « rendre » d'un « en cours ».
    deja_notes = inventaire.get('jamais_partis', []) if etat == RETOUR_EN_COURS else []
    if not isinstance(deja_notes, list) or not all(isinstance(n, str) for n in deja_notes):
        raise Echec(f'Inventaire abîmé : {dossier / INVENTAIRE}. Rien n’a bougé.')
    origine = Path(inventaire['origine'])
    if not origine.is_absolute() or not origine.is_dir():
        raise Echec(f'Dossier d’origine introuvable : {origine}. Rien n’a bougé.')
    ecarts, a_rendre, jamais_partis, deja_revenus = [], [], [], []
    for element in inventaire['elements']:
        nom = element['nom']
        parti_et_revenu = not os.path.lexists(dossier / nom) and os.path.lexists(origine / nom)
        if parti_et_revenu and etat == EN_COURS:
            jamais_partis.append(nom)         # « appliquer » interrompu avant de le déplacer
            continue
        if parti_et_revenu and etat == RETOUR_EN_COURS:
            differences = controler(origine / nom, element)   # jamais parti ou déjà revenu : contenu contrôlé
            if differences:
                ecarts.append(f'{nom} : déjà dans {origine} mais différent de l’inventaire')
                ecarts += differences
            elif nom in deja_notes:
                jamais_partis.append(nom)
            else:
                deja_revenus.append(nom)      # revenu avant l'interruption du retour précédent
            continue
        if os.path.lexists(origine / nom):
            ecarts.append(f'{nom} : un élément du même nom existe déjà dans {origine}')
            continue
        ecarts += controler(dossier / nom, element)
        a_rendre.append(nom)
    if ecarts:
        raise Echec('Rien n’a bougé. Écart(s) :\n- ' + '\n- '.join(ecarts))
    if etat != RETOUR_EN_COURS:               # une coupure pendant les déplacements pourra être reprise
        inventaire['etat'] = RETOUR_EN_COURS
        if jamais_partis:
            inventaire['jamais_partis'] = jamais_partis
        try:
            ecrire_inventaire(dossier, inventaire)
        except OSError as e:
            raise Echec(f'Écriture de l’inventaire impossible ({texte_os(e)}). Rien n’a bougé.') from e
    echec = deplacer(a_rendre, dossier, origine)
    if echec:
        nom, erreur, restes = echec
        message = f'Retour de {nom} impossible ({texte_os(erreur)}).'
        if restes:
            inventaire['elements'] = [e for e in inventaire['elements'] if e['nom'] not in restes]
            message += (f' Remise en quarantaine impossible pour : {", ".join(restes)}, déjà revenus dans {origine}. '
                        'Le reste est toujours en quarantaine.')
            try:
                ecrire_inventaire(dossier, inventaire)
            except OSError as e:
                message += f' L’inventaire n’a pas pu être mis à jour ({texte_os(e)}).'
        else:
            message += ' Les éléments déjà rendus sont revenus en quarantaine : rien n’a bougé.'
        raise Echec(message)
    inventaire.update(etat=RENDU, date_rendu=datetime.now().astimezone().isoformat(timespec='seconds'))
    try:
        ecrire_inventaire(dossier, inventaire)
    except OSError as e:
        raise Echec(f'Tout est revenu dans {origine}, mais l’inventaire n’a pas pu passer à « rendu » '
                    f'({texte_os(e)}).') from e
    print(f'{len(a_rendre)} élément(s) remis dans {origine}. Inventaire « rendu » ; le dossier {dossier} reste.')
    if deja_revenus:
        print(f'Déjà revenus lors d’un retour interrompu, identiques à l’inventaire : {", ".join(deja_revenus)}.')
    if jamais_partis:
        print(f'Jamais déplacés, déjà à leur place : {", ".join(jamais_partis)}.')
    return 0


class Analyseur(argparse.ArgumentParser):
    """Analyse des arguments dont aucune erreur n'apparaît en anglais."""

    def error(self, message):
        m = re.match(r'unrecognized arguments: (.*)', message)
        if m:
            raise Usage(f'argument inconnu : {m[1]}')
        m = re.match(r'argument (\S+): expected one argument', message)
        if m:
            raise Usage(f'l’option {m[1].split("/")[0]} attend une valeur')
        raise Usage('arguments mal écrits')


def lire_arguments(argv):
    """(commande, dossier, options) ; None si l'aide est demandée. Usage si les arguments sont faux."""
    analyseur = Analyseur(prog='rotation_sauvegardes.py', add_help=False, allow_abbrev=False)
    analyseur.add_argument('mots', nargs='*')
    analyseur.add_argument('-h', '--aide', '--help', action='store_true')
    for option in ('--sauvegardes', '--installateurs', '--quarantaine', '--installee'):
        analyseur.add_argument(option)
    args = analyseur.parse_intermixed_args(argv)
    if args.aide:
        return None
    for option in ('sauvegardes', 'installateurs', 'quarantaine', 'installee'):
        if getattr(args, option) is not None and not getattr(args, option).strip():
            raise Usage(f'l’option --{option} attend une valeur non vide')
    if args.installee is not None and cle_version(args.installee) is None:
        raise Usage(f'version installée illisible : {args.installee} (exemple attendu : 1.1.0rc19)')
    mots = args.mots
    if mots and mots[0] not in ('appliquer', 'rendre'):
        raise Usage(f'commande inconnue : {mots[0]} (attendu : appliquer ou rendre <dossier>)')
    if mots[:1] == ['rendre'] and len(mots) == 1:
        raise Usage('rendre attend le dossier de quarantaine à remettre en place')
    if len(mots) > (2 if mots[:1] == ['rendre'] else 1):
        raise Usage(f'trop d’arguments : {" ".join(mots)}')
    if len(mots) > 1 and not mots[1].strip():
        raise Usage('rendre attend le dossier de quarantaine à remettre en place')
    if mots[:1] == ['appliquer'] and args.installee is None:
        raise Usage('appliquer exige l’option --installee (version installée, toujours gardée ; exemple : 1.1.0rc19)')
    base = Path.home() / '.ai-coordinator'
    return (mots[0] if mots else None, vers_chemin(mots[1]) if len(mots) > 1 else None, {
        'sauvegardes': vers_chemin(args.sauvegardes, base / 'sauvegardes'),
        'installateurs': vers_chemin(args.installateurs, DEPOT / 'dist'),
        'quarantaine': vers_chemin(args.quarantaine, base / 'quarantaine'),
        'installee': args.installee})


def vers_chemin(valeur, defaut=None):
    return Path(os.path.expanduser(valeur)) if valeur else defaut


def verifier_sauvegardes(sauvegardes):
    if not os.path.lexists(sauvegardes):
        raise Echec(f'Dossier des sauvegardes introuvable : {sauvegardes}. Rien n’a été modifié.')
    if not sauvegardes.is_dir():
        raise Echec(f'{sauvegardes} n’est pas un dossier. Rien n’a été modifié.')


def main(argv=None):
    """Point d'entrée ; renvoie le code de sortie : 0 succès ou rien à faire, 1 échec, 2 erreur d'utilisation."""
    for flux in (sys.stdout, sys.stderr):
        try:
            flux.reconfigure(errors='replace')   # console non UTF-8 : les accents ne font pas planter
        except (AttributeError, ValueError, OSError):
            pass
    try:
        lu = lire_arguments(sys.argv[1:] if argv is None else list(argv))
        if lu is None:
            print(AIDE)
            return 0
        commande, dossier, o = lu
        if commande == 'rendre':
            return rendre(dossier)
        verifier_sauvegardes(o['sauvegardes'])
        if commande == 'appliquer':
            return appliquer(o['sauvegardes'], o['installateurs'], o['quarantaine'], o['installee'])
        afficher_plan(plan(o['sauvegardes'], o['installateurs'], o['installee']), o['sauvegardes'])
        return 0
    except Usage as e:
        print(f'Erreur d’utilisation : {e}.\nAide : python packaging/rotation_sauvegardes.py --aide', file=sys.stderr)
        return 2
    except Echec as e:
        print(f'Échec : {e}', file=sys.stderr)
        return 1
    except OSError as e:
        print(f'Échec : {texte_os(e)}. Rien n’a été modifié.', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
