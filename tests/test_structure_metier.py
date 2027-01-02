"""Structure métier provisoire : une vision, des exigences, une architecture, une feuille de route, des critères.

Contre-exemples : un titre n'est pas une vision, un fichier n'est pas un nœud, un état n'est jamais inventé."""
import json
import os

import pytest

from workspace import DOC_STATE, PREVIEW_NODES, document_tree


def write(root, name, text):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def walk(nodes):
    for n in nodes:
        yield n
        yield from walk(n["children"])


def lines(node):
    return dict(node["lines"])


def test_vision_is_a_real_sentence_not_the_readme_title(tmp_path):
    write(tmp_path, "README.md", "# Mon Projet\n\n![badge](x)\n\nApplication qui aide les artisans à suivre leurs devis "
                                 "sans tableur. Elle fonctionne hors ligne.\n\n## Démarrer\n- Lancer l'installateur\n")
    vision, = document_tree(tmp_path, {"vision": ["README.md"]})["vision"]
    assert vision["label"] == "Application qui aide les artisans à suivre leurs devis sans tableur. Elle fonctionne hors ligne."[:len(vision["label"])]
    assert "Mon Projet" not in vision["label"] and "badge" not in vision["label"]
    assert "Elle fonctionne" not in vision["label"]
    assert lines(vision)["Sources"] == "README.md:5" and vision["state"] == DOC_STATE


def test_vision_prefers_a_labelled_objective_and_never_invents_one(tmp_path):
    write(tmp_path, "README.md", "# Titre\n\nUn long paragraphe de présentation générale du dépôt.\n\n**Objectif :** réduire de moitié "
                                 "le temps de facturation des artisans.\n")
    vision, = document_tree(tmp_path, {"vision": ["README.md"]})["vision"]
    assert vision["label"].startswith("réduire de moitié") and lines(vision)["Sources"] == "README.md:5"
    write(tmp_path, "README.md", "# Seulement un titre\n\n- Lancer\n- Quitter\n")
    assert "vision" not in document_tree(tmp_path, {"vision": ["README.md"]})


def test_requirements_are_short_statements_not_the_document(tmp_path):
    write(tmp_path, "CAHIER_DES_CHARGES.md", "# Cahier des charges\n\n## Exigences\n- Le système doit exporter un devis en PDF.\n"
                                             "- Les données restent sur le poste.\n- Le service doit joindre "
                                             "https://admin:hunter2@example.com/api\n\n## Historique\n- Créé en 2020 pour le client\n")
    result = document_tree(tmp_path, {"exigences": ["CAHIER_DES_CHARGES.md"]})
    labels = [n["label"] for n in result["exigences"]]
    assert labels[:2] == ["Le système doit exporter un devis en PDF.", "Les données restent sur le poste."]
    assert not any("Créé en 2020" in label for label in labels)
    assert not any(n["children"] for n in result["exigences"]) and "hunter2" not in json.dumps(result)
    assert lines(result["exigences"][0])["Sources"] == "CAHIER_DES_CHARGES.md:4"
    assert all(n["state"] == DOC_STATE and not n["runs"] for n in result["exigences"])


