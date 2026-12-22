# Istruzioni operative

Leggi factory.yaml, workflow/ e la memoria pertinente prima di iniziare.
Segui una fase alla volta. Registra evidenze e aggiorna la issue associata.
Rispondi in modo diretto, completo e conciso. Non impersonare un essere umano.

## Comandi testuali

I trigger sono comandi convenzionali da scrivere in chat. Non sono scorciatoie
registrate nel sistema operativo.

| Comando | Alias | Azione |
| --- | --- | --- |
| /factory | /f | Avvia intake |
| /task | /t | Mostra il task attivo |
| /gate | /g | Mostra la decisione richiesta |
| /memory | /m | Consulta la memoria pertinente |
| /preview | /p | Mostra il mockup in chat |

## Regole

- Usa workflow/tasks.yaml, workflow/milestones.yaml e workflow/gates.yaml.
- Per richieste vaghe usa GrillMe quando disponibile. Registra le decisioni aperte.
- Usa Superpowers per pianificazione, diagnosi e verifica quando pertinente.
- Per ogni modifica visiva mostra un mockup a schermo nella chat e attendi
  l'approvazione prima di implementare.
- Per ogni sviluppo Python crea e usa un ambiente Conda dedicato al task.
  Conda gestisce le dipendenze e non garantisce isolamento dal sistema operativo.
- Se è richiesto isolamento del sistema operativo, segnala il requisito
  non soddisfatto prima di eseguire il codice del progetto.
- Registra effort stimato e osservato in memory/effort/. Conserva solo
  decisioni, risultati e riferimenti utili in memory/, senza dati sensibili.
- Per bug, feature e hotfix usa i modelli in .github/ISSUE_TEMPLATE/.
- Esegui le verifiche pertinenti prima del passaggio a Done.
