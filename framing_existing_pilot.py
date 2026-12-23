"""Manual real-provider pilot. Temporary database, no execution or Git writes."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from ai_provider import provider_from_env
from coordinator import Store
from framing import analyze
from framing_sources import collect_sources

def main():
    root = Path(__file__).resolve().parent
    sources, missing = collect_sources(root, paths=(
        'veille.py', 'docs/PROTOCOLE_CADRAGE.md', 'docs/VEILLE_OUTILS.md'), max_chars=30000)
    print('Sources:', list(sources), 'Missing:', missing, flush=True)
    with TemporaryDirectory() as folder:
        store = Store(Path(folder) / 'pilot.db')
        project = store.add_project('AI Coordinator', 'krytixx88-prog/AI-Coordinator')
        print('Generating framing (up to two provider calls)...', flush=True)
        key = analyze(store, project,
                      'Concevoir un rapport différentiel de veille des outils publics, sans installation automatique.',
                      sources, missing, provider_from_env(), repair=True)
        row = store.framings(project)[0]
        print(json.dumps(row['payload'], ensure_ascii=False, indent=2))
        assert not store.missions(project)
        return  # Qualitative pilot: never create missions.

if __name__ == '__main__':
    main()