def test_five_real_axes_keep_only_the_state_the_document_wrote(tmp_path):
    table = ("# Feuille de route\n\n| Axe | Situation | Preuve attendue |\n|---|---|---|\n"
             "| **G1** Autonomie | Développé, preuves partielles | Deux parcours |\n| G2 Pilotage | Non commencé | |\n"
             "| G3 Mémoire | | Réutilisation mesurée |\n| G4 Qualité | | |\n| G5 Qualification | 0/2 parcours | Q-A à Q-I |\n\n"
             "## Prochaines étapes\n- [ ] Relire G3\n- [x] Brancher G2\n\n## Pilotage\n\n| Objectif | État |\n|---|---|\n"
             "| **G1** Autonomie intelligente | en cours |\n")
    write(tmp_path, "docs/ROADMAP.md", table)
    route = document_tree(tmp_path, {"route": ["docs/ROADMAP.md"]})["route"]
    axes, loose = route[:5], route[5:]
    assert [n["label"][:2] for n in axes] == ["G1", "G2", "G3", "G4", "G5"] and loose == []
    g1, g2, g3, g4, g5 = axes
    assert all(("Rôle", "Axe principal") in n["lines"] for n in axes)
    loose = g3["children"] + g2["children"]                 # attached only because each item names its axis
    assert lines(g1)["État déclaré par le document"] in ("Développé, preuves partielles", "en cours")
    assert ("État déclaré par le document", "Développé, preuves partielles") in g1["lines"]
    assert ("État déclaré par le document", "en cours") in g1["lines"]           # second mention merged, not duplicated
    assert lines(g1)["Sources"] == "docs/ROADMAP.md:5 ; docs/ROADMAP.md:19"
    assert lines(g2)["État déclaré par le document"] == "Non commencé"
    assert "État déclaré par le document" not in lines(g3) and "État déclaré par le document" not in lines(g4)
    assert [c for c, _ in g4["lines"]] == ["Contenu", "Rôle", "Sources"]                   # nothing written, nothing shown
    assert lines(g5)["Preuve attendue"] == "Q-A à Q-I"
    assert [n["label"] for n in loose] == ["Relire G3", "Brancher G2"]
    assert lines(loose[0])["Marque dans le document"] == "non coché dans le document"
    assert lines(loose[1])["Marque dans le document"] == "coché dans le document"
    assert all(n["state"] == DOC_STATE and n["tone"] == "none" and not n["runs"] for n in walk(route))
    assert not any("validé" in json.dumps(n["lines"], ensure_ascii=False).lower() for n in walk(route))


def test_roadmap_steps_stay_distinct_under_their_axis_and_deferred_work_is_not_route(tmp_path):
    text = ("# Feuille de route\n\n## Axes\n\n| Axe permanent | Objet |\n|---|---|\n"
            + "".join(f"| **G{i}** Axe | Objet {i} |\n" for i in range(1, 6)) +
            "\n## Ordre de travail à suivre\n\n"
            "1. **G1/G2 — Relier le pilotage** : objectif un.\n2. **G1 — Autonomie mesurée** : objectif deux.\n"
            "3. **G3 — Mémoire réutilisée** : objectif trois.\n4. **G2/G4 — Qualité du pilotage** : objectif quatre.\n"
            "5. **G5 — Qualification finale** : objectif cinq.\n\n"
            "## À ne pas refaire ou à différer\n\n- M19 reste suspendue jusqu'à nouvel ordre.\n- Refondre l'écran plus tard\n\n"
            "## Prochaines étapes\n\n- Relire la documentation\n")
    write(tmp_path, "docs/ROADMAP.md", text)
    source = lambda word: f"docs/ROADMAP.md:{next(i for i, l in enumerate(text.split(chr(10)), 1) if word in l)}"
    route = document_tree(tmp_path, {"route": ["docs/ROADMAP.md"]})["route"]
    axes, rest = route[:5], route[5:]
    g1, g2, g3, g4, g5 = axes
    assert [n["label"][:2] for n in axes] == ["G1", "G2", "G3", "G4", "G5"]
    assert all(("Rôle", "Axe principal") in n["lines"] for n in axes)
    steps = [(a, c) for a in axes for c in a["children"]]
    assert [c["label"][:5] for _, c in steps if c["label"].startswith("G1/G2")] == ["G1/G2"]
    by_source = sorted(steps, key=lambda s: int(lines(s[1])["Sources"].rsplit(":", 1)[1]))
    assert [c["label"].split(" —")[0] for _, c in by_source] == ["G1/G2", "G1", "G3", "G2/G4", "G5"]
    assert [a["label"][:2] for a, _ in by_source] == ["G1", "G1", "G3", "G2", "G5"]
    assert len({c["id"] for _, c in steps}) == 5
    for word, (_, c) in zip(("G1/G2 —", "G1 —", "G3 —", "G2/G4 —", "G5 —"), by_source):
        assert lines(c)["Sources"] == source(word)
    assert lines(by_source[0][1])["Axes cités"] == "G1, G2" and lines(by_source[3][1])["Axes cités"] == "G2, G4"
    assert all("Axes cités" not in lines(c) for _, c in (by_source[1], by_source[2], by_source[4]))
    for axis in axes:                                       # an axis keeps only its own lines
        assert "Autre intitulé" not in lines(axis) and ";" not in lines(axis)["Sources"]
    assert [n["label"] for n in rest] == ["Relire la documentation"]
    assert not any(n["label"].startswith("M19") or "Refondre" in n["label"] for n in walk(route))
    assert all(n["state"] == DOC_STATE and n["tone"] == "none" and not n["runs"] for n in walk(route))


