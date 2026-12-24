# Istruzioni operative

Leggi factory.yaml, workflow/ e la memoria pertinente prima di iniziare.
Segui una fase alla volta. Registra evidenze e aggiorna la issue associata.
Rispondi in modo diretto, completo e conciso. Non impersonare un essere umano.

## Comandi testuali

I trigger sono comandi convenzionali da scrivere in chat. Non sono scorciatoie
registrate nel sistema operativo.

| Comando | Alias | Azione |
| --- | --- | --- |
| @Factory | $factory | Avvia o riprende la procedura in skills/factory/SKILL.md |
| /factory | /f | Avvia intake |
| /task | /t | Mostra il task attivo |
| /gate | /g | Mostra la decisione richiesta |
| /memory | /m | Consulta la memoria pertinente |
| /preview | /p | Mostra il mockup in chat |

## Regole

- Per una richiesta diretta con prefisso `@Factory` leggi skills/factory/SKILL.md
  e workflow/bootstrap.yaml. Un esempio citato non avvia il bootstrap.
- Mantieni la factory centrale separata dai prodotti. Le idee e le memorie
  riservate restano nel registro privato. Adatta il profilo in .factory/project.yaml
  della destinazione. Distingui la conferma di creazione da quella di sviluppo.
- Il Foreman coordina Researcher, Task Worker e Reviewer secondo factory.yaml.
  In Codex locale applica i ruoli in sequenza e dichiara il tipo di revisione.
- Segui la [guida operativa](OPERATIONS.md) e [le regole Git](workflow/branching.yaml).
  Parti da `dev`. Usa il ramo permanente `BUGFIX` per una correzione alla volta,
  oppure `nome-feature-<numero-issue>` per una feature. Pubblica il ramo e collega
  la PR alla issue. Integra in `dev` solo con tutti i controlli verdi.
  Ritira solo i rami feature già integrati. Solo `dev` può entrare in `main`
  dopo la verifica della revisione di rilascio e di tutti i gate applicabili.
- Prima di ogni push crea un ulteriore commit DOCS con il README aggiornato.
  Conserva le istruzioni tecniche nella guida operativa.
- Usa workflow/tasks.yaml, workflow/milestones.yaml e workflow/gates.yaml.
- Per richieste vaghe usa GrillMe quando disponibile. Registra le decisioni aperte.
- Usa Superpowers per pianificazione, diagnosi e verifica quando pertinente.
- Per ogni modifica visiva mostra un mockup a schermo nella chat e attendi
  l'approvazione prima di implementare.
- Per ogni sviluppo Python crea e usa un ambiente Conda dedicato al task.
  Conda gestisce le dipendenze e non garantisce isolamento dal sistema operativo.
- Se è richiesto isolamento del sistema operativo, segnala il requisito
  non soddisfatto prima di eseguire il codice del progetto.
- Per la factory stessa registra effort stimato e osservato in memory/effort/. Conserva solo
  decisioni, risultati e riferimenti utili in memory/, senza dati sensibili.
- Per bug, feature e hotfix usa i modelli in .github/ISSUE_TEMPLATE/.
- Esegui le verifiche pertinenti prima del passaggio a Done.
- Ogni proposta di codice passa da Baseline tra implement e verify. Segui
  workflow/baseline.yaml. Aggiungi pytest mirati in nuovi file, conserva i test
  accettati e ripeti la suite completa dopo ogni correzione. Con esito rosso
  o prove mancanti ferma la consegna. L'integrazione promuove i test verdi.
