"""Structure : composition et avancement du projet, tirés du référentiel et des missions."""

from __future__ import annotations

from PySide6.QtCore import QPoint, QPointF, QRectF, QSize, Qt, QThreadPool, Signal, Slot
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStyledItemDelegate,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..theme import PALETTE, TONS, presentation
from ..widgets.action_card import ActionCard
from ..widgets.disclosure_row import DisclosureRow
from ..widgets.facts import chiffres, poser_etat, vider
from ..widgets.icons import icon, pixmap
from ..workers import TaskWorker
from .dashboard_view import label, link, manques_texte, travail_texte, repere_texte
from .scoping_view import sans_balises
from workspace import DOC_STATE, documentary_roadmap

# Chaque état garde son libellé ; sa teinte et son icône viennent de la règle commune du thème (D66) :
# le même sens, la même icône, sur tous les écrans. Un ton inconnu reste neutre.
TONES = {ton: presentation(sens)[1::-1] for ton, sens in TONS.items()}


def teinte_de(node: dict) -> tuple[str, str]:
    """(icône, teinte) d'un nœud."""
    return TONES.get(node.get("tone"), TONES["none"])
NODE = Qt.ItemDataRole.UserRole
PHASE, STEP, PLAIN, GAP = 42, 40, 32, 8


class RowSize(QStyledItemDelegate):
    def sizeHint(self, option, index) -> QSize:  # type: ignore[override]
        tree = self.parent()
        item = tree.itemFromIndex(index)
        node = item.data(0, NODE)
        axe = ('Rôle', 'Axe principal') in node.get('lines', ())
        height = PHASE if item.parent() is None else STEP if axe or node.get("value") is not None else PLAIN
        return QSize(200, height + (GAP if tree.closes_card(item) else 0))


def source_documentaire(node: dict) -> bool:
    """Un document du projet et ses extraits : une source à consulter, ni un objectif ni une étape."""
    return node["id"].startswith("document:")


class ReferenceTree(QTreeWidget):
    """Une carte par phase ; ses éléments s'ouvrent dans la même carte (maquette 02)."""

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("Reference")
        self.setAccessibleName("Référentiel du projet")
        self.setColumnCount(1)
        self.setHeaderHidden(True)
        self.setRootIsDecorated(False)
        self.setIndentation(0)
        self.setExpandsOnDoubleClick(False)
        self.setVerticalScrollMode(QTreeWidget.ScrollMode.ScrollPerPixel)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.documentary_context = False
        self.setItemDelegate(RowSize(self))
        self.itemClicked.connect(lambda item, _column: item.setExpanded(not item.isExpanded()))
        for signal in (self.itemExpanded, self.itemCollapsed):
            signal.connect(lambda _item: self.scheduleDelayedItemsLayout())

    def closes_card(self, item: QTreeWidgetItem) -> bool:
        following = self.itemBelow(item)
        return following is None or following.parent() is None

    @staticmethod
    def resume(node: dict) -> str:
        """« 3 étapes : 1 vérifiée, 1 déclarée, 0 avec réserves » : ce que contient un chantier replié, compté sur ses
        dernières étapes. Vérifié par une mission, déclaré par vos documents et intégré avec réserves acceptées ne
        s'additionnent jamais ; chaque compte est dit, même nul, comme dans le résumé de Structure."""
        from method import ACCEPTE, ITEM_STATES, PAST, plural
        from workspace import DOC_STATE

        feuilles, pile = [], [c for c in node["children"] if not c["id"] in node["runs"]]
        while pile:
            child = pile.pop()
            sous = [c for c in child["children"] if c["id"] not in child["runs"]]
            pile += sous
            if not sous:
                feuilles.append(child)
        # A document clue is not a step or a verification. Keep it separate
        # even when the parent contains both approved work and source milestones.
        reperes = [c for c in feuilles if c["state"] == DOC_STATE or source_documentaire(c)]
        feuilles = [c for c in feuilles if c["state"] != DOC_STATE and not source_documentaire(c)]
        documentaire = plural(len(reperes), "rep\u00e8re documentaire") if reperes else ""
        if not feuilles:
            return documentaire or "mission li\u00e9e"
        compte = lambda etat: sum(c["state"] == etat for c in feuilles)  # noqa: E731
        verifiees, declarees = compte(ITEM_STATES["terminé"][0]), compte(ITEM_STATES[PAST][0])
        reserves = compte(ITEM_STATES[ACCEPTE][0])
        return (f"{plural(len(feuilles), 'étape')} : {verifiees} vérifiée{'s' * (verifiees > 1)}, "
                f"{declarees} déclarée{'s' * (declarees > 1)}, {reserves} avec réserves"
                + (f" \u00b7 {documentaire} hors avancement" if documentaire else ""))

    def drawRow(self, painter, option, index) -> None:  # type: ignore[override]
        item = self.itemFromIndex(index)
        node, depth, parent = item.data(0, NODE), 0, item.parent()
        while parent is not None:
            depth, parent = depth + 1, parent.parent()
        last = self.closes_card(item)
        rect = QRectF(option.rect).adjusted(0, 0, 0, -GAP if last else 0)
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        # Fond de carte : arrondi en haut sur la phase, en bas sur la dernière ligne visible
        painter.setClipRect(rect)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(PALETTE["bg_surface"]))
        painter.drawRoundedRect(rect.adjusted(0, 0 if depth == 0 else -20, 0, 0 if last else 20), 10, 10)
        if item is self.currentItem():
            painter.setBrush(QColor(PALETTE["bg_selection"]))
            if self.hasFocus():
                painter.setPen(QPen(QColor(PALETTE["accent"]), 1))
            painter.drawRoundedRect(rect.adjusted(3.5, 3.5, -3.5, -3.5), 7, 7)
        left = rect.left() + 10 + 18 * depth
        value = node.get("value")
        line = QRectF(rect.left(), rect.top(), rect.width(), rect.height() - (10 if value is not None else 0))
        mark, color = teinte_de(node)

        def draw(kind: str, tone: str, x: float, size: int) -> None:
            painter.drawPixmap(QPointF(x, line.center().y() - size / 2), pixmap(kind, PALETTE[tone], size))

        if item.childCount():
            draw("bas" if item.isExpanded() else "droite", "text_primary", left, 14)
        if depth == 0:
            draw(mark, color, left + 20, 16)
        elif not item.childCount():
            draw("enfant", "text_muted", left, 12)
        left += 44 if depth == 0 else 20
        font = QFont(self.font())
        font.setPixelSize(14 if depth == 0 else 13)
        painter.setFont(font)
        # Un objectif dit sur quoi porte sa barre : ses sous-étapes prouvées sur ses sous-étapes (method.perimetre).
        axe = ('Rôle', 'Axe principal') in node.get('lines', ())
        if source_documentaire(node):
            shown = "Source"
        elif node["state"] == DOC_STATE and self.documentary_context:
            # The common documentary validity is stated once above the tree.
            # Counts are existing leaf facts, not a new progress estimate.
            shown = self.resume(node).replace(" documentaires", "").replace(" documentaire", "") if axe and node["children"] else "0 sous-repère" if axe else ""
        else:
            shown = node["state"] + (f" · {node.get('perimetre') or self.resume(node)}" if depth and node["children"] else "")
        state_width = painter.fontMetrics().horizontalAdvance(shown) + 2
        limit = max(0, int((rect.right() - left - 12) * .55))
        if state_width > limit:
            shown = painter.fontMetrics().elidedText(shown, Qt.TextElideMode.ElideRight, limit)
            state_width = limit
        right = rect.right() - 12
        painter.setPen(QColor(PALETTE[color]))
        painter.drawText(QRectF(right - state_width, line.top(), state_width + 1, line.height()),
                         Qt.AlignmentFlag.AlignVCenter, shown)
        if depth == 0 or axe:
            if axe:
                font.setPixelSize(16)
            font.setWeight(QFont.Weight.DemiBold)
            painter.setFont(font)
        painter.setPen(QColor(PALETTE["text_primary"]))
        room = max(0, right - state_width - 16 - left)
        painter.drawText(QRectF(left, line.top(), room, line.height()), Qt.AlignmentFlag.AlignVCenter,
                         painter.fontMetrics().elidedText(node["label"], Qt.TextElideMode.ElideRight, int(room)))
        if value is not None:
            rail = QRectF(left, rect.bottom() - 11, right - left, 4)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(PALETTE["track"]))
            painter.drawRoundedRect(rail, 2, 2)
            if value:
                rail.setWidth(rail.width() * value / 100)
                painter.setBrush(QColor(PALETTE["accent"]))
                painter.drawRoundedRect(rail, 2, 2)
        painter.restore()