def test_numbered_table_rows_use_the_business_column_and_keep_the_number_as_order(tmp_path):
    write(tmp_path, "ROADMAP.md", "# Route\n\n| # | Intitulé | Statut |\n|---|---|---|\n| 0 | Cadrer le besoin | fait |\n"
                                  "| 1 | Brancher la facturation | |\n| 2 | | |\n| 3 | 12 | |\n")
    route = document_tree(tmp_path, {"route": ["ROADMAP.md"]})["route"]
    assert [n["label"] for n in route] == ["Cadrer le besoin", "Brancher la facturation"]
    assert lines(route[0])["Ordre"] == "0" and lines(route[0])["État déclaré par le document"] == "fait"
    assert "État déclaré par le document" not in lines(route[1])
    assert not any(n["label"].isdigit() for n in walk(route))


def test_history_and_other_dated_states_are_not_current_work(tmp_path):
    write(tmp_path, "ROADMAP.md", "# Route\n\n## G1 Autonomie\n\n## Historique\n\n| Lot | Statut |\n|---|---|\n"
                                  "| LOT1 Ancien socle | terminé |\n\n### Détail\n- Vieille tâche\n\n"
                                  "## État au 2026-03-01\n- G9 Ancien état\n\n## Prochaines étapes\n- Écrire le plan\n")
    write(tmp_path, "HISTORIQUE.md", "## G7 Passé\n")
    route = document_tree(tmp_path, {"route": ["ROADMAP.md", "HISTORIQUE.md"]})["route"]
    assert [n["label"] for n in route] == ["G1 Autonomie", "Écrire le plan"]


def test_five_axes_lead_and_unrelated_work_is_kept_unattached(tmp_path):
    write(tmp_path, "TASKS.md", "# Suivi\n\n## À faire\n- Nettoyer les logs\n- Corriger G4 au démarrage\n\n"
                                "## Axes\n\n| Axe | Objet |\n|---|---|\n" +
          "".join(f"| G{i} | Axe numéro {i} |\n" for i in range(1, 6)))
    route = document_tree(tmp_path, {"route": ["TASKS.md"]})["route"]
    assert [n["label"][:2] for n in route[:5]] == ["G1", "G2", "G3", "G4", "G5"]
    assert [n["label"] for n in route[5:]] == ["Nettoyer les logs"]
    assert [c["label"] for c in route[3]["children"]] == ["Corriger G4 au démarrage"]
    assert all(n["state"] == DOC_STATE for n in walk(route))


def test_generic_roadmap_without_axes_keeps_its_significant_work(tmp_path):
    write(tmp_path, "PLAN.md", "# Plan\n\n## Prochaines étapes\n- Ouvrir la boutique\n- Former l'équipe\n")
    route = document_tree(tmp_path, {"route": ["PLAN.md"]})["route"]
    assert [n["label"] for n in route] == ["Ouvrir la boutique", "Former l'équipe"]
    assert not any(("Rôle", "Axe principal") in n["lines"] for n in route)


def test_sub_steps_attach_to_their_objective_and_loose_lists_do_not_crowd_it_out(tmp_path):
    loose = "".join(f"- Tâche {i}\n" for i in range(300))
    write(tmp_path, "TASKS.md", f"# Suivi\n\n## À faire\n{loose}\n## G1 Autonomie\n### G1.1 Relais\n- Vérifier Ollama\n")
    route = document_tree(tmp_path, {"route": ["TASKS.md"]})["route"]
    goal = route[0]
    assert goal["label"] == "G1 Autonomie" and [c["label"] for c in goal["children"]] == ["G1.1 Relais"]
    assert [c["label"] for c in goal["children"][0]["children"]] == ["Vérifier Ollama"]
    assert len(list(walk(route))) <= PREVIEW_NODES


