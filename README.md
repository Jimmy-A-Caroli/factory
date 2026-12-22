# Factory

Factory dichiarativa ispirata a [Open Factory Spec](https://github.com/warpdotdev/open-factory-spec).

## Avvio

Leggi AGENTS.md e factory.yaml. Il flusso locale è descritto in workflow/.
La memoria accessoria è in memory/.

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

La configurazione della board è descritta in workflow/github.yaml.
I modelli di issue sono in .github/ISSUE_TEMPLATE/.

[Factory Development](https://github.com/users/Jimmy-A-Caroli/projects/1)
è la board creata per la repository. La [issue di bootstrap](https://github.com/Jimmy-A-Caroli/factory/issues/1)
registra il lavoro residuo.

La regola auto-add è attiva per le issue aperte della repository. Per ogni
richiesta crea una issue e aggiorna manualmente stato e fase nei record YAML.
I campi Type e Stage e le etichette elencati in workflow/github.yaml sono
proposte da configurare. Nel frattempo usa i prefissi dei titoli e il record locale.

Le decisioni aperte e le ipotesi sono in workflow/refinement.yaml.