def bilan_exigences(fiches: list) -> str:
    """Un énoncé compte une fois, même si plusieurs chantiers le portent."""
    etats = [f["conformite"] for f in fiches]
    return " · ".join(f"{n} {etat}{'s' if n > 1 else ''}" for etat in ("non conforme", "inconnue", "conforme")
                      if (n := etats.count(etat))) or "inconnue"


def provenance(preuve: dict) -> str:
    return "\n".join(dict.fromkeys(f"{p['type']} · mission {p['mission'][:8]} · version {p['version'][:12]}"
                                    for p in preuve["provenance"]))


def detail_exigence(fiche: dict) -> str:
    e, trace = fiche["ecart"], fiche["trace"]
    source = e["source"] + (f":{trace['ligne']}" if trace.get("ligne") else "")
    lignes = [f"Cible · {trace.get('texte', e['valeur'])}", f"{source} · {e['cle']}",
              f"Exigences suivies (registre) {fiche['conformite']} · écart {e['etat']}"]
    if e["preuve"]:
        preuve = e["preuve"]
        lignes.append(f"Preuve · {preuve['source']} · version {preuve['commit'][:12]}")
        lignes.append(provenance(preuve))
    else:
        lignes.append(f"Écart restant · {e['cause']} · prise en charge par {e['prise_en_charge']}")
        if e["raison"]:
            lignes.append(str(e["raison"]))
    lignes.extend(f"{'Critère vérifié' if e['preuve'] else 'À satisfaire'} · {c}" for c in e["criteres"])
    for lien in trace.get("liens", ()):
        if lien.get("raison"):
            lignes.append(lien["raison"])
        if mission := lien.get("mission"):
            lignes.append(f"{lien['element']} · mission {mission[:8]}")
        if lien.get("attente"):
            lignes.append(f"Motif de l’attente · {lien['attente']}")
        if not e["preuve"]:
            for piece in lien.get("preuves", ()):
                lignes.append(f"Preuve partielle · {piece['critere']}\n{provenance(piece)}")
        for code in lien.get("implementation", ()):
            version = code.get("revision")
            version = version[:12] if isinstance(version, str) and version else "version inconnue"
            lignes.append(f"{version} · {', '.join(code['fichiers'])}")
        for commande in lien.get("verifications", ()):
            lignes.append(f"Vérification · {commande}")
    return "\n".join(dict.fromkeys(lignes))


class EcartsMission(QWidget):
    """Seule la mission sélectionnée lit ses preuves. Changer de sélection détruit le destinataire."""

    def __init__(self, lire, run_id: str) -> None:
        super().__init__()
        self._lire = lambda: lire(run_id)
        self._lecture = None
        self._relire = False
        self._vu = None
        self.colonne = QVBoxLayout(self)
        self.colonne.setContentsMargins(0, 0, 0, 0)
        self.colonne.addWidget(label("Lecture des preuves…", "muted"))
        self.actualiser()

    def actualiser(self) -> None:
        if self._lecture is not None:
            self._relire = True
            return
        self._lecture = TaskWorker(self._lire)
        self._lecture.finished.connect(self._montrer, Qt.ConnectionType.QueuedConnection)
        self._lecture.failed.connect(self._erreur, Qt.ConnectionType.QueuedConnection)
        QThreadPool.globalInstance().start(self._lecture.run)

    @Slot(str)
    def _erreur(self, _message: str) -> None:
        self._montrer({"erreur": "État inconnu. Lecture des preuves impossible."})

    @Slot(object)
    def _montrer(self, lu: dict) -> None:
        from method import plural

        self._lecture = None
        if self._relire:
            self._relire = False
            self.actualiser()
            return
        if lu == self._vu:
            return
        self._vu = lu
        vider(self.colonne)

        def ligne(titre, texte):
            self.colonne.addWidget(label(titre, "muted"))
            valeur = label(texte)
            valeur.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            self.colonne.addWidget(valeur)

        if lu.get("erreur"):
            ligne("État prouvé", lu["erreur"])
            return
        if lu["arret"]:
            ligne("Journal de la mission", lu["arret"])
        # Travail déjà dans le projet (CoordinationService.dit_rapprochement) : les écarts levés par les preuves des autres
        # missions sont montrés à part avec leur provenance ; seuls les autres restent, avec la raison du rapprochement.
        rapproche = lu.get("rapprochement") or {}
        dit = lu.get("rapprochement_dit") or ""
        rapproches = bool(dit) and not rapproche.get("erreur")
        leves_ici = {e["id"]: e for e in rapproche.get("leves", [])} if rapproches else {}
        restent_ici = {e["id"]: e for e in rapproche.get("restants", [])} if rapproches else {}
        if dit:
            maniere = {"ascendance": "sa version est dans l’historique du projet",
                       "équivalents": "chacun de ses commits a un équivalent dans le projet"}.get(rapproche.get("maniere"), "")
            ligne("Rapprochement avec le projet", dit[:1].upper() + dit[1:] + "." + (f"\nTravail présent : {maniere}." if maniere else ""))
        if leves_ici:
            groupes: dict = {}
            for ecart in leves_ici.values():
                source = " ; ".join(f"{p['type']} de la mission {p['mission'][:8]} · version {p['version'][:12]}"
                                    for p in ecart["provenance"])
                groupes.setdefault(source, []).append(ecart["valeur"])
            # Chaque écart levé est nommé, jamais résumé par un nombre : sa preuve doit pouvoir être retrouvée.
            ligne("Levés par les preuves du projet", "\n\n".join(
                f"{plural(len(valeurs), 'écart levé')} · {source}\n" + "\n".join(valeurs)
                for source, valeurs in groupes.items()))
        ecarts = [restent_ici.get(e["id"], e) for e in lu["ecarts"] if e["id"] not in leves_ici]
        # Une étape jamais réalisée n'est pas dans le registre, qui ne connaît que ce qui a été vérifié.
        ecarts += [e for e in restent_ici.values() if e["id"] not in {x["id"] for x in lu["ecarts"]}]
        faits, leves, restants = [], [], []
        if lu["reussies"]:
            faits.append(f"{plural(lu['reussies'], 'commande réussie')} · version {lu['version'][:12]}")
        echecs = sum(1 for e in lu["ecarts"] if e["preuve"] and e["preuve"]["resultat"] == "failed")
        if echecs:
            faits.append(f"{plural(echecs, 'échec constaté')} · version {lu['version'][:12]}")
        causes = {"anterieur": "antérieur", "non_execute": "non exécuté", "a_etablir": "à établir"}
        # Les mêmes échecs sur la version d'origine : comptés avec leur cause, jamais tus, sans noyer les écarts à traiter.
        # Regroupés par cause et par raison du rapprochement : un test dont la raison diffère (preuves contradictoires…)
        # n'est jamais noyé dans le groupe des autres.
        dits = {"environnement": "bloqués par l’environnement d’essai, comme sur la version d’origine : à prouver hors de l’enceinte",
                "anterieur": "déjà en échec sur la version d’origine"}
        connus: dict = {}
        for e in ecarts:
            if e["genre"] == "test" and e["cause"] in dits and e["etat"] == "ouvert":
                connus.setdefault((e["cause"], e["raison"] if e["id"] in restent_ici else ""), []).append(e)
        connus = {cle: tous for cle, tous in connus.items() if len(tous) > 3}
        for ecart in ecarts:
            if any(ecart is e for tous in connus.values() for e in tous):
                continue
            preuve, cause = ecart["preuve"], ecart["cause"]
            detail = f"{ecart['valeur']} · {ecart['etat']} · cause {causes.get(cause, cause)}"
            if preuve:
                resultat = {"failed": "Échec", "passed": "Réussite", "signalé": "Signalé"}[preuve["resultat"]]
                detail += f"\n{resultat} · {preuve['source']} · version {preuve['commit'][:12]}"
            elif raison := ecart.get("raison_registre", ecart["raison"]) if ecart["id"] in restent_ici else ecart["raison"]:
                detail += f"\n{raison}"
            if ecart["id"] in restent_ici:
                detail += f"\nRapprochement : {ecart['raison']}"
            if ecart["genre"] == "exigence":
                if preuve:
                    detail += "\n" + provenance(preuve)
                else:
                    detail += f"\nPrise en charge · {ecart['prise_en_charge']}"
                    detail += "".join(f"\nÀ satisfaire · {c}" for c in ecart["criteres"])
            if ecart["etat"] == "corrigé":
                faits.append(detail)
            elif ecart["etat"] == "levé":
                leves.append(detail)
            else:
                restants.append(detail)
        for (cause, raison), tous in connus.items():
            fichiers = sorted({e["valeur"].split("::")[0] for e in tous})
            restants.append(f"{len(tous)} tests {dits[cause]}.\n{', '.join(fichiers[:6])}"
                            + (f" et {plural(len(fichiers) - 6, 'autre')}" if len(fichiers) > 6 else "")
                            + (f"\nRapprochement : {raison}" if raison else ""))
        if lu["illisibles"]:
            etat = "État incomplet" if faits else "Inconnu"
            faits.append(f"{etat} · {plural(lu['illisibles'], 'enregistrement illisible')}.")
        elif not faits:
            faits.append("Inconnu. Aucune preuve d’exécution sur la version courante.")
        ligne("État prouvé", "\n\n".join(faits))
        for conflit in lu["contradictions"]:
            ligne("Corrections contradictoires", " et ".join(map(str, conflit["corrections"]))
                  + " · " + ", ".join(conflit["fichiers"]))
        if lu["stagnation_controle"]:
            ligne("Stagnation signalée par le contrôle", lu["stagnation_controle"])
        if leves:
            ligne("Remarques levées", "\n\n".join(leves))
        vide = "Inconnu. Lecture incomplète." if lu["illisibles"] else "Aucun écart restant enregistré."
        ligne("Écarts restants", "\n\n".join(restants) or vide)