def test_architecture_lists_real_components_and_says_when_one_is_missing(tmp_path):
    write(tmp_path, "docs/ARCHITECTURE.md", "# Architecture\n- `src/api/` : Interface HTTP\n- `src/ghost/` : Module annoncé\n"
                                            "- `.env` : secrets\n- `python -m pytest` : commande\n")
    write(tmp_path, "src/api/app.py", "x = 1\n")
    nodes = document_tree(tmp_path, {"architecture": ["docs/ARCHITECTURE.md"]})["architecture"]
    assert [n["label"] for n in nodes] == ["src/api/ : Interface HTTP", "src/ghost/ : Module annoncé", ".env : secrets"]
    assert lines(nodes[0])["Présence"] == "Présent dans le dossier du projet."
    assert lines(nodes[1])["Présence"] == "Non retrouvé à cet emplacement : à vérifier."
    assert lines(nodes[2])["Présence"].startswith("Présence non vérifiée")
    assert all(n["state"] == DOC_STATE for n in nodes)


def test_architecture_falls_back_on_measured_code_folders_only_with_a_document(tmp_path):
    write(tmp_path, "src/core/a.py", "")
    for name in ("b", "c"):
        write(tmp_path, f"src/ui/{name}.py", "")
    write(tmp_path, "src/.hidden/z.py", "")
    assert "architecture" not in document_tree(tmp_path, {"architecture": []})
    write(tmp_path, "ARCHITECTURE.md", "# Architecture\nTrois couches.\n")
    nodes = document_tree(tmp_path, {"architecture": ["ARCHITECTURE.md"]})["architecture"]
    assert [n["label"] for n in nodes] == ["src/ui : 2 fichiers de code", "src/core : 1 fichier de code"]
    assert all(n["state"] == "Détecté, à confirmer" for n in nodes)


def test_quality_and_delivery_are_criteria_and_a_changelog_is_not(tmp_path):
    write(tmp_path, "AGENTS.md", "# Règles\n## Discipline\n- Aucune tâche terminée sans un retour 0 de pytest.\n- Ne jamais travailler sur main.\n")
    write(tmp_path, "CHANGELOG.md", "# Changelog\n- Le déploiement ne doit jamais échouer (corrigé)\n")
    write(tmp_path, "docs/RELEASE.md", "# Livraison\n## Critères de livraison\n- Installation testée sur un poste propre.\n")
    result = document_tree(tmp_path, {"qualite": ["AGENTS.md", "12 fichiers de tests", ".github/workflows/ci.yml"],
                                      "livraison": ["CHANGELOG.md", "docs/RELEASE.md"]})
    assert [n["label"] for n in result["qualite"]] == ["Aucune tâche terminée sans un retour 0 de pytest.", "Ne jamais travailler sur main."]
    assert [n["label"] for n in result["livraison"]] == ["Installation testée sur un poste propre."]


def test_non_software_project_needs_no_code_and_no_git(tmp_path):
    write(tmp_path, "README.md", "# Mariage\n\nOrganiser la cérémonie du 12 juin pour quatre-vingts invités.\n")
    write(tmp_path, "PLAN.md", "# Plan\n\n| Lot | Échéance | État |\n|---|---|---|\n| Traiteur | 1er mars | À signer |\n| Salle | 1er février | |\n")
    result = document_tree(tmp_path, {"vision": ["README.md"], "route": ["PLAN.md"], "architecture": []})
    assert result["vision"][0]["label"].startswith("Organiser la cérémonie")
    caterer, hall = result["route"]
    assert caterer["label"] == "Traiteur" and lines(caterer)["État déclaré par le document"] == "À signer"
    assert "État déclaré par le document" not in lines(hall)
    assert not (tmp_path / ".git").exists() and set(result) == {"vision", "route"}


def test_unsafe_missing_and_unreadable_sources_are_ignored(tmp_path):
    write(tmp_path, "docs/ok.md", "# Plan\n## G1 Un\n")
    write(tmp_path, "archives/old.md", "## G9 Ancien\n")
    write(tmp_path, ".hidden/h.md", "## G8 Caché\n")
    write(tmp_path, "notes.py", "## G7 Code\n")
    outside = tmp_path.parent / (tmp_path.name + "-dehors")
    outside.mkdir()
    write(outside, "secret.md", "## G5 Dehors\n")
    found = {"route": ["docs/ok.md", "archives/old.md", ".hidden/h.md", "notes.py", "../" + outside.name + "/secret.md",
                       str(outside / "secret.md"), "docs\\ok.md", "absent.md", ".env", 42, None, "C:/x.md"],
             "vision": "README.md"}
    result = document_tree(tmp_path, found)
    assert [n["label"] for n in result["route"]] == ["G1 Un"]
    assert "G5" not in json.dumps(result) and "G9" not in json.dumps(result) and "G8" not in json.dumps(result)
    assert document_tree(tmp_path, None) == {} and document_tree(tmp_path, {"route": "docs/ok.md"}) == {}


