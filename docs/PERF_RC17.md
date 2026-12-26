# Performance des suites rc17 — point de reprise

Base publiée fdce905, branche perf/tests-rc17. Travaux expérimentaux, aucune installation ni fusion. Ne pas qualifier tant que les échecs ne sont pas expliqués. Aucun changement de MXC, de ses protections, des assertions ou des seuils.

- Référence documentaire rc17, 838 essais, quatre groupes, environ 26 min par mode. Un échec temporel avec MXC. La rc16 n'est pas comparable.
- Sonde initiale, quatre cas MXC, 73,96 s, 388 démarrages Popen observés, 65 diff, 49 rev-parse, 48 config. Après première passe, quatre réussites mais 89,66 s pytest. Aucun gain de temps démontré sur cet échantillon. Après corrections supplémentaires, 14 tests ciblés sans MXC réussis en 19,34 s, démarrage inclus.
- Premier passage complet sans MXC, quatre groupes plus une phase préalable isolée de dix tests temporels. À 709 tests terminés, 12 707 Git et 1 373 s Git cumulées. Un refus AppData attendu dans test_mxc a manqué. Ce test force MXC même dans la suite sans MXC. Des erreurs graphiques sont aussi apparues ensuite.
- Mesures locales dans les dossiers voisins perf-sans, perf-focus et perf-probe. Depuis le worktree, utiliser le Python de ~/.ai-coordinator/fabrication/tests/Scripts avec qualification/bilan_suite.py ../perf-sans. Les compteurs imbriqués ne s'additionnent pas. Relire le résumé et les journaux .log avant tout nouvel essai. Les journaux bruts restent locaux.
- Priorité au test test_mxc.py::test_a_folder_the_enclosure_cannot_examine_is_the_walls_fault_and_starts_nothing. Copie témoin exportée depuis fdce905 dans ../temoin-rc17. Conserver les assertions. Ne pas relancer une suite déjà mesurée pour reconstituer ces chiffres.

