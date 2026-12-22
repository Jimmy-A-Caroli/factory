# Factory

Factory centrale per avviare e coordinare progetti separati da Codex.
Il blueprint segue [Open Factory Spec](https://github.com/warpdotdev/open-factory-spec).

## Da un'idea a un progetto

Seleziona **Factory** con `@` nella chat che supporta le menzioni delle skill.
Nella CLI o nell'IDE usa `$factory`. Esempio di richiesta in chat

> @Factory Voglio creare un comparatore di prezzi

Il Foreman chiarisce utenti, fonti, risultato atteso e vincoli. Propone nome,
percorso e modalità di creazione o adozione. Dopo la conferma prepara nel
prodotto un brief, l'architettura, le milestone e le issue. La modalità GitHub
prevede repository e Project privati dedicati. La modalità locale usa il
backlog YAML come board. Lo sviluppo richiede una conferma distinta.

La [skill](skills/factory/SKILL.md) interpreta le 13 fasi del [blueprint](factory.yaml)
con i ruoli Foreman, Researcher, Task Worker e Reviewer. In Codex sono ruoli
procedurali e `codex-local` indica il modello attivo. Per un runtime esterno
configura modello e runner supportati. Le operazioni GitHub sono eseguite da
Codex tramite gli strumenti autenticati disponibili.

Per installare la skill personale su un altro Mac, dalla radice della factory
con una destinazione libera esegui

```bash
mkdir -p "$HOME/.agents/skills"
ln -s "$PWD/skills/factory" "$HOME/.agents/skills/factory"
```

### Piano per prodotto

La procedura è in [workflow/bootstrap.yaml](workflow/bootstrap.yaml).
Il comando `init` prepara i file mancanti nella directory `.factory/` di una
repository Git esterna già inizializzata. Compila i quattro file prima di
eseguire i controlli, usando liste di testo per criteri, flussi e prove.

| File | Contenuto |
| --- | --- |
| project.yaml | ID, destinazione local o github-private, URL e adattamenti del blueprint |
| brief.yaml | Destinatari, problema, primo scenario e criteri di successo |
| architecture.yaml | Componenti, interfacce, dati, decisioni motivate e prove di revisione |
| backlog.yaml | Milestone e issue con ID stabili, stato, dipendenze e criteri |

```bash
ruby scripts/project.rb init /percorso/prodotto
ruby scripts/project.rb check /percorso/prodotto
ruby scripts/project.rb delivery /percorso/prodotto
```

Per un comparatore, ad esempio, il profilo può richiedere una ricerca sulle
fonti e un controllo su valuta, varianti e freschezza dei prezzi. Il profilo
estende i controlli del singolo progetto. I gate comuni restano attivi.
Il comando `delivery` verifica le prove e il formato dei link locali.
Codex verifica separatamente su GitHub visibilità, board e associazioni.

## Ambiente di sviluppo

Leggi AGENTS.md e factory.yaml. Il flusso locale è descritto in workflow/.
La memoria della factory pubblica è in memory/. Idee e contesto riservato
dei prodotti vanno in un registro privato separato.

Miniforge è installato in `$HOME/miniforge3`. L’ambiente base `Main`
contiene i pacchetti definiti in environment.yml. Per ciascun task, lo script
crea una copia autonoma di Main.

```bash
bash scripts/task-env.sh bootstrap create
bash scripts/task-env.sh bootstrap run python --version
```

Conda separa le dipendenze Python e i file dei pacchetti tramite `--copy`.
Non fornisce isolamento del sistema operativo. La compatibilità completa con
un runtime Open Factory Spec dipende dal client utilizzato.

## GitHub

La configurazione della board della factory è descritta in workflow/github.yaml.
I modelli di issue sono in .github/ISSUE_TEMPLATE/.

[Factory Development](https://github.com/users/Jimmy-A-Caroli/projects/1)
è la board creata per la repository. La [issue di bootstrap](https://github.com/Jimmy-A-Caroli/factory/issues/1)
registra il lavoro residuo.

La regola auto-add è attiva per le issue aperte della repository. Per ogni
richiesta crea una issue e aggiorna manualmente stato e fase nei record YAML.
I campi Type e Stage e le etichette elencati in workflow/github.yaml sono
proposte da configurare. Nel frattempo usa i prefissi dei titoli e il record locale.

Le decisioni aperte e le ipotesi sono in workflow/refinement.yaml.

## Convenzioni per commit e push

Usa sempre uno dei codici ammessi all'inizio del messaggio:

- `BUGFIX` corregge un bug descritto in una issue. Indica il problema risolto e la issue, per esempio `BUGFIX #123: corregge il parsing del file YAML`.
- `FEATURE` aggiunge una funzione. Descrivi la funzione e collega la issue o le issue interessate, per esempio `FEATURE #123, #124: aggiunge il flusso di anteprima`.
- `SETUP` configura nuove istanze, processi o parametri, per esempio `SETUP: inizializza la software factory e l'ambiente Conda`.
- `DOCS` aggiorna documentazione, README e istruzioni.
- `UPDATE` raccoglie modifiche che non rientrano negli altri codici. Collega l'issue quando disponibile.

Prima di ogni push crea un commit aggiuntivo `DOCS` che aggiorna questo README
alla situazione corrente della repository. Il commit deve precedere il push e
descrivere la documentazione aggiornata.

## Stato della repository

Il bootstrap parte da chat. Il monitoraggio periodico delle issue e il
recupero al riavvio del Mac restano da attivare. Per verificare la struttura
della factory esegui `ruby scripts/validate.rb`.

La board Factory Development ha gli stati Backlog, Ready, In Progress, Review,
Done e Blocked. L'auto-add è attivo per le issue aperte della repository.
La issue #1 traccia il bootstrap e il requisito residuo di isolamento del
sistema operativo. Le colonne Type e Stage e le etichette riportate in
workflow/github.yaml sono proposte da configurare.