@pytest.mark.skipif(not hasattr(os, "symlink"), reason="liens indisponibles")
def test_linked_documents_are_never_followed(tmp_path):
    outside = tmp_path.parent / (tmp_path.name + "-lien")
    outside.mkdir()
    write(outside, "secret.md", "## G5 Lié\n")
    try:
        os.symlink(outside / "secret.md", tmp_path / "lien.md")
        os.symlink(outside, tmp_path / "dossier", target_is_directory=True)
    except OSError:
        pytest.skip("création de liens refusée")
    assert document_tree(tmp_path, {"route": ["lien.md", "dossier/secret.md"]}) == {}


def test_a_large_document_is_bounded_and_says_so(tmp_path):
    write(tmp_path, "ROADMAP.md", "## G1 Autonomie\n" + "- remplissage de la feuille de route\n" * 4000)
    route = document_tree(tmp_path, {"route": ["ROADMAP.md"]})["route"]
    assert len(list(walk(route))) <= PREVIEW_NODES
    assert ("Couverture", "Aperçu limité ; consulter le document complet.") in route[0]["lines"]


def test_contract_is_phase_to_nodes_and_survives_a_json_cache(tmp_path):
    write(tmp_path, "README.md", "# P\n\nOutil de suivi pour une équipe de maintenance.\n")
    write(tmp_path, "ROADMAP.md", "## G1 Autonomie\n- Relais\n")
    result = document_tree(tmp_path, {"vision": ["README.md"], "route": ["ROADMAP.md"]})
    assert set(result) <= {"vision", "exigences", "architecture", "route", "qualite", "livraison"}
    keys = {"id", "label", "state", "tone", "runs", "children", "lines"}
    ids = [n["id"] for n in walk([n for nodes in result.values() for n in nodes])]
    assert len(ids) == len(set(ids))
    for n in walk([n for nodes in result.values() for n in nodes]):
        assert keys <= set(n) and len(n["label"]) <= 180 and all(len(row) == 2 for row in n["lines"])
    cached = json.loads(json.dumps(result))                                       # cached then rendered: tuples become lists
    for n in walk(cached["route"]):
        for caption, text in n["lines"]:
            assert isinstance(caption, str) and isinstance(text, str)


def test_canonical_axis_with_historical_evidence_stays_in_current_roadmap(tmp_path):
    write(tmp_path, 'docs/ROADMAP.md', '# Route\n\n| Axe permanent | Situation | Reste |\n|---|---|---|\n| G1 Autonomie | En cours | Prouver |\n| G2 Pilotage | En cours | Mesurer |\n| G3 Mémoire | En cours | Vérifier |\n| G4 Qualité | Base historique testée | Qualifier la version actuelle |\n| G5 Qualification | 0/2 | Démontrer |\n')
    write(tmp_path, 'TASKS.md', '# Travaux\n\n| Ordre | Travail | Condition |\n|---|---|---|\n| 1 | G1 : enchaîner des travaux | Prouver |\n| 2 | G3 : apprendre des corrections | Tester |\n')
    route = document_tree(tmp_path, {'route':['TASKS.md', 'docs/ROADMAP.md']})['route']
    assert route[0]['label'] == 'G1 Autonomie'
    assert [n['label'][:2] for n in route[:5]] == ['G1','G2','G3','G4','G5']
    assert all(n['state'] == DOC_STATE for n in route)


