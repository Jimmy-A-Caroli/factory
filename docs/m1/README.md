# Factory · M1

[Presentazione PDF, tre tavole 16:9](factory.pdf) · [Ruoli](01.png) · [Utilizzo](02.png) · [Capacità](03.png)

La revisione accettata [8b21f3b](https://github.com/Jimmy-A-Caroli/factory/commit/8b21f3b345a017e1d85f3479c6a437ba7ec3eb1b) ha superato 174 test. Le prove riguardano il coordinamento offline. Il Foreman classifica le richieste. I quattro worker sono ruoli procedurali. Il simulatore Ruby usa dati sintetici e non consuma token AI.

## Quanto prevedere

Il [modello riproducibile](../../memory/effort/m1.yaml) somma input e output di ciascun ruolo per le invocazioni previste. Ogni richiesta appartiene a un solo scenario, senza sommare di nuovo i suoi passaggi. Gli estremi descrivono due ipotesi di contesto minimo, senza reinvii, istruzioni fisse, cronologia estesa o log. Non sono intervalli di confidenza né preventivi di fatturazione.

| Attività mensile di una persona | Quantità | Token complessivi |
|---|---:|---:|
| Domanda | 40 | 39.200–105.200 |
| Discovery | 20 | 14.400–35.200 |
| Modifica fino al design | 20 | 21.600–52.800 |
| Ripresa di un passaggio | 10 | 3.600–8.800 |
| Modifica con correzione e review | 10 | 65.000–179.200 |
| Totale | 100 | 143.800–381.200 |

Il 10% delle richieste con correzione assorbe il 45–47% dei token. Sostituire dieci domande con altrettante modifiche con correzione porta a 199.000–534.100 token mensili. A parità di volume conviene chiarire prima i criteri e fornire al Reviewer il diff e le prove pertinenti. Conservare sempre i controlli obbligatori.

| Persone | Richieste/mese | Token minimi di scenario | Token massimi di scenario |
|---:|---:|---:|---:|
| 1 | 100 | 143.800 | 381.200 |
| 25 | 2.500 | 3.595.000 | 9.530.000 |
| 250 | 25.000 | 35.950.000 | 95.300.000 |

## Dalla stima alla decisione

1. **Singolo utente.** Usare una sessione per richiesta e riprendere da un riepilogo verificato. Limitare i log ai difetti. Misurare separatamente il costo del contesto prima di accorciare una sessione con cache utile. Contabilizzare anche tempo di revisione, disco, Conda e CI.
2. **Team.** Prima di estendere il pilota, campionare richieste reali per tipologia, distinguere cache e input nuovo, registrare correzioni, tempo di verifica e consegne accettate. Fissare budget e responsabile per progetto. Segnalare gli scostamenti prima di aumentare i volumi.
3. **Azienda.** Verificare isolamento, separazione dei progetti, gestione dei segreti, autorizzazioni e audit prima di usare dati riservati. Stimare code e concorrenza dal picco di richieste e dai tempi di CI. La moltiplicazione lineare dei token non dimostra capacità, sicurezza o disponibilità del servizio.

Per prezzi per milione, moltiplicare ciascun volume per la relativa tariffa di input nuovo, input in cache e output, poi dividere la somma per un milione. Per piani a crediti usare il consumo esposto dal piano. Evitare di sommare tariffe a consumo e licenze che includono lo stesso utilizzo.

Confrontare il costo complessivo per consegna accettata con quello del processo precedente sullo stesso mix. Il costo complessivo comprende consumi, licenze incrementali, infrastruttura e lavoro umano incluse correzioni e richieste fallite. Il punto di pareggio in minuti risparmiati per consegna è 60 volte il costo incrementale non umano per consegna diviso per il costo orario del lavoro. Ampliare il pilota solo se il beneficio resta positivo senza aumentare difetti o violazioni dei gate. Mancano ancora un campione di produzione e tariffe effettive per dimostrare un ritorno economico.

[Assessment](../../memory/runs/m1.yaml) · [Test del modello](../../tests/test_m1_closure.py)
