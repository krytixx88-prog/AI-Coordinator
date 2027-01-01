"""Document clues remain local, literal, provisional and bounded."""
from pathlib import Path
import pytest
from workspace import roadmap_preview


def test_prefers_tasks_and_retains_explicit_remaining_tail(tmp_path):
    p=tmp_path/'TASKS.md'
    p.write_text("# Taches\n## Prochaines étapes du joueur\n1. **But livré** : "+"contexte historique "*20+". Restent [deux raccords](docs/lien.md) et le test.\n2. **Tester le moteur** : preuve en attente.\n- [x] Ne pas reprendre\n3. Ajouter une idée.\n## Historique\n- Vieille tâche\n",encoding='utf8')
    (tmp_path/'ROADMAP.md').write_text('## Prochaines étapes\n- Autre ancien plan\n',encoding='utf8')
    rows=roadmap_preview(tmp_path,{'route':['ROADMAP.md','TASKS.md']})
    assert [r['line'] for r in rows]==[3,4,6]
    assert all(r['source']=='TASKS.md' and r['heading']=='Prochaines étapes du joueur' for r in rows)
    assert rows[0]['text']=='But livré — Restent deux raccords et le test.'
    assert len(rows)==3 and 'Ne pas reprendre' not in str(rows) and 'Vieille tâche' not in str(rows)


def test_no_invented_steps_or_history_or_fenced_code(tmp_path):
    (tmp_path/'TASKS.md').write_text('# Taches\n## Historique\n### Prochaines étapes\n- Ancien plan\n## Notes\n```markdown\n## Prochaines étapes\n- faux code\n```\n## Prochaines actions\n- [x] Déjà fini\n- [ ] Relire le contrat\n### Plus tard\n- Pas maintenant\n',encoding='utf8')
    rows=roadmap_preview(tmp_path,{'route':['TASKS.md']})
    assert [r['text'] for r in rows]==['Relire le contrat']
    assert roadmap_preview(tmp_path,{'route':[]})==[]
    assert roadmap_preview(tmp_path,{'route':['TASKS.md']},limit=0)==[]


def test_unreadable_protected_traversal_and_link_are_excluded(tmp_path):
    root=tmp_path/'project';root.mkdir(); outside=tmp_path/'TASKS.md';outside.write_text('## Next steps\n- Private outside\n',encoding='utf8')
    (root/'archive').mkdir();(root/'archive'/'TASKS.md').write_text('## Next steps\n- Old\n',encoding='utf8')
    (root/'.local').mkdir();(root/'.local'/'ROADMAP.md').write_text('## Next steps\n- Internal\n',encoding='utf8')
    names=['../TASKS.md','https://invalid/TASKS.md','archive/TASKS.md','.local/ROADMAP.md','C:/TASKS.md']
    assert roadmap_preview(root,{'route':names})==[]
    link=root/'TASKS.md'
    try: link.symlink_to(outside)
    except OSError: return
    assert roadmap_preview(root,{'route':['TASKS.md']})==[]


def test_route_preview_is_bounded_and_plain(tmp_path):
    path=tmp_path/'TASKS.md';path.write_text('## Next steps\n- '+('A'*1000)+'\n- Second\n- Third\n- Fourth\n',encoding='utf8')
    rows=roadmap_preview(tmp_path,{'route':['TASKS.md']},limit=999)
    assert len(rows)==3 and len(rows[0]['text'])<=201 and rows[0]['text'].endswith('…')