def test_active_steps_show_title_objective_closing_condition_and_source(tmp_path):
    text = ("# Feuille de route\n\n| Axe | Situation | Preuve de sortie |\n|---|---|---|\n"
            "| G1 Autonomie | En cours | Deux parcours |\n| G2 Pilotage | En cours | Mesure publiée |\n"
            "| G3 Mémoire | En cours | |\n| G4 Qualité | En cours | Revue |\n| G5 Qualification | 0/2 | Q-A à Q-I |\n\n"
            "## Ordre de travail\n\n"
            "1. **G1/G2 — Fiabiliser le parcours** : relier le pilotage et l'autonomie.\n"
            "2. **G3 — Mémoire réutilisée.** Réutiliser les corrections. Puis mesurer.\n"
            "3. **G4 — Qualité** : tester. Condition de clôture : 3 essais verts.\n"
            "4. G5 — Qualifier la version : démontrer deux parcours\n"
            "5. **G2 — Mesurer**\n")
    write(tmp_path, "docs/ROADMAP.md", text)
    route = document_tree(tmp_path, {"route": ["docs/ROADMAP.md"]})["route"]
    axes = route[:5]
    steps = sorted((c for a in axes for c in a["children"]), key=lambda c: int(lines(c)["Sources"].rsplit(":", 1)[1]))
    assert [c["label"] for c in steps] == ["G1/G2 — Fiabiliser le parcours", "G3 — Mémoire réutilisée",
                                           "G4 — Qualité", "G5 — Qualifier la version", "G2 — Mesurer"]
    first, second, third, fourth, fifth = steps
    assert lines(first)["Objectif"] == "relier le pilotage et l'autonomie."
    assert lines(second)["Objectif"] == "Réutiliser les corrections. Puis mesurer."
    assert lines(fourth)["Objectif"] == "démontrer deux parcours"
    assert lines(fifth)["Objectif"] == "Non écrit dans le document."
    assert lines(third)["Condition de clôture"] == "3 essais verts."
    assert not any("(axe" in c for c, _ in third["lines"])
    assert lines(first)["Condition de clôture"] == "Non écrite pour cette étape."
    assert lines(first)["Preuve de sortie (axe G1)"] == "Deux parcours (docs/ROADMAP.md:5)"
    assert lines(first)["Preuve de sortie (axe G2)"] == "Mesure publiée (docs/ROADMAP.md:6)"
    assert not any("(axe" in c for c, _ in second["lines"])            # G3 has no exit cell: nothing added
    assert lines(fourth)["Preuve de sortie (axe G5)"] == "Q-A à Q-I (docs/ROADMAP.md:9)"
    source = lambda word: f"docs/ROADMAP.md:{next(i for i, l in enumerate(text.split(chr(10)), 1) if word in l)}"
    assert lines(first)["Sources"] == source("G1/G2 —") and lines(fourth)["Sources"] == source("4. G5")
    for step in steps:
        assert "Contenu" not in lines(step) and "objectif" not in step
        assert step["state"] == DOC_STATE and step["tone"] == "none" and step["runs"] == []
        assert "%" not in json.dumps(step["lines"]) and "État déclaré par le document" not in lines(step)
    for axis in axes:
        assert "Contenu" in lines(axis) and not any("(axe" in c or c == "Objectif" for c, _ in axis["lines"])


def test_capability_table_keeps_identifier_and_readable_title(tmp_path):
    (tmp_path / 'ROADMAP.md').write_text(
        '## Situation\n| Axe | Acquis | Reste a faire |\n|---|---|---|\n'
        '| G1 Autonomie | Partiel | Qualifier |\n'
        '## G1 detail par capacites\n| # | Capacite | Preuve reelle | Reste a prouver |\n|---|---|---|---|\n'
        '| G1.1 | Decomposition en missions | Deux essais | Continuer |\n', encoding='utf-8')
    route = document_tree(tmp_path, {'route':['ROADMAP.md']})['route']
    axis = next(n for n in route if n['label'] == 'G1 Autonomie')
    child = next(n for n in axis['children'] if n['label'].startswith('G1.1'))
    assert 'Decomposition en missions' in child['label']
    assert dict(child['lines'])['Preuve reelle'] == 'Deux essais'


def test_canonical_roadmap_and_tasks_are_selected_before_limited_chantier_names(tmp_path):
    from workspace import traces
    for i in range(12):
        write(tmp_path, f"docs/CHANTIER_{i:02}.md", "# Chantier")
    write(tmp_path, "HANDOVER.md", "# Transmission")
    for i in range(10):
        write(tmp_path, f"docs/niveau_{i}/TODO.md", "# Autres travaux")
    write(tmp_path, "docs/ROADMAP.md", "# Feuille de route")
    write(tmp_path, "TASKS.md", "# Tâches")
    names = traces(tmp_path, limit=3)["route"]
    assert names[:2] == ["TASKS.md", "docs/ROADMAP.md"]
    assert names[-1].startswith("et ") and "HANDOVER.md" not in names[:3]


