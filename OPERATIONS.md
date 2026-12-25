# Guida operativa della factory

Questa guida integra [AGENT.md](AGENT.md) e [AGENTS.md](AGENTS.md). Il
[blueprint](factory.yaml) segue [Open Factory Spec](https://github.com/warpdotdev/open-factory-spec).
I file YAML definiscono le regole comuni. Le issue di GitHub registrano stato e prove.

## Sviluppo su GitHub

Il [modello dei rami](workflow/branching.yaml) prevede tre rami permanenti.
Usa i nomi esatti, rispettando le maiuscole. La stessa convenzione si applica ai prodotti su GitHub.

| Ramo | Punto di partenza | Destinazione della PR | Dopo il merge |
| --- | --- | --- | --- |
| `BUGFIX` | Ultimo `origin/dev` prima di ogni correzione | `dev` | Conserva il ramo e riallinealo al prossimo bug |
| `nome-feature-<numero-issue>` | Ultimo `origin/dev` | `dev` | Elimina il ramo della feature dopo aver verificato il merge |
| `dev` | Inizialmente `main` | `main` | Conserva il ramo di integrazione |
| `main` | Versione di riferimento | Riceve solo PR da `dev` | Conserva la versione verificata |

### Preparazione e tracciamento

1. Crea o recupera la issue. Verifica ambito, criteri di accettazione e conferma di
   sviluppo. Per una modifica visiva mostra il mockup in chat e attendi l'approvazione.
2. Aggiorna i riferimenti con `git fetch origin --prune`. Lavora in un checkout isolato.
   Registra lo SHA di partenza con `BASE_SHA=$(git rev-parse origin/dev)`.
3. Scegli il ramo in base alla richiesta. Per documentazione e setup autonomi usa
   la stessa convenzione dei rami temporanei. Mantieni il codice di commit pertinente.
4. Applica [Baseline](workflow/baseline.yaml), controlli del profilo e review.
   Prima di ogni push crea il commit DOCS finale indicato nelle convenzioni.
   Collega issue, ramo, revisione, PR e risultati. Una nuova revisione richiede nuove prove.

### Correzioni su BUGFIX

Usa sempre `BUGFIX` per bugfix e hotfix. Mantieni una sola correzione attiva.
Se c'è una PR aperta, metti la richiesta successiva in coda. Verifica che il lavoro
precedente sia già integrato prima di aggiornare il ramo.

```bash
git fetch origin --prune
git switch BUGFIX
git merge --ff-only origin/BUGFIX
git merge --ff-only origin/dev
```

Al primo utilizzo in un checkout senza il ramo locale usa
`git switch --track origin/BUGFIX` al posto di `git switch BUGFIX`.
Se il fast-forward fallisce, verifica i commit ancora da integrare e risolvi
la divergenza senza riscrivere il ramo remoto. Riproduci il difetto con un test,
correggilo e completa la verifica. Pubblica con `git push -u origin BUGFIX`
e apri una PR verso `dev` citando la issue, ad esempio `Rif. #42`.
Se `dev` avanza, aggiorna la proposta e ripeti le prove. Usa un merge commit
per conservare la discendenza e consentire il successivo fast-forward.
Mantieni `BUGFIX` anche dopo la chiusura della PR.

### Nuove feature

Crea un ramo distinto per ciascuna feature. Usa parole minuscole e numeri
separati da trattini, seguiti dal numero dell'issue principale senza `#`.
Per la issue #14 il nome è `flusso-rami-14`.

```bash
git switch -c flusso-rami-14 origin/dev
# Dopo sviluppo, controlli e commit DOCS finale
git push -u origin flusso-rami-14
```

Apri una PR verso `dev` con `Rif. #14` nel titolo o nel corpo. Puoi citare anche
altre issue. Verifica l'integrazione nella destinazione prima di eliminare su
GitHub il solo ramo della feature e, dopo aver liberato il checkout, la copia
locale. Se la PR è chiusa senza merge, conserva il lavoro e registra il motivo.

### Integrazione e rilascio

- **Verso dev.** Ogni modifica passa da una PR. Prima del merge servono
  test mirati, Baseline completa, verifiche del progetto, review e approvazioni
  richieste sulla revisione corrente. Verifica che la issue citata esista e
  corrisponda alla modifica. Dopo il merge, la CI ripete Baseline su `dev`.
- **Verso main.** Apri la PR di rilascio solo da `dev` della stessa repository.
  Verifica ogni processo e sviluppo confluito nella consegna. Collega i risultati,
  i gate e le approvazioni alla revisione di `dev`. Usa un merge commit per
  mantenere la storia e verifica il run successivo su `main`.
- **In caso di errore.** Un controllo rosso, assente o ancora in corso blocca
  il merge. Correggi attraverso `dev` e ripeti tutti i controlli sulla nuova revisione.
  Evita push diretti su `dev` o `main`, push forzati e scorciatoie per hotfix.

Il [controllo delle PR](scripts/check-branch.rb) verifica provenienza, destinazione
e riferimento numerico alla issue per i rami di lavoro. Verifica anche che
`BUGFIX` includa la revisione di `dev` indicata dall'evento. Per il rilascio verifica
l'ultimo run Baseline del push sullo stesso SHA di `dev`. La revisione umana
verifica le prove funzionali e le autorizzazioni. Nelle regole GitHub di `dev`
e `main` richiedi PR e check `baseline` per impedire l'integrazione senza
controlli. Proteggi i rami permanenti dalla cancellazione e limita la pulizia
ai rami temporanei. Queste impostazioni amministrative sono distinte dalla CI.

## Convenzioni per commit e push

Usa sempre uno dei codici ammessi all'inizio del messaggio.

- `BUGFIX` corregge un bug descritto in una issue. Indica il problema risolto e la issue, per esempio `BUGFIX #123: corregge il parsing del file YAML`.
- `FEATURE` aggiunge una funzione. Descrivi la funzione e collega la issue o le issue interessate, per esempio `FEATURE #123, #124: aggiunge il flusso di anteprima`.
- `SETUP` configura nuove istanze, processi o parametri, per esempio `SETUP: inizializza la software factory e l'ambiente Conda`.
- `DOCS` aggiorna documentazione, README e istruzioni.
- `UPDATE` raccoglie modifiche che non rientrano negli altri codici. Collega l'issue quando disponibile.

Prima di ogni push crea un commit aggiuntivo `DOCS` che aggiorna il README
alla situazione corrente della repository. Il commit deve precedere il push e
descrivere la documentazione aggiornata. Mantieni il README concentrato sulle
funzionalità e sullo stato del progetto. Aggiorna la guida per le modifiche operative.

## Roadmap della factory

M0 è completata. Il prossimo obiettivo di prodotto è **M3**. Una richiesta in chat deve produrre una repository
con piano e board, anche se la creazione si interrompe e riprende. **M7** è la
prima consegna che include lo sviluppo autorizzato in sandbox e la review.

La [roadmap YAML](workflow/milestones.yaml) definisce le dipendenze, le 50
sotto-milestone, le prove e le procedure di recupero. Ogni riga corrisponde
a una issue della [board Factory Development](https://github.com/users/Jimmy-A-Caroli/projects/1).
Le issue registrano lo stato corrente e le decisioni. Le stime sono in giorni
persona e vanno ricalibrate dopo M3 e M6.

| Milestone | Risultato da approvare | Ingresso | Stima |
|---|---|---|---:|
| [M0 · #2](https://github.com/Jimmy-A-Caroli/factory/issues/2) | Blueprint e controlli riproducibili | Avvio | 2–4 |
| [M1 · #3](https://github.com/Jimmy-A-Caroli/factory/issues/3) | Contratti e passaggi tra worker | M0 | 3–5 |
| [M2 · #4](https://github.com/Jimmy-A-Caroli/factory/issues/4) | Registro privato e ripresa per progetto | M0 | 3–5 |
| [M3 · #5](https://github.com/Jimmy-A-Caroli/factory/issues/5) | Dall’idea alla repository con board | M1, M2 | 5–8 |
| [M4 · #6](https://github.com/Jimmy-A-Caroli/factory/issues/6) | Triage automatico e conferme verificabili | M3 | 3–5 |
| [M5 · #7](https://github.com/Jimmy-A-Caroli/factory/issues/7) | Isolamento dei task e risoluzione del blocco della #1 | M3 | 4–7 |
| [M6 · #8](https://github.com/Jimmy-A-Caroli/factory/issues/8) | Memoria selettiva e misure dei consumi | M2, M3 | 3–5 |
| [M7 · #9](https://github.com/Jimmy-A-Caroli/factory/issues/9) | Sviluppo, gate visivo, review e consegna Git | M4, M5, M6 | 4–6 |
| [M8 · #10](https://github.com/Jimmy-A-Caroli/factory/issues/10) | Catalogo aziendale e due prodotti pilota | M3, codice dopo M5, uscita dopo M7 | 8–14 |
| [M9 · #11](https://github.com/Jimmy-A-Caroli/factory/issues/11) | Pilota AWS con ripristino provato | M7, M8 e budget approvato | 10–18 |
| [M10 · #12](https://github.com/Jimmy-A-Caroli/factory/issues/12) | Avvio di `@Factory` da Slack e Microsoft Teams | M9-B e autorizzazioni del pilota | 8–14 |

### Sequenza e approvazioni

M1 e M2 hanno le dipendenze soddisfatte. Possono procedere insieme dopo i rispettivi gate A. Dopo M3 si possono avviare in parallelo
M4, M5, M6 e la progettazione del catalogo. M5 condiziona l'esecuzione di
codice. Se la capacità è limitata, darle precedenza. M7 richiede la chiusura
di tutti e tre i rami operativi.

Lo sforzo cumulato è **13–22** giorni persona fino a M3, **27–45** fino a
M7 e **35–59** includendo M8. Con capacità indipendente per ramo il percorso
più lungo fino a M7 richiede circa 18–30 giorni lavorativi, escluse le attese.
La disponibilità effettiva del team e le date di consegna restano da definire.

1. **Gate A**. Il proprietario conferma l’ambito prima di avviare la milestone.
2. **Esecuzione**. Spuntare ogni sotto-milestone solo con la prova indicata.
   In caso di blocco annotare causa, responsabile e punto di ripresa.
3. **Gate B**. Il Reviewer verifica i criteri. Il proprietario registra
   `approved`, `revise` o `cancel` con data, revisione e prove divulgabili.
   Solo `approved` consente di chiudere la milestone come completata.

Questi gate governano la roadmap. Per i prodotti restano distinti i permessi
di creazione, sviluppo e approvazione del mockup.

## Template aziendali per software e AI

Sono già disponibili i [quattro modelli di pianificazione](templates/project).
Il [catalogo M8](templates/catalog.yaml) specifica 22 famiglie da realizzare.
Per ciascuna indica il ruolo responsabile proposto, il risultato minimo e una
prova di accettazione.

| Area | Template previsti |
|---|---|
| Prodotto web | Frontend, backend e API, web app completa, design system |
| Agenti e strumenti | Skill Codex, server MCP, worker, blueprint, prompt, gateway per modelli |
| Dati e integrazioni | Pipeline dati, RAG, connettori, job asincroni |
| Qualità e sicurezza | Valutazioni e benchmark, controlli per dati e azioni degli agenti |
| Esercizio | Sandbox, CI e rilascio, infrastruttura come codice, osservabilità e costi, runbook, documentazione architetturale |

I primi due piloti sono un comparatore web e un assistente interno con fonti
autorizzate, skill e MCP. Il profilo fissa le versioni. Prima di applicare un
aggiornamento occorre mostrare conflitti, file interessati e piano di ripristino.

## Future improvements · AWS

La [proposta M9](workflow/aws.yaml) sposta su AWS la ricezione degli eventi,
l’orchestrazione, il registro, le sandbox, la memoria e l’osservabilità.
GitHub resta il punto di collaborazione per codice, issue e board. Per il
pilota sono stimati altri 10–18 giorni persona. La migrazione dei prodotti
esistenti si stima separatamente per gruppo.

**AWS Secrets Manager** centralizza la gestione. Ogni richiesta ottiene un
elenco di riferimenti autorizzati per progetto, ambiente e ruolo. Le credenziali
specifiche di una richiesta hanno un ambito dedicato e una scadenza. I valori
restano fuori da Git, prompt, log e prove. Il piano include rotazione, revoca
e prove di accesso negato tra progetti.

Prima di creare risorse servono decisioni su account, regione, budget, dati
ammessi e obiettivi di ripristino. Il pilota usa dati sintetici e un solo
sistema di scrittura alla volta. Il passaggio in produzione richiede
un’approvazione distinta per ogni gruppo di progetti.

### M10 · Avvio da Slack e Microsoft Teams

La [proposta M10](workflow/chat.yaml) è un’estensione facoltativa di M9.
Il trigger remoto **non è ancora attivo**. Il pilota richiede entrambi i
plugin collegati in Codex e la ricezione autenticata degli eventi delle due
piattaforme. La stima cumulata fino a M10 è di **53–91 giorni persona**.

Nel pilota, seleziona la menzione dell’app Factory in un canale autorizzato
oppure scrivi nella chat diretta con l’app.

> @Factory Voglio creare un comparatore di prezzi

Il Foreman restituisce la prima domanda nella stessa conversazione.
Per continuare in privato usa `@Factory riprendi <request_id>` in Codex.
Le risposte in Slack e Teams servono a chiarire l’idea. Creazione della
repository e sviluppo richiedono due approvazioni distinte. M10 si chiude
solo dopo aver verificato il flusso completo e la revoca su entrambe le piattaforme.

## Da un'idea a un progetto

Seleziona **Factory** con `@` nella chat che supporta le menzioni delle skill.
Nella CLI o nell'IDE usa `$factory`. Esempio di richiesta in chat

> @Factory Voglio creare un comparatore di prezzi

Il Foreman chiarisce utenti, fonti, risultato atteso e vincoli. Propone nome,
percorso e modalità di creazione o adozione. Dopo la conferma prepara nel
prodotto un brief, l'architettura, le milestone e le issue. La modalità GitHub
prevede repository e Project privati dedicati. La modalità locale usa il
backlog YAML come board. Lo sviluppo richiede una conferma distinta.

La [skill](skills/factory/SKILL.md) interpreta le 14 fasi del [blueprint](factory.yaml)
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

## M0 e Baseline

Il [prompt M0](workflow/m0-prompt.yaml) definisce le prove per M0.1–M0.4.
Il proprietario ha approvato [M0-A](memory/decisions/0002-m0-a.yaml) e [M0-B](memory/decisions/0003-m0-b.yaml).
L’[assessment](memory/runs/m0.yaml) collega le prove locali al
[run CI con 78 test superati](https://github.com/Jimmy-A-Caroli/factory/actions/runs/51656250765).
La [PR #13](https://github.com/Jimmy-A-Caroli/factory/pull/13) è integrata in `main`.
La [verifica dopo il merge](https://github.com/Jimmy-A-Caroli/factory/actions/runs/51666498920) ha superato 78 test. L’isolamento OS resta in M5.

La [matrice di compatibilità](workflow/compatibility.yaml) fissa la revisione
Warp 0.2.0 e i digest degli [schemi MIT](vendor/warp/). Il validatore Ruby
verifica i digest, i riferimenti tra file e le regole del grafo locale.
Baseline aggiunge la validazione JSON Schema offline della factory e dei
metadati dei worker. Il profilo locale richiede un grafo piatto, raggiungibile
e con un percorso di uscita per ogni fase. Le condizioni testuali restano
oggetto di revisione. Queste prove non certificano un runtime remoto.

Nel profilo v1 del prodotto si possono adattare le domande di ricerca e i
controlli di architettura e verifica. Il campo `required_gates` elenca i sei
gate ereditati. Se manca, restano tutti obbligatori. Le sostituzioni di
gate o transizioni sono respinte da `scripts/project.rb check` e `delivery`.

Ogni proposta di codice segue `implement → baseline → verify`. Aggiungi i
pytest mirati in un nuovo file `tests/test_<task>.py`. Riproduci il difetto
prima del fix o definisci il comportamento atteso della feature. Il Reviewer
controlla la pertinenza delle asserzioni e le prove dei due passaggi.

Da un checkout separato, prima di iniziare la modifica, fissa la revisione
accettata e crea il clone Conda. Sostituisci `esempio` con l’ID del task.

```bash
BASE_SHA=$(git rev-parse origin/dev)
bash scripts/task-env.sh esempio create
# Dopo la modifica, ripeti il controllo a ogni revisione
bash scripts/task-env.sh esempio run python scripts/baseline.py "$BASE_SHA"
```

Il [controllo](scripts/baseline.py) esegue ogni nuovo file da solo e poi
l'intera suite sulla proposta. Rifiuta modifiche ai file già accettati in
`tests/`, test mancanti per codice nuovo, suite vuote, skip, xfail e xpass.
Il [controllo di raccolta](scripts/run_pytest.py) confronta i casi raccolti
prima dei filtri con quelli superati e richiede prove per ogni file.
La suite M0 comprende 78 casi dopo la revisione indipendente.
I test verdi entrano nella Baseline di riferimento quando la revisione
viene integrata. Un fallimento lascia intatta la base precedente.

Il [workflow CI](.github/workflows/baseline.yml) verifica le pull request
rispetto alla loro base e i push su `dev` e `main` rispetto alla revisione precedente.
Per impedire merge con esito rosso serve il controllo obbligatorio nelle
regole del ramo. Ogni prodotto mantiene la propria [Baseline](workflow/baseline.yaml).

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

Il bootstrap parte da chat. Il monitoraggio periodico e il recupero al riavvio
del Mac restano da attivare. Verifica la struttura con `ruby scripts/validate.rb`.
La board usa gli stati Backlog, Ready, In Progress, Review, Done e Blocked.
La [issue #1](https://github.com/Jimmy-A-Caroli/factory/issues/1) resta aperta per
l'isolamento del sistema operativo in [M5](https://github.com/Jimmy-A-Caroli/factory/issues/7).

## Coordinamento locale M1

Il Foreman classifica lo stimolo diretto secondo la skill e applica il profilo.
Usa GrillMe per l'ambiguità o chiedi il dato decisivo in chat. Per una nuova
idea assegna un ID provvisorio stabile prima di creare risorse. Conserva lo stesso
ID nell'eventuale adozione. Usa un request_id per richiesta e una catena di run
univoci al suo interno. Consegna al ruolo solo obiettivo, revisione, criteri,
riferimenti e input indispensabili. Nessun ruolo amplia da sé i propri permessi.

Il contratto [execution.yaml](workflow/execution.yaml) descrive le deleghe.
Esegui dalla radice con dati sintetici e classificazione già effettuata.

```sh
ruby scripts/validate.rb
ruby scripts/scenario.rb < workflow/scenario.yaml
ruby scripts/scenario.rb < workflow/review-example.yaml
```

La CLI offline accetta un singolo YAML o JSON su stdin e produce JSON su stdout.
Un input incoerente termina con codice diverso da zero. Per un input valido leggi
sempre outcome, cause, pending, responsible, runs, counts, attempts e reviews.
Un risultato passed è una prova sintetica. Nessun esito autorizza la pubblicazione.
I test con strumenti fittizi controllano gli effetti inclusi in questo modello.
La CLI non esegue azioni sui prodotti, non autentica persone e non isola processi.

- Imposta origin a direct solo per richieste dirette. Classifica intent come
  question, idea, change o ambiguous. Una citazione resta testo. Il Foreman
  restituisce la risposta del Researcher senza scritture. Per change indica
  visual e, per il solo triage, triage_only. Per visual associa il medesimo
  riferimento mockup alla decisione e alla richiesta.
- Registra le decisioni come nell'esempio di review, con scope creation,
  development o visual. Verifica prima autore, evidenza, obiettivo e revisione
  reali. Un esempio con actor owner è solo una fixture. Il piano sintetico
  assume plan_review positivo. In una procedura reale verifica il piano.
- Per interrompere usa pause_after con una fase prima di quella pendente.
  Invia il checkpoint restituito nella stessa richiesta in un nuovo processo,
  togli pause_after e fornisci le sole decisioni o scelte mancanti. Per esempio
  usa required_choices con format e separator, e choices con format CSV.
  Conserva i pacchetti reviews delle prove precedenti. Riparti sempre
  dall'ultimo checkpoint fidato. Riconcilia manualmente le revisioni cambiate.
  Non usare queste fixture come registro durevole o concorrente.
- Per ogni candidata il Reviewer riceve obiettivo, criteri, base, artefatti,
  revisione e prove. Distingue failed da blocked. Il Foreman trasmette i
  rilievi al Task Worker. Richiedi una prova esterna separata sulla stessa
  candidata prima di dichiarare independent. Altrimenti usa same_session.
- Ogni nuova attività di fase consuma un'invocazione del ruolo. Il replay
  del prefisso non addebita di nuovo le attività. I limiti sintetici sono
  12 Foreman, 2 Researcher, 3 Task Worker e 6 Reviewer, con due ritorni
  correttivi tecnici. Le [stime di consumo](memory/effort/m1.yaml)
  sono indicative. Per ridurre i costi invia solo i delta, riassumi i log
  verdi e conserva la Baseline completa a ogni revisione.
