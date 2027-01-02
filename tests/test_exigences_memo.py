"""Only pure repeated calculations may be memoized in one requirements inventory."""
import exigences as x
import framing_sources as f
import pytest


def test_memo_preserves_every_statement_position_section_and_distinct_key():
    memo=x._memo_corpus()
    original="""# Vision initiale
- Toujours préserver la sauvegarde. Aucun secret publié.
- Limite de 30 m.

| Cas | Règle |
| --- | --- |
| A | Toujours préserver la sauvegarde. |

## Second cas
- Toujours préserver la sauvegarde. Aucun secret publié.

```text
exigence multi-ligne
inchangée
```
"""
    for source in ('VISION.md','docs/VISION.md'):
        for phase in ('vision','exigences'):
            for text in (original, '\n\n'+original, original.replace('30 m','45 m'),
                         original.replace('Second cas','Autre titre'), original+'z'*3000):
                expected=x.enonces(source,text,phase)
                actual=x.enonces(source,text,phase,_memo=memo)
                assert actual==expected
                assert all(a is not b for a,b in zip(actual,expected))
    first=x.enonces('VISION.md',original,'vision',_memo=memo)
    first[0]['section']='changed'
    assert x.enonces('VISION.md',original,'vision',_memo=memo)[0]['section']!='changed'


def test_memo_reuses_exact_values_and_never_escapes_the_inventory(monkeypatch):
    calls=[]
    real=x._phrases_bloc
    monkeypatch.setattr(x,'_phrases_bloc',lambda text,entier: calls.append((text,entier)) or real(text,entier))
    memo=x._memo_corpus()
    assert memo[0]('Paragraph',False)==memo[0]('Paragraph',False)
    assert len(calls)==1
    memo[0]('Paragraph',True)
    memo[0]('Paragraph changé',False)
    assert len(calls)==3
    x._memo_corpus()[0]('Paragraph',False)
    assert len(calls)==4
    long='x'*3000
    memo[0](long,False); memo[0](long,False)
    assert len(calls)==6


def test_inventory_memo_and_uncached_replay_are_identical(monkeypatch):
    data=[
        ('new','VISION.md','a','vision',True,b'# Rules\n- Retain 30 m.\n- Never publish.'),
        ('new','notes.md','b',None,True,'# Validated decisions\nNothing.\n# D\u00e9cisions valid\u00e9es\nAccord local.'.encode('utf-8')),
        ('old','VISION.md','c','vision',False,b'# Rules\n- Retain 20 m.\n- Never publish.'),
        ('old','archives/VISION.md','d','vision',False,b'# Ancien\n- Never publish.'),
        ('old','missing.md','e','exigences',False,bytes([255])),
    ]
    from types import SimpleNamespace
    monkeypatch.setattr(f,'inventaire',lambda *_a,**_k:('new',{r[1]:(r[2],len(r[-1])) for r in data if r[4]}))
    monkeypatch.setattr(f,'_git',lambda *_a:SimpleNamespace(stdout=b'false'))
    monkeypatch.setattr(f,'corpus',lambda *_a:iter(data))
    memo=x.inventaire('root')
    monkeypatch.setattr(x,'_memo_corpus',lambda:(x._phrases_bloc,x.cle,lambda t:bool(x.PASSAGE.search(t))))
    uncached=x.inventaire('root')
    assert list(memo)==list(uncached)
    assert vars(memo)==vars(uncached)