def test_documented_tasks_sections_resume_blank_table_rows_with_exact_provenance(tmp_path):
    text = ("# Tâches\n\n## Prochaines étapes du joueur\n"
            "1. Consolider le moteur\n2. Préparer le contrôle\n\n"
            "## Chantiers ouverts\n"
            "| Chantier | État et suite |\n|---|---|\n"
            "| Test Lab | Priorité confirmée le 23/12, 5/11 preuves |\n\n"
            "| Fiabilisation | 3/11 cas, à vérifier |\n\n"
            "| Une seule cellule isolée |\n\n"
            "Un paragraphe interrompt le tableau.\n"
            "| Ligne sans en-tête | Non interprétée |\n"
            "## Plus tard\n- Ancien plan suspendu.")
    write(tmp_path, "TASKS.md",text)
    roots = document_tree(tmp_path, {"route": ["TASKS.md"]})["route"]
    groups = {n["label"]: n for n in roots if n.get("document_group")}
    assert [n["label"] for n in groups["Prochaines étapes du joueur"]["children"]] == [
        "Consolider le moteur", "Préparer le contrôle"]
    chantier = groups["Chantiers ouverts"]["children"]
    assert [n["label"] for n in chantier] == ["Test Lab", "Fiabilisation"]
    assert all(n["state"] == DOC_STATE for n in chantier)
    assert lines(chantier[0])["Sources"] == "TASKS.md:10"
    assert lines(chantier[1])["Sources"] == "TASKS.md:12"
    assert "5/11 preuves" in lines(chantier[0])["État déclaré par le document"]
    assert {"Test Lab", "Fiabilisation"} <= {n["label"] for n in walk(roots)}
    assert len({n["id"] for n in walk(roots)}) == len(list(walk(roots)))
    assert not any("Ligne sans en-tête" in n["label"] or "cellule isolée" in n["label"] or
                   "Ancien plan" in n["label"] for n in walk(roots))


def test_roadmap_preview_recognizes_explicit_order_of_work(tmp_path):
    from workspace import roadmap_preview
    write(tmp_path, "ROADMAP.md", "# Feuille de route\n\n## Ordre de travail à suivre\n\n"
                                   "1. **G1/G2 — Fiabiliser le parcours.** Conserver les preuves.\n"
                                   "2. **G3 — Apprendre.** Vérifier le rappel.\n")
    rows = roadmap_preview(tmp_path, {"route": ["ROADMAP.md"]})
    assert [row["line"] for row in rows] == [5, 6]
    assert rows[0]["text"].startswith("G1/G2")


def test_incompatible_fence_does_not_expose_embedded_tasks(tmp_path):
    write(tmp_path, "TASKS.md", "# Tâches\n## Prochaines étapes\n"
                                "- Travail réel A\n\n````md\n~~~\n"
                                "- Faux avec un autre délimiteur\n```\n"
                                "- Faux avec une clôture courte\n````\n"
                                "- Travail réel B\n")
    route = document_tree(tmp_path, {"route": ["TASKS.md"]})["route"]
    labels = [n["label"] for n in walk(route)]
    assert "Travail réel A" in labels and "Travail réel B" in labels
    assert not any("Faux" in label for label in labels)


def test_document_group_title_uses_same_redaction_and_bound_as_other_nodes(tmp_path):
    from ai_coordinator.executor.report import redact_secrets
    marker = "sk-"+"A"*48
    title="Chantiers ouverts "+marker+" "+"x"*230
    assert marker not in redact_secrets(title)
    write(tmp_path, "TASKS.md", "# Tâches\n## "+title+"\n- Premier travail\n- Deuxième travail\n")
    route=document_tree(tmp_path, {"route":["TASKS.md"]})["route"]
    group=next(n for n in route if n.get("document_group"))
    assert len(group["label"])<=180 and marker not in group["label"]
    assert len(list(walk(route)))<=PREVIEW_NODES


def test_false_fence_suffix_is_not_a_roadmap_priority(tmp_path):
    from workspace import roadmap_preview
    write(tmp_path, "TASKS.md", "# Tâches\n## Prochaines étapes\n- Réel A\n```md\n```suffixe\n- Faux\n```\n- Réel B\n")
    found = {"route": ["TASKS.md"]}
    assert [r["text"] for r in roadmap_preview(tmp_path, found)] == ["Réel A", "Réel B"]
    assert not any(n["label"] == "Faux" for n in walk(document_tree(tmp_path, found)["route"]))