class StructureView(QWidget):
    mission_requested = Signal(str)
    action_requested = Signal(str, str)
    navigate_requested = Signal(str)
    reference_requested = Signal()
    lecon_toggled = Signal(str, bool)       # (clé du constat, True pour ne plus le transmettre)

    def __init__(self) -> None:
        super().__init__()
        self._lecons = None
        self._lire_ecarts = None
        self._ecarts_mission = None
        self._nodes: list[dict] | None = None
        self._parts = None
        self._project = None
        self._idea_scope = None
        self._known_open = None
        self._next_id = None
        self._couverture = "indisponible"
        self._analyses = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 24, 16)
        layout.setSpacing(16)
        head = QVBoxLayout()
        head.setSpacing(8)
        self.title = label("", "subtitle")
        head.addWidget(self.title)
        head.addWidget(label("Structure du projet", "pageTitle"))
        layout.addLayout(head)
        # La synthèse et le référentiel restent consultables même dans une fenêtre
        # courte ou avec des preuves/documentations longues. L'arbre et son détail
        # gardent une vraie surface de lecture et leurs propres défilements.
        self.page_scroll = QScrollArea()
        self.page_scroll.setWidgetResizable(True)
        self.page_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.page_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.page_scroll.setAccessibleName("Structure du projet : synthèse et référentiel")
        page = QWidget()
        self.page_scroll.setWidget(page)
        layout.addWidget(self.page_scroll, 1)
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 8, 0)
        layout.setSpacing(12)

        # Avancement : seulement ce que la feuille de route et les missions prouvent
        self.summary = QFrame()
        self.summary.setObjectName("Card")
        card = QVBoxLayout(self.summary)
        self._summary_layout = card
        card.setContentsMargins(12, 12, 12, 12)
        card.setSpacing(4)
        self.progress = label("Avancement du projet", "subtitle")
        self.figure = label("", "figure")
        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        foot = QVBoxLayout()
        foot.setSpacing(2)
        self.phases, self.steps = label("", "subtitle"), label("", "subtitle")
        foot.addWidget(self.phases)
        foot.addWidget(self.steps)
        heading = QHBoxLayout()
        heading.addWidget(self.figure, 1)
        heading.addWidget(self.progress)
        card.addLayout(heading)
        card.addWidget(self.bar)
        self.compact_work = label("", "subtitle")
        card.addWidget(self.compact_work)
        # Déclaré, à essayer, vérifié : trois choses différentes, jamais additionnées à l'écran.
        self.parts = QVBoxLayout()
        self.proof_details = DisclosureRow("Preuves, sources et écarts")
        self.proof_details.body_layout.addLayout(self.parts)
        self.proof_details.body_layout.addLayout(foot)
        self.next_row = QWidget()
        next_layout = QHBoxLayout(self.next_row)
        next_layout.setContentsMargins(0, 4, 0, 4)
        self.next_label = label("", "cardTitle")
        self.next_btn = QPushButton("Voir le chantier")
        self.next_btn.setObjectName("PrimaryButton")
        self.next_btn.clicked.connect(self.voir_prochaine)
        next_layout.addWidget(self.next_label, 1)
        next_layout.addWidget(self.next_btn)
        self.coverage_short = label("", "subtitle")
        couverture = QHBoxLayout()
        couverture.setSpacing(8)
        couverture.addWidget(self.coverage_short, 1)
        self.summary_more_btn = link("Priorité et preuves ↓")
        self.summary_more_btn.clicked.connect(self._voir_resume)
        couverture.addWidget(self.summary_more_btn)
        card.addLayout(couverture)
        self.roadmap_preview = DisclosureRow("Repères trouvés dans vos documents, à confirmer")
        self.roadmap_preview_text = label("", "subtitle")
        self.roadmap_preview.body_layout.addWidget(self.roadmap_preview_text)
        self.roadmap_preview.hide()
        self.analysis = label("", "muted")
        self.proof_details.body_layout.addWidget(self.analysis)
        self.ecarts = DisclosureRow("Écarts du référentiel")
        self.ecarts.hide()
        self.proof_details.body_layout.addWidget(self.ecarts)
        self.lecons = DisclosureRow("Enseignements des missions")
        self.lecons.hide()
        self.proof_details.body_layout.addWidget(self.lecons)
        self.analyses = DisclosureRow("Constats récents d’analyse")
        self.analyses.hide()
        self.proof_details.body_layout.addWidget(self.analyses)
        layout.addWidget(self.summary)

        # Référentiel absent ou proposition en attente : dit, avec l'action utile
        self.notice = QFrame()
        line = QHBoxLayout(self.notice)
        line.setContentsMargins(12, 8, 12, 8)
        line.setSpacing(16)
        self.notice_text = label()
        self.notice_btn = QPushButton()
        self.notice_btn.setObjectName("SoftButton")
        self.notice_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._notice_action = lambda: None
        self.notice_btn.clicked.connect(lambda: self._notice_action())
        line.addWidget(self.notice_text, 1)
        line.addWidget(self.notice_btn)
        layout.addWidget(self.notice)

        self.content = QWidget()
        content = QVBoxLayout(self.content)
        content.setContentsMargins(0, 0, 0, 0)
        content.setSpacing(8)
        tools = QHBoxLayout()
        tools.setSpacing(16)
        self.tree_title = label("Référentiel du projet", "sectionTitle")
        tools.addWidget(self.tree_title, 1)
        self.reference_btn, self.expand_btn = link("Ouvrir le document"), link("Tout déplier")
        self.reference_btn.setToolTip("Référentiel complet et historique des décisions")
        self.reference_btn.clicked.connect(self.reference_requested)
        self.expand_btn.clicked.connect(self._toggle_all)
        self.add_idea_btn = QPushButton("Ajouter une idée")
        self.add_idea_btn.setObjectName("SoftButton")
        self.add_idea_btn.setToolTip("Proposer une idée pour le projet, sans lancement automatique.")
        self.add_idea_btn.clicked.connect(lambda: self._ajouter_idee())
        tools.addWidget(self.add_idea_btn)
        tools.addWidget(self.reference_btn)
        tools.addWidget(self.expand_btn)
        content.addLayout(tools)
        filtres = QHBoxLayout()
        filtres.addWidget(label("Afficher", "subtitle"), 0)
        self.work_filter = QComboBox()
        self.work_filter.setAccessibleName("Filtrer les travaux du projet")
        self.work_filter.setMinimumWidth(255)
        self.work_filter.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        for titre, code in (
            ("Tout le référentiel", "all"),
            ("Travaux restants (version en cours)", "remaining"),
            ("À tester, vérifier ou intégrer", "check"),
            ("Bloqués ou suspendus", "blocked"),
            ("Réalisés", "done"),
            ("État à clarifier", "unknown"),
            ("Après la version en cours", "later"),
        ):
            self.work_filter.addItem(titre, code)
        self.work_filter.currentIndexChanged.connect(self._filter_work)
        filtres.addWidget(self.work_filter, 0)
        self.filter_info = label("", "subtitle")
        self.filter_info.hide()
        filtres.addWidget(self.filter_info)
        filtres.addStretch(1)
        content.addLayout(filtres)
        columns = QHBoxLayout()
        columns.setSpacing(16)
        self.tree = ReferenceTree()
        self.tree.setMinimumHeight(260)
        self.tree.currentItemChanged.connect(lambda current, _old: self._show(current))
        self.tree.itemExpanded.connect(lambda _item: self._expand_text())
        self.tree.itemCollapsed.connect(lambda _item: self._expand_text())
        columns.addWidget(self.tree, 6)
        self.detail = QScrollArea()
        self.detail.setWidgetResizable(True)
        self.detail.setFrameShape(QFrame.Shape.NoFrame)
        self.detail.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.detail.setMinimumWidth(240)
        columns.addWidget(self.detail, 3)
        content.addLayout(columns, 1)
        layout.addWidget(self.content, 1)
        # The complete introduction is still available, but no longer takes
        # the first viewport away from the actual hierarchy.
        self.summary_details = QFrame()
        self.summary_details.setObjectName("Card")
        info = QVBoxLayout(self.summary_details)
        info.setContentsMargins(12, 12, 12, 12)
        info.setSpacing(4)
        info.addWidget(label("Priorité et preuves du projet", "sectionTitle"))
        info.addWidget(self.next_row)
        info.addWidget(self.roadmap_preview)
        info.addWidget(self.proof_details)
        layout.addWidget(self.summary_details)
        self._bottom = QWidget()
        layout.addWidget(self._bottom, 1)

    def update_structure(self, project, data: dict | None) -> None:
        from method import RENSEIGNEES, plural

        from ..models import PROJECT_KINDS, PROJECT_PHASE_LABELS

        kind = getattr(project, "kind", "unspecified")
        previous_lifecycle = getattr(self, "_lifecycle_state", "active")
        self._lifecycle_state = getattr(project, "lifecycle_state", "active")
        closed = self._lifecycle_state != "active"
        self._idea_scope = (project.project_id, project.root_path) if project and data is not None and not closed else None
        self.add_idea_btn.setVisible(not closed)
        kind_label = " · " + PROJECT_KINDS[kind] if kind in PROJECT_PHASE_LABELS else ""
        self.title.setText(f"{'Projet terminé (déclaré)' if closed else 'Projet actif'} · {project.name}{kind_label}" if project else "Aucun projet actif")
        if data and kind in PROJECT_PHASE_LABELS:
            labels = PROJECT_PHASE_LABELS[kind]
            # Changer uniquement les intitulés de présentation, pas l'identité ni les preuves du référentiel.
            # Une trace technique absente n'établit pas l'absence de résultat non logiciel.
            nodes = []
            for node in data["nodes"]:
                adapted = {**node, "label": labels.get(node["id"], node["label"])}
                if node["id"] in labels and not node["children"] and node["state"] in ("Absent", "Non détecté"):
                    adapted.update(state="Non documenté", tone="none", lines=[("État", "Aucun élément de référence enregistré dans cette rubrique. Ce constat ne prouve pas l'absence de résultat."), *node["lines"]])
                nodes.append(adapted)
            data = {**data, "nodes": nodes}
        self._next_id = data.get("next_id") if data else None
        ancienne_couverture = self._couverture
        self._couverture = data.get("couverture", "indisponible") if data else "indisponible"
        self._lire_ecarts = data.get("ecarts_mission") if data else None
        for widget in (self.content, self.summary, self.summary_details):
            widget.setVisible(data is not None)
        self._bottom.setVisible(data is None)
        if data is None:
            self.roadmap_preview.hide()
            self.roadmap_preview_text.clear()
            self._nodes = None
            self._known_open = None
            self._notice("Aucun projet actif." if project is None else
                         "La structure n'est pas disponible pour ce projet : son dossier n'est pas renseigné.",
                         "Choisir un projet", lambda: self.navigate_requested.emit("projects"))
            return
        av = data.get("avancement") or {}
        preview = data.get("roadmap_preview") or []
        documented, axes, doc_focus = documentary_roadmap(data["nodes"])
        self.tree_title.setText("Feuille de route et référentiel" if documented else "Référentiel du projet")
        self.roadmap_preview.setVisible(bool(preview))
        self.roadmap_preview_text.setText("\n".join(f"{i+1}. {repere_texte(row)}" for i,row in enumerate(preview)))
        if documented and av.get("total"):
            self.compact_work.setText(f"Référentiel enregistré : {plural(av['total'], 'étape')} · {travail_texte(av)}")
        elif documented:
            groups = [n for n in documented if n.get("document_group")]
            what = " · ".join(f"{n['label']} : {len(n['children'])}" for n in groups[:2])
            self.compact_work.setText((what or f"{plural(sum(not n.get('document_group') for n in documented), 'repère documentaire')} à confirmer")
                                      + " · aucune étape confirmée pour l'instant.")
        elif preview:
            # Un document est une source à consulter, pas une étape prouvée.
            self.compact_work.setText("Aucune étape confirmée pour l'instant.")
        elif kind in PROJECT_PHASE_LABELS and not av.get("total") and project.description:
            objective = sans_balises(project.description)
            self.compact_work.setText("Objectif déclaré : " + objective[:240] + ("…" if len(objective) > 240 else ""))
        else:
            self.compact_work.setText(travail_texte(av))
        coverage = data.get("couverture")
        self.coverage_short.setText(("Périmètre incomplet : ces repères ne valent pas validation." if documented else "Périmètre incomplet : seules les étapes connues sont affichées.") if coverage == "incomplete" else
                                    "Périmètre non mesuré." if coverage != "complete" else "")
        self.coverage_short.setVisible(coverage != "complete")
        visible = av.get("presentation") or av
        projet = visible.get("projet_pct")
        # Le pourcentage n'existe que sur un périmètre explicite : les étapes
        # feuilles du référentiel, acquis historiques justifiés compris. Les
        # missions AI Coordinator restent un compteur séparé.
        montre = visible.get("pct_affiche")
        # Only suppress common row labels while their explicit shared legend
        # replaces them. A mixed measured reference retains individual states.
        synthese_doc = bool(documented and not (projet is not None and montre is not None))
        if synthese_doc != getattr(self, "_compact_summary", None):
            self._compact_summary = synthese_doc
            self.tree.documentary_context = synthese_doc
            self.tree.viewport().update()
            self.summary.setObjectName("" if synthese_doc else "Card")
            self._summary_layout.setContentsMargins(*((0, 0, 0, 0) if synthese_doc else (12, 12, 12, 12)))
            self.figure.setProperty("role", "sectionTitle" if synthese_doc else "figure")
            for widget in (self.summary, self.figure):
                widget.style().unpolish(widget)
                widget.style().polish(widget)
        if projet is not None and montre is not None:
            # Déclaré par des documents et vérifié par une mission ne se confondent jamais.
            self.progress.setText("Avancement recensé du projet")
            self.figure.setText(f"{montre} %")
            self.bar.setVisible(True)
            self.bar.setValue(montre)
        elif documented:
            self.progress.setText("Repères documentaires à confirmer")
            self.figure.setText(plural(len(axes), "axe") + " documenté" + ("s" if len(axes) > 1 else "")
                                if axes else "Feuille de route retrouvée")
            self.bar.setVisible(False)
        elif projet is not None:
            # Des sections fondatrices ne sont citées par aucune étape, ou la couverture n'est pas mesurée :
            # un pourcentage dirait un périmètre complet. Les étapes répertoriées et les manques le remplacent.
            self.progress.setText("Périmètre connu")
            self.figure.setText(plural(av["total"], "étape") + " répertoriée" + "s" * (av["total"] > 1))
            self.bar.setVisible(False)
        else:
            self.progress.setText("Avancement du projet")
            self.figure.setText("À structurer" if preview else "À organiser" if kind in PROJECT_PHASE_LABELS else "Inconnu")
            self.bar.setVisible(False)
        settled = sum(node["state"] in RENSEIGNEES for node in data["nodes"])      # par l'état, jamais par la couleur
        seen = [node["state"] for node in data["nodes"]]
        self.phases.setText(", ".join([f"{len(seen)} rubriques", plural(settled, "renseignée")] + [
            f"{seen.count(state)} {word}{'s' * (state != 'À confirmer' and seen.count(state) > 1)}"
            for state, word in (("À confirmer", "à confirmer"), ("Détecté", "détectée"), ("Absent", "absente"),
                                ("Non détecté", "non détectée"))
            if state in seen]))
        if projet is not None:
            attente, acceptees = visible.get("a_tester", 0), visible.get("acceptees", 0)
            parts = [(visible["prouvees"], "Vérifiées par une mission", "status_ok" if visible["prouvees"] else "text_primary"),
                     (visible["historiques"], "Déclarées réalisées", "text_primary"),
                     (acceptees, "Intégrées avec réserves acceptées", "status_ok" if acceptees else "text_primary"),      # acceptées et intégrées : aucune action
                     (attente, "À vérifier ou intégrer", "status_wait" if attente else "text_primary"),
                     (visible["ouvertes"] - attente - visible.get("inconnues", 0), "Autres étapes ouvertes", "text_primary"),
                     *([(visible["inconnues"], "État non précisé", "text_primary")] if visible.get("inconnues") else [])]
            if parts != self._parts:
                self._parts = parts
                vider(self.parts)
                self.parts.addWidget(chiffres([(str(n), caption, tone) for n, caption, tone in parts]))
            self.steps.setText(", ".join(filter(None, (
                f"{visible['prouvees']} sur {av['total']} étapes prouvées par une mission"
                + (" (version en cours)" if av.get("plus_tard") else ""),
                f"{av['plus_tard']} prévue{'s' * (av['plus_tard'] > 1)} après, à part" if av.get("plus_tard") else "",
                f"{av['sans_essai_reel']} réalisée{'s' * (av['sans_essai_reel'] > 1)} sans essai réel, à vérifier" if av.get("sans_essai_reel") else "",
                f"et hors feuille de route, {plural(av['hors_etapes'], 'règle vérifiée')} par une mission" if av.get("hors_etapes") else "",
            ))))
        else:
            self._parts = None
            vider(self.parts)
            self.steps.setText("Aucune feuille de route validée")
        ecarts = data.get("incoherences") or ()
        sources = data.get("sources_indisponibles") or []
        manques = manques_texte(data) if projet is not None else ""
        if data.get("couverture") == "incomplete" and not data.get("manquent") and not data.get("a_classer"):
            manques = ""  # absence de source ou d'un ancien énoncé
        # A stale or absent confirmed next step does not conceal an explicitly
        # written priority. Its button shows a documentary node, not a launch.
        priorite_doc = bool(preview and documented and
                            (not self._next_id or data.get("next_state") == "À actualiser"))
        if priorite_doc:
            first = preview[0]
            source = f"{first['source']}:{first['line']}"
            match = next((n for n in documented if any(c == "Sources" and source in v.split(" ; ")
                                                       for c, v in n.get("lines", ()))), None)
            self._next_id = match["id"] if match else doc_focus
            excerpt = sans_balises(first["text"])
            self.next_label.setText(f"Priorité documentée (à confirmer) : {excerpt[:135]}{'…' if len(excerpt) > 135 else ''}")
            self.next_btn.setText("Voir la source" if match else "Voir la feuille de route")
        else:
            self.next_btn.setText("Voir le chantier")
            self.next_label.setText(f"Prochaine étape : {data['next']}" +
                                    (f" · {data['next_state']}" if data.get("next_state") else "") if data.get("next") else "")
        self.next_btn.setVisible(bool(self._next_id) and not closed)
        self.next_row.setVisible(bool(self._next_id) and not closed)
        lignes = [manques] if manques else []
        if "exigences" in data:
            etat = {"complete": "complète sur les documents lus", "incomplete": "incomplète",
                    "indisponible": "inconnue"}[data["couverture"]]
            lignes.append(f"Couverture documentaire {etat}")
            lignes.append("Exigences suivies (registre) · " + bilan_exigences(data["exigences"]))
            if data["ecarts_exigences"]["illisibles"]:
                lignes.append("Suivi incomplet · registre ou sources indisponibles")
        if data["analysis"]:
            lignes.append(data["analysis"])
        if ecarts:
            lignes.append(f"{plural(len(ecarts), 'incohérence')} à consolider")
        if sources:
            lignes.append("Lecture des sources incomplète")
        self.ecarts.setVisible(bool(ecarts or sources))
        self.ecarts.clear_body()
        self.ecarts.set_title("Sources et écarts" if sources else "Écarts du référentiel",
                              meta="" if sources else str(len(ecarts)))
        if sources:
            self.ecarts.body_layout.addWidget(label("\n".join(sources), "subtitle"))
        for e in ecarts:
            self.ecarts.body_layout.addWidget(label((f"{e['titre']} : " if e.get("titre") else "") + e["detail"], "subtitle"))
        # Une livraison non intégrée n'est pas une nouvelle correction de code.
        corriger = [e for e in ecarts if e.get("type") != "source_en_attente"]
        if any(e.get("type") == "source_en_attente" for e in ecarts):
            voir = link("Examiner les livraisons dans Missions")
            voir.clicked.connect(lambda: self.navigate_requested.emit("missions"))
            self.ecarts.body_layout.addWidget(voir)
        if corriger and not closed:
            consolider = link("Préparer une consolidation des écarts affichés")
            details = "\n".join(f"- {e['titre'] + ' : ' if e.get('titre') else ''}{e['detail']}" for e in corriger)
            consolider.clicked.connect(lambda _checked=False, texte=details: self.action_requested.emit("consolider", texte))
            self.ecarts.body_layout.addWidget(consolider)
        self.analysis.setText(" · ".join(lignes) or "Aucune analyse réalisée.")
        self._montrer_lecons(data.get("lecons"))
        analyses = data.get("analyses_recentes") or []
        if analyses != self._analyses:
            self._analyses = analyses
            self.analyses.clear_body()
            self.analyses.setVisible(bool(analyses))
            self.analyses.set_title("Constats récents d’analyse", meta=plural(len(analyses), "analyse") if analyses else "")
            if analyses:
                self.analyses.body_layout.addWidget(label(
                    "Constats issus de missions d'analyse, à examiner : ils ne modifient pas automatiquement le référentiel.", "subtitle"))
                for a in analyses:
                    self.analyses.body_layout.addWidget(label(a["titre"], "cardTitle"))
                    self.analyses.body_layout.addWidget(label(sans_balises(a["texte"]), "subtitle"))
                    bouton = link("Voir le résultat et les suites")
                    bouton.clicked.connect(lambda _checked=False, ident=a["id"]: self.mission_requested.emit(ident))
                    self.analyses.body_layout.addWidget(bouton)
                # Le résultat reste accessible directement, sans pousser l'arbre sous de longs extraits.
                # La mission d'analyse affiche déjà le texte complet ouvert.
                self.analyses.set_expanded(False)
        if closed:
            self._notice("Projet déclaré terminé : preuves et historique conservés. Rouvrez-le pour une évolution.",
                         "Gérer le projet", lambda: self.navigate_requested.emit("projects"))
        elif data["waiting"]:
            self._notice(f"Une proposition attend votre réponse : {plural(data['proposed'], 'élément')} à confirmer."
                         if data["proposed"] else "Une proposition attend votre réponse.",
                         "Ouvrir la proposition", lambda: self.navigate_requested.emit("scoping"),
                         tone="status_wait")
        elif data["empty"] and kind in PROJECT_PHASE_LABELS:
            self._notice("Aucune étape validée pour ce résultat. Organisez uniquement les étapes utiles et les preuves attendues.",
                         "Organiser les étapes", lambda: self.action_requested.emit("fondations", ""), tone="status_wait")
        elif data.get("document_tree"):
            self._notice("Structure issue des documents, à confirmer.", "Approfondir avec une IA",
                         lambda: self.action_requested.emit("reprise_detail", ""), tone="status_wait")
        elif data["empty"] and data["found"]:
            self._notice("Ce projet a déjà des fondations dans ses fichiers. Une analyse les reprend, puis vous les "
                         "confirmez.", "Reprendre l'existant",
                         lambda: self.action_requested.emit("reprise", ""), tone="status_wait")
        elif data["empty"]:
            self._notice("Référentiel incomplet : aucune décision validée pour ce projet.",
                         "Établir les fondations",
                         lambda: self.action_requested.emit("fondations", ""), tone="status_wait")
        elif ecarts:
            self._notice(f"{plural(len(ecarts), 'écart')} entre le référentiel et le projet. Examinez les faits avant de demander une correction.",
                         "Voir les écarts", self._voir_ecarts, tone="status_wait")
        elif data.get("changes"):
            manquent = data.get("manquent") or 0
            self._notice(f"{plural(data['changes'], 'document')} du projet "
                         + ("ont" if data["changes"] > 1 else "a") + " changé depuis la dernière reprise"
                         + (f", et {plural(manquent, 'section')} de vos documents fondateurs "
                            + ("ne sont citées" if manquent > 1 else "n'est citée") + " par aucun élément" if manquent else "") + ". "
                         "L'actualisation ne relit que ce qui a changé.",
                         "Actualiser", lambda: self.action_requested.emit("reprise", ""), tone="status_wait")
        elif data.get("perimees"):
            n = data["perimees"]
            self._notice(f"{plural(n, 'élément')} dont la source a changé : ancien état conservé, à reconfirmer.",
                         "Relire les sources", lambda: self.action_requested.emit("reprise", ""), tone="status_wait")
        elif data.get("manquent"):
            self._notice("Couverture documentaire partielle. Ce ne sont pas des travaux à réaliser.",
                         "Voir les sources", self._voir_couverture)
        else:
            self.notice.hide()
        self.reference_btn.setVisible(not data["empty"])
        changed = project.project_id != self._project or previous_lifecycle != self._lifecycle_state
        # A document hierarchy can be present alongside approved work. On entry,
        # show the whole roadmap, not a workflow-only filter concealing its axes.
        axes_documentaires = bool(documented)
        axes_a_ouvrir = axes_documentaires and (changed or not documentary_roadmap(self._nodes)[0])
        ouverture_connue = bool(av.get("ouvertes"))
        devenue_actionnable = ouverture_connue and not self._known_open
        self._known_open = ouverture_connue
        if changed or devenue_actionnable or axes_a_ouvrir:
            self.work_filter.blockSignals(True)
            cible = "remaining" if av.get("ouvertes") and not axes_documentaires else "all"
            self.work_filter.setCurrentIndex(self.work_filter.findData(cible))
            self.work_filter.blockSignals(False)
        if data["nodes"] == self._nodes and not changed:
            if ancienne_couverture != self._couverture:
                self._filter_work()
            if self._ecarts_mission is not None:
                self._ecarts_mission.actualiser()  # le journal peut changer sans modifier l'arbre
            return
        opened = set() if changed else {self._node(i)["id"] for i in self._items()
                                        if i.isExpanded()}
        current = None if changed or devenue_actionnable or self.tree.currentItem() is None else self._node(self.tree.currentItem())["id"]
        self._project, self._nodes = project.project_id, data["nodes"]
        self.tree.clear()
        for node in self._nodes:
            self.tree.addTopLevelItem(self._item(node))
        for item in self._items():
            node = self._node(item)
            item.setExpanded(node["id"] in opened or (changed and node["id"] == "developpement")
                             or (axes_a_ouvrir and node["id"] in ("route", "route:documents")))
            if node["id"] == current:
                self.tree.setCurrentItem(item)
        if self.tree.currentItem() is None:
            self.tree.setCurrentItem(self.tree.topLevelItem(0))
        self._filter_work()
        if axes_a_ouvrir and doc_focus:
            choix = next((i for i in self._items() if self._node(i)["id"] == doc_focus and not i.isHidden()), None)
            if choix is not None:
                # Show an actual axis's information instead of an empty
                # documentary container; the parent remains the scroll origin.
                first_axis = next((i for i in self._items() if self._node(i) in axes and not i.isHidden()), None)
                self.tree.setCurrentItem(first_axis or choix)
                self.tree.scrollToItem(choix, QTreeWidget.ScrollHint.PositionAtTop)
        elif (changed or devenue_actionnable) and self._next_id:
            choix = next((i for i in self._items() if self._node(i)["id"] == self._next_id and not i.isHidden()), None)
            if choix is not None:
                parent = choix.parent()
                while parent is not None:
                    parent.setExpanded(True)
                    parent = parent.parent()
                self.tree.setCurrentItem(choix)
                self.tree.scrollToItem(choix)
        self._expand_text()

    def _montrer_lecons(self, lu: dict | None) -> None:
        """Constats répétés du projet : texte, missions sources, dernière date et état, avec le bouton qui le retire ou le
        rétablit. Une observation (une seule mission) n'est pas un enseignement : elle n'est pas montrée."""
        from method import plural
        from telemetrie import LESSONS_RECENT

        lecons = [x for x in (lu or {}).get("lecons", []) if x["etat"] != "observation"]
        # Transmis : ce que le bloc borné laisse vraiment passer (service.lecons), pas chaque constat actif.
        envoyes = set((lu or {}).get("transmis", ()))
        lecons = [dict(x, etat="omis") if x["etat"] == "actif" and x["cle"] not in envoyes else x for x in lecons]
        vus = None if lu is None else (lu.get("erreur"), lu.get("illisibles"), [
            (x["cle"], x["texte"], x["etat"], tuple(x["provenance"]), x["derniere_le"]) for x in lecons])
        if vus == self._lecons:
            return          # relu toutes les trois secondes pendant une mission : rien n'est reconstruit sans changement
        self._lecons = vus
        self.lecons.clear_body()
        self.lecons.setVisible(lu is not None)
        if lu is None:
            return
        etats = {"actif": "Transmis au cadrage et aux missions", "retiré": "Retiré : n'est plus transmis",
                 "ancien": f"Ancien : n'est plus transmis, absent des {LESSONS_RECENT} dernières missions terminées",
                 "inconnu": "Non transmis : les retraits n'ont pas pu être lus",
                 "omis": "Non transmis : le bloc des constats répétés, de longueur limitée, est déjà plein"}
        transmis = sum(x["etat"] == "actif" for x in lecons)
        self.lecons.set_title("Enseignements des missions", meta=f"{transmis} transmis" if lecons else "")
        body = self.lecons.body_layout
        if lu.get("erreur"):
            body.addWidget(label(lu["erreur"], "subtitle"))
        if lu.get("illisibles"):
            n = lu["illisibles"]
            body.addWidget(label(f"{plural(n, 'étape')} de correction illisible{'s' * (n > 1)} : "
                                 "leurs constats ne sont pas comptés.", "muted"))
        if not lecons:
            body.addWidget(label("Aucun constat répété pour l'instant.", "muted"))
        for x in lecons:
            row = QWidget()
            line = QHBoxLayout(row)
            line.setContentsMargins(0, 0, 0, 0)
            line.setSpacing(16)
            texte = QVBoxLayout()
            texte.setSpacing(2)
            texte.addWidget(label(x["texte"]))
            quand = "/".join(reversed(x["derniere_le"].split("-"))) if x["derniere_le"] else "date inconnue"
            texte.addWidget(label(f"{etats.get(x['etat'], x['etat'])} · missions {', '.join(x['provenance'])} · "
                                  f"dernière le {quand}", "muted"))
            line.addLayout(texte, 1)
            if x["etat"] in ("actif", "omis", "ancien", "retiré") and not lu.get("erreur"):
                retirer = x["etat"] != "retiré"
                bouton = link("Ne plus transmettre" if retirer else "Transmettre à nouveau")
                bouton.clicked.connect(lambda _checked=False, cle=x["cle"], r=retirer: self.lecon_toggled.emit(cle, r))
                line.addWidget(bouton, 0, Qt.AlignmentFlag.AlignTop)
            body.addWidget(row)

    def _voir_resume(self) -> None:
        self.page_scroll.verticalScrollBar().setValue(self.summary_details.mapTo(self.page_scroll.widget(), QPoint()).y())

    def _voir_couverture(self) -> None:
        self.proof_details.set_expanded(True)
        self.page_scroll.ensureWidgetVisible(self.proof_details)

    def _voir_ecarts(self) -> None:
        """Examine les preuves ; ne cree aucune demande ni appel IA."""
        self.proof_details.set_expanded(True)
        self.ecarts.set_expanded(True)
        self.page_scroll.ensureWidgetVisible(self.ecarts)

    def _notice(self, text: str, action: str, handler, tone: str | None = None) -> None:
        self.notice_text.setText(text)
        # Un avis sans teinte est neutre : le bleu ne dit qu'une activité réelle.
        poser_etat(self.notice, {"status_alert": "danger", "status_wait": "warning", "status_ok": "success", "accent": "running"}.get(tone, "neutral"))
        self.notice_btn.setText(action)
        self._notice_action = handler
        self.notice.show()

    @staticmethod
    def _node(item: QTreeWidgetItem) -> dict:
        return item.data(0, NODE)

    def _item(self, node: dict) -> QTreeWidgetItem:
        item = QTreeWidgetItem([node["label"]])
        item.setData(0, NODE, node)
        source = source_documentaire(node)
        etat = "Source" if source else node["state"]
        item.setData(0, Qt.ItemDataRole.AccessibleTextRole, f"{node['label']}, {etat}")
        item.setToolTip(0, f"{node['label']}\n{etat}" +
                        (f" · {node.get('perimetre') or self.tree.resume(node)}" if node["children"] and not source else ""))
        for child in node["children"]:
            item.addChild(self._item(child))
        return item

    def _items(self) -> list[QTreeWidgetItem]:
        found, queue = [], [self.tree.topLevelItem(i) for i in range(self.tree.topLevelItemCount())]
        while queue:
            item = queue.pop(0)
            found.append(item)
            queue += [item.child(i) for i in range(item.childCount())]
        return found

    def voir_prochaine(self) -> None:
        if not self._next_id:
            return
        self.work_filter.setCurrentIndex(0)
        item = next((i for i in self._items() if self._node(i)["id"] == self._next_id), None)
        if item is not None:
            parent = item.parent()
            while parent is not None:
                parent.setExpanded(True)
                parent = parent.parent()
            self.tree.setCurrentItem(item)
            self.tree.scrollToItem(item)
            self.page_scroll.verticalScrollBar().setValue(self.content.mapTo(self.page_scroll.widget(), QPoint()).y())

    def _filter_work(self) -> None:
        """Les filtres portent sur les feuilles réelles de la feuille de route.
        Ils gardent leurs parents visibles ; un état inconnu ne devient pas un acquis."""
        import method

        mode = self.work_filter.currentData()
        items = self._items() if hasattr(self, "tree") else []
        if not mode or mode == "all":
            for item in items:
                item.setHidden(False)
            self.filter_info.hide()
            self._expand_text()
            return
        def correspond(p):
            if not p:
                return False
            etat = p["etat"]
            if mode == "later":
                return not p["version_courante"]
            if not p["version_courante"]:
                return False
            return {
                "remaining": etat not in (*method.FAIT, method.ACCEPTE),
                "check": etat in ("à tester", "à vérifier", "à intégrer", method.NON_VERIFIABLE),
                "blocked": etat in ("bloqué", "suspendu"),
                "done": etat in (*method.FAIT, method.ACCEPTE),
                "unknown": etat == method.INCONNU,
            }.get(mode, False)
        matching = [i for i in items if correspond(self._node(i).get("pilotage"))]
        visible = set()
        for item in matching:
            visible.add(self._node(item)['id'])
            parent = item.parent()
            while parent is not None:
                visible.add(self._node(parent)['id'])
                parent.setExpanded(True)
                parent = parent.parent()
            # Les missions liées à l'étape restent consultables.
            for j in range(item.childCount()):
                visible.add(self._node(item.child(j))['id'])
        for item in items:
            item.setHidden(self._node(item)['id'] not in visible)
        current = self.tree.currentItem()
        if current is None or current.isHidden():
            self.tree.setCurrentItem(matching[0] if matching else None)
        n = len(matching)
        self.filter_info.setText((f"{n} étape{'s' if n != 1 else ''} connue{'s' if n != 1 else ''}"
                                  if n else "Aucune étape connue dans ce filtre"))
        self.filter_info.show()
        self._expand_text()

    def _ajouter_idee(self, node=None) -> None:
        scope = self._idea_scope
        if scope is None:
            return
        cible = f"{node['label']} — {node['state']}" if node else "le projet actif"
        texte, ok = QInputDialog.getMultiLineText(
            self, "Ajouter une idée", f"Votre idée pour {cible} :")
        if not ok or not texte.strip():
            return
        if scope != self._idea_scope:
            # A modal dialog processes UI events. The active project may have
            # changed meanwhile, so never send a draft to the new project's flow.
            avertissement = QMessageBox(self)
            avertissement.setWindowTitle("Projet modifi\u00e9 pendant la saisie")
            avertissement.setIcon(QMessageBox.Icon.Warning)
            avertissement.setText("Le projet a chang\u00e9. Aucune id\u00e9e n'a \u00e9t\u00e9 envoy\u00e9e. Revenez au projet d'origine pour la proposer.")
            avertissement.setDetailedText(texte)
            avertissement.exec()
            return
        contexte = (f"Élément du référentiel {node['id']} : {node['label']} ({node['state']})."
                    if node else "Projet actif : déterminer le rattachement le plus pertinent dans le référentiel.")
        self.action_requested.emit("idee", f"{contexte}\n\nIdée de l'utilisateur : {texte.strip()}")

    def _all_open(self) -> bool:
        return all(i.isExpanded() for i in self._items() if i.childCount() and not i.isHidden())

    def _toggle_all(self) -> None:
        self.tree.collapseAll() if self._all_open() else self.tree.expandAll()
        self._expand_text()

    def _expand_text(self) -> None:
        self.expand_btn.setVisible(any(i.childCount() and not i.isHidden() for i in self._items()))
        self.expand_btn.setText("Tout replier" if self._all_open() else "Tout déplier")

    @staticmethod
    def _actions_pour(node: dict) -> list[dict]:
        """Actions réellement possibles pour cet état, sans doublon ni effet caché.

        Chaque action prépare la demande existante avec l'élément concerné ;
        aucune n'appelle une IA avant l'envoi, aucune ne modifie le projet.
        """
        etat = node.get("state", "")
        if etat in ("En attente", "Suspendue", "Votre décision est attendue") and "contexte" in node:
            etat = "En cours"      # une étape dont la mission est en main : les mêmes actions qu'avant (D66)
        propositions = {
            ("À réaliser", "Sous-étapes à terminer", "Réalisation commencée"): [dict(icon="encours", title="Poursuivre ce chantier",
                                   detail="Reprend son objectif, ses prérequis et le travail déjà fait.", action="poursuivre")],
            ("À confirmer",): [dict(icon="audit", title="Analyser les travaux restants",
                                    detail="La proposition en attente, relue avec les sources du projet.", action="audit")],
            ("En cours",): [dict(icon="encours", title="Poursuivre ce chantier",
                                 detail="Reprend son objectif, ses prérequis et le travail déjà fait.", action="poursuivre")],
            ("À vérifier", "À tester"): [dict(icon="tests", title="Vérifier les acquis",
                                   detail="Ouvre les mesures réelles du projet, sans mission ni appel IA.", action="tests"),
                              dict(icon="encours", title="Poursuivre ce chantier",
                                   detail="Reprend son objectif, ses prérequis et le travail déjà fait.", action="poursuivre")],
            ("Déjà réalisé",): [dict(icon="documentation", title="Consulter les sources",
                                     detail="Relit les documents qui fondent cet acquis historique.", action="documentation")],
            ("État non précisé", "À actualiser", "Présence non vérifiable"): [
                dict(icon="audit", title="Clarifier l'état réel",
                     detail="Vérifie les sources et les preuves sans supposer que le travail est terminé.", action="audit")],
            ("Bloqué", "Obstacle"): [dict(icon="echec", title="Examiner le blocage",
                                          detail="Cherche la cause réelle et ce qui peut la lever.", action="audit")],
            ("Suspendu",): [dict(icon="suspendre", title="Préparer la reprise",
                                 detail="Ce qu'il faut pour reprendre ce chantier sans rien perdre.", action="poursuivre")],
        }
        for etats, cartes in propositions.items():
            if etat in etats:
                return cartes
        return []

    def _show(self, item: QTreeWidgetItem | None) -> None:
        self._ecarts_mission = None
        body = QFrame()
        body.setObjectName("OutlineCard")
        column = QVBoxLayout(body)
        column.setContentsMargins(12, 12, 12, 12)
        column.setSpacing(8)
        if item is not None:
            node = self._node(item)
            column.addWidget(label("DÉTAIL", "eyebrow"))
            column.addWidget(label(node["label"], "sectionTitle"))
            source = source_documentaire(node)
            state = label("Source à consulter" if source else node["state"])
            if not source:
                state.setStyleSheet(f"color: {PALETTE[teinte_de(node)[1]]};")
            column.addWidget(state)
            axe = ('Rôle', 'Axe principal') in node.get('lines', ())
            if axe and node["state"] == DOC_STATE:
                refs = next((v.split(" ; ") for k, v in node["lines"] if k == "Sources"), [])
                if refs:
                    source_label = label("Document : " + refs[0] + (f" · +{len(refs)-1} source(s)" if len(refs)>1 else ""), "muted")
                    source_label.setToolTip("\n".join(refs))
                    column.addWidget(source_label)
                if getattr(self, "_lifecycle_state", "active") == "active":
                    ajout = link("Préparer une idée pour cet axe")
                    ajout.clicked.connect(lambda _checked=False, cible=node: self._ajouter_idee(cible))
                    column.addWidget(ajout)
            # Une action prépare la demande existante, avec l'élément concerné ;
            # aucun appel IA avant l'envoi, aucune modification avant confirmation.
            cartes = self._actions_pour(node)[:2] if not source and getattr(self, "_lifecycle_state", "active") == "active" else []
            contexte = f"Élément concerné : {node['label']} ({node['state']}). "
            for carte in cartes:
                card = ActionCard(carte["icon"], carte["title"], carte["detail"])
                idee = node.get("contexte", contexte)
                card.clicked.connect(lambda _checked=False, cle=carte["action"], idee=idee:
                                     self.action_requested.emit(cle, idee))
                column.addSpacing(8)
                column.addWidget(card)
            if fiches := node.get("exigences"):
                column.addWidget(label("Exigences suivies (registre) · " + bilan_exigences(fiches)))
                suivi = DisclosureRow("Exigences et preuves")
                texte = label("\n\n".join(detail_exigence(f) for f in sorted(fiches, key=lambda f: f["conformite"] == "conforme")))
                texte.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                suivi.body_layout.addWidget(texte)
                column.addWidget(suivi)
            if "objectif" in node and self._lire_ecarts:
                column.addWidget(label("Objectif", "muted"))
                column.addWidget(label(sans_balises(node["objectif"]) if node["objectif"] else "Objectif non enregistré."))
                self._ecarts_mission = EcartsMission(self._lire_ecarts, node["id"])
                column.addWidget(self._ecarts_mission)
            preuves = DisclosureRow("Sources et historique")
            for caption, texte in node["lines"]:
                if caption == "Contenu" and sans_balises(texte).strip() == node["label"].strip():
                    continue
                target = preuves.body_layout if caption in ("Sources", "Origine et décisions", "Preuve d’origine") else column
                target.addSpacing(4)
                target.addWidget(label("Selon le document : " + caption if axe and node["state"] == DOC_STATE and caption not in ("Sources", "Rôle", "État") else caption, "muted"))
                value = label(sans_balises(texte))
                value.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                target.addWidget(value)
            for number, run_id in enumerate(node["runs"], 1):
                button = QPushButton("Ouvrir la mission" + (f" {number}" if len(node["runs"]) > 1 else ""))
                button.setObjectName("SoftButton")
                button.setIcon(icon("missions", PALETTE["nav_active"]))
                button.setCursor(Qt.CursorShape.PointingHandCursor)
                button.clicked.connect(lambda _checked=False, key=run_id: self.mission_requested.emit(key))
                column.addSpacing(8)
                column.addWidget(button)
            # Une idée contextualisée ne crée ni exigence ni mission d'office.
            if getattr(self, "_lifecycle_state", "active") == "active" and (node["id"].startswith("M") or node["id"] in ("vision", "exigences", "architecture", "route",
                                                           "developpement", "qualite", "livraison")):
                ajout = link("Ajouter une idée ici")
                ajout.clicked.connect(lambda _checked=False, cible=node: self._ajouter_idee(cible))
                column.addWidget(ajout)
            if preuves.body_layout.count():
                column.addWidget(preuves)
        column.addStretch()
        self.detail.setWidget(body)
