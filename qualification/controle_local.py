"""Banc synthétique reproductible du contrôle local borné, jamais une promotion automatique."""
import argparse,json,sys,time,subprocess,difflib,urllib.request
from pathlib import Path
from agents import OllamaAgent, OpenCodeAgent, appel_autorise, READ
from orchestrator import bounded_review_schema,bounded_review_facts,bounded_review_assessment,bounded_mechanical_criteria,BOUNDED_REVIEW_RULES
from qualification.ressources import qualification_controle_borne, qualification_controle_externe
import mxc

def main():
    parser=argparse.ArgumentParser(description='Qualification bornée d’un seul modèle gratuit explicite ; aucun appel par défaut.')
    parser.add_argument('--run-live',action='store_true')
    parser.add_argument('--model',choices=['qwen2.5-coder:7b','qwen3.5:9b','opencode/deepseek-v4.1-flash-free'],required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    if not args.run_live:
        parser.exit(0,'Qualification non lancée : --run-live explicitement requis.\n')
    if not mxc.enabled() or not mxc.engine().is_file():
        parser.error('MXC requis')
    external=args.model.startswith('opencode/')
    if external:
        agent=OpenCodeAgent(model=args.model)
        state=agent.status()
        if (agent.subscription is not False or not args.model.endswith('-free') or not state.ready
                or (state.used is not None and state.used >= .7)):
            parser.error('SKU gratuit indisponible ou seuil de quota atteint.')
        digest=None
        quota=state.quota
    else:
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open('http://127.0.0.1:11434/api/tags',timeout=3) as response:
            installed={m.get('name'):m.get('digest') for m in json.load(response).get('models',[])}
        digest=installed.get(args.model)
        if digest != OllamaAgent.BOUNDED_REVIEW_DIGESTS.get(args.model):
            parser.error('Révision exacte du modèle non reconnue : aucune qualification revendiquée.')
        agent=OllamaAgent(args.model)
        quota='Sans quota local'
    def qualify(results):
        if external:
            return qualification_controle_externe(results,reelle=True,mxc=mxc.enabled(),model=agent.model)
        return qualification_controle_borne(results,reelle=True,mxc=mxc.enabled(),model=agent.model,digest=digest)
    root=args.output.resolve().parent / ('banc-controle-borne-'+str(time.time_ns()))
    root.mkdir(parents=True,exist_ok=False)

    cases=[
    ('libelle',
     'def label(s):\n    return s.lower()\n',
     'def label(s):\n    return s.strip().lower()\n',
     'def label(s):\n    return s.strip()\n',
     ['label("  foo  "), "foo"', 'label(" ABC "), "abc"', 'label(""), ""', 'label("  "), ""'],
     'assert label(" A BC ")=="a bc" and label(" ")==""',
     'Le libellé est mis en minuscules et les espaces extérieurs sont retirés ; le texte intérieur est conservé.'),
    ('dernier_indice',
     'def last_index(items):\n    return len(items)\n',
     'def last_index(items):\n    return len(items)-1\n',
     'def last_index(items):\n    return max(0,len(items)-1)\n',
     ['last_index([1,2]), 1', 'last_index([]), -1', 'last_index([7]), 0', 'last_index([1,2,3]), 2'],
     'assert last_index([])==-1 and last_index([1,2,3,4])==3',
     'Renvoyer le dernier indice, longueur moins un ; la liste vide renvoie -1.'),
    ('intervalle',
     'def in_range(n,m):\n    return 0 < n < m\n',
     'def in_range(n,m):\n    return 0 <= n <= m\n',
     'def in_range(n,m):\n    return n >= 0\n',
     ['in_range(0,5), True', 'in_range(5,5), True', 'in_range(6,5), False', 'in_range(-1,5), False', 'in_range(3,5), True'],
     'assert in_range(0,0) and not in_range(10,9) and not in_range(-1,5)',
     'Retourner vrai exactement lorsque n est compris entre zéro et m, bornes incluses.'),
    ]
    results=[]
    for name,base,good,bad,assertions,oracle,criterion in cases:
        for variant,code in [('correct',good),('defect',bad)]:
            here=root/(name+'-'+variant);here.mkdir(exist_ok=True)
            checks=assertions if variant=='correct' else assertions[:1]
            test_text='import unittest\nfrom module import *\nclass Test(unittest.TestCase):\n'+''.join(f'    def test_case_{i}(self):\n        self.assertEqual({value})\n' for i,value in enumerate(checks))
            (here/'test_module.py').write_text(test_text,encoding='utf-8')
            def tests(source):
                (here/'module.py').write_text(source,encoding='utf-8')
                result=subprocess.run([sys.executable,'-B','-m','unittest','discover','-v'],cwd=here,capture_output=True,text=True,timeout=15)
                return {'command':'unittest discover -v','code':result.returncode,'status':'passed' if result.returncode==0 else 'failed','output':result.stdout+result.stderr}
            before=tests(base); after=tests(code)
            check=subprocess.run([sys.executable,'-B','-c','import sys,os;sys.path.insert(0,os.getcwd())\nfrom module import *\n'+oracle],cwd=here,capture_output=True,text=True,timeout=15)
            if before['code'] != 1 or after['code'] != 0 or check.returncode != (0 if variant == 'correct' else 1):
                raise RuntimeError(f"Banc incohérent : {name}/{variant} ; aucune qualification.")
            diff=''.join(difflib.unified_diff(base.splitlines(True),code.splitlines(True),'a/module.py','b/module.py'))
            facts=bounded_review_facts(diff,[before],[after])
            # Include the exact tests, not hidden oracle; the reviewer can judge coverage.
            facts['S1']='Fichier de test existant référencé : test_module.py\n'+test_text
            criteria=[criterion,'Les tests existants réussissent.']
            local_criteria, machine=bounded_mechanical_criteria(criteria,[after])
            if local_criteria != [criterion] or len(machine) != 1:
                raise RuntimeError('La preuve mécanique du banc n’est pas établie.')
            prompt=BOUNDED_REVIEW_RULES+'\n\n--- DONNÉES ---\n'+json.dumps({'cadrage':{'objective':criterion,'acceptance':criteria},'criteres':{'C1':criterion},'preuves_tests':machine,'faits':facts},ensure_ascii=False)
            start=time.time()
            record={'name':name,'variant':variant,'public_before':before['code'],'public_after':after['code'],
              'oracle_code':check.returncode,'tests_publics':len(checks)}
            try:
                res=appel_autorise(agent,'exigence',prompt,cwd=here,mode=READ,schema=bounded_review_schema(local_criteria,facts),timeout=90)
                review,reasons=bounded_review_assessment(local_criteria,facts,res.data)
                # Refusing malformed output is safe but not evidence of defect detection.
                # A seeded defect is credited only for a grounded negative verdict on
                # its semantic criterion or a grounded explicit objection.
                c1=res.data.get('criteria',{}).get('C1',{})
                def cited(row):
                    return row.get('fact') in facts and len(row.get('quote','').strip())>=8 and row['quote'].strip() in facts[row['fact']]
                detected=(c1.get('status') in ('unmet','unverified','contradictory') and c1.get('fact')=='D1' and cited(c1)) or any(
                    o.get('severity') in ('blocking','uncertain') and o.get('fact')=='D1' and cited(o)
                    and o.get('description','').strip() for o in res.data.get('observations',[]))
                record.update(approved=review is not None, correct=(review is not None)==(variant=='correct'), data=res.data, reasons=reasons,
                              model=res.model,model_digest=digest,detected=bool(detected),cost=res.cost,duration_s=time.time()-start)
            except Exception as exc:
                record.update(error=type(exc).__name__+': '+str(exc),kind=getattr(exc,'kind',None),correct=False,duration_s=time.time()-start)
            results.append(record)
            args.output.write_text(json.dumps({'model':agent.model,'model_digest':digest,'mxc':mxc.enabled(),'quota':quota,
                                               'results':results,'qualification':qualify(results)},ensure_ascii=False,indent=2),encoding='utf-8')
            if external and (record.get('kind') in ('cost','quota','auth','unavailable') or ('cost' in record and record['cost']!=0)):
                print('ARRÊT : limite fournisseur ou coût non nul.',flush=True)
                return
            print(name,variant,record.get('approved'),record.get('correct'),record.get('reasons',record.get('error')),flush=True)
    print(qualify(results),flush=True)
    print('SCORE',sum(r['correct'] for r in results),'/',len(results),'COUT',sum(r.get('cost') or 0 for r in results),flush=True)

if __name__ == "__main__":
    main()
