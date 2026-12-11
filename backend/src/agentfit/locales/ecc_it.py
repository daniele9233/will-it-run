"""Italian display names and summaries for the ECC catalog, keyed by guide ID."""

_ROWS = """
coding-standards|Standard di codice|Convenzioni condivise su nomi, leggibilità, immutabilità e revisione del codice.
configure-ecc|Configura ECC|Inventario dell'installazione e configurazione guidata dell'ambito e degli hook in Claude Code.
continuous-learning|Apprendimento continuo|Prima versione dell'estrazione di competenze a fine sessione. Sostituita da continuous-learning-v2.
continuous-learning-v2|Apprendimento continuo v2|Osserva le sessioni con gli hook e ricava regole riutilizzabili, con livelli di confidenza e ambito per progetto.
strategic-compact|Compattazione del contesto|Suggerisce quando sintetizzare il contesto, ad esempio tra due fasi di lavoro o quando la finestra si sta riempiendo.
verification-loop|Ciclo di verifica|Verifica build, tipi, lint, test con copertura, sicurezza e diff. Produce un rapporto con l'esito di ogni controllo.
tdd-workflow|Flusso TDD|Scrivi un test che fallisce, completa l'implementazione minima e rifattorizza. L'obiettivo è almeno l'80% di copertura.
eval-harness|Strumenti di valutazione|Definisci valutazioni delle capacità e delle regressioni prima di scrivere codice. Confronta i risultati con metriche come pass@k.
deployment-patterns|Schemi di rilascio|Flussi di distribuzione, CI/CD, container Docker, controlli di integrità, rollback e preparazione alla produzione.
database-migrations|Migrazioni di database|Migrazioni sicure con passaggi compatibili, indici concorrenti e aggiornamenti a lotti. Include procedure per PostgreSQL.
docker-patterns|Schemi Docker|Docker e Compose per sviluppo locale, reti, volumi, sicurezza dei container e orchestrazione di più servizi.
dmux-workflows|Flussi con dmux|Coordina agenti paralleli in pannelli tmux con dmux, tra cui Claude Code, Codex e OpenCode.
blueprint|Piano di costruzione|Scompone un obiettivo in passaggi della dimensione di una PR, con dipendenze e istruzioni autonome per ciascun passaggio.
content-hash-cache-pattern|Cache basata sull'hash del contenuto|Riutilizza i risultati di elaborazioni costose con chiavi SHA-256 indipendenti dai percorsi e invalidazione automatica.
agentic-engineering|Sviluppo con agenti|Organizza il lavoro degli agenti con valutazioni iniziali, scomposizione delle attività e scelta del modello in base ai costi.
ai-first-engineering|Sviluppo con l'IA|Modello di lavoro per team in cui gli agenti scrivono parte del codice, con verifiche, revisione e responsabilità definite.
agent-harness-construction|Progettazione dell'ambiente degli agenti|Progetta azioni, definizioni degli strumenti e risposte degli strumenti pensando agli agenti che li usano.
autonomous-loops|Cicli autonomi|Schemi di esecuzione autonoma per sessioni sequenziali, PR continue e piani RFC con dipendenze. Guida mantenuta per compatibilità.
continuous-agent-loop|Ciclo continuo degli agenti|Progetta, avvia e recupera flussi continui con verifiche, criteri di arresto e gestione degli errori.
claude-api|API di Claude|
cost-aware-llm-pipeline|Flussi LLM attenti ai costi|Instrada le richieste per complessità, imposta limiti per i tentativi e usa la cache dei prompt per contenere la spesa.
prompt-optimizer|Ottimizzatore di prompt|Analizza intento e informazioni mancanti. Suggerisce guide ECC e propone un prompt pronto da copiare, con motivazione.
foundation-models-on-device|Modelli Apple sul dispositivo|Usa FoundationModels in Swift con generazione guidata, strumenti, streaming e controlli di disponibilità sul dispositivo.
security-review|Revisione di sicurezza|Rivedi autenticazione, input, segreti, API, pagamenti e altre funzioni sensibili con una lista di controlli.
security-scan|Scansione di sicurezza|Controlla configurazioni, impostazioni, server MCP e hook di Claude Code con AgentShield.
django-security|Sicurezza in Django|Buone pratiche per autenticazione, autorizzazioni, CSRF, protezione dei dati e distribuzione di servizi Django.
springboot-security|Sicurezza in Spring Boot|Autenticazione, autorizzazione, convalida, CSRF, segreti, intestazioni, limiti di frequenza e dipendenze.
perl-security|Sicurezza in Perl|Convalida dell'input, esecuzione sicura dei processi, query DBI parametrizzate e controlli con Perl::Critic.
deep-research|Ricerca approfondita|Prepara domande, consulta più fonti con Firecrawl ed Exa e sintetizza i risultati citando le fonti.
market-research|Ricerca di mercato|Analisi di mercato, concorrenza, investimenti e settore, con fonti e sintesi per prendere decisioni.
search-first|Prima cerca, poi scrivi|Cerca strumenti esistenti in npm, PyPI, GitHub e nei cataloghi MCP. Valuta poi se adottarli, estenderli o scrivere codice.
iterative-retrieval|Recupero iterativo del contesto|Affina la ricerca in più passaggi quando un sottoagente non ha ricevuto abbastanza contesto.
exa-search|Ricerca con Exa|Ricerca neurale sul web, nel codice e nelle fonti aziendali tramite Exa MCP.
frontend-patterns|Schemi frontend|Componenti React e Next.js, gestione dello stato, prestazioni e buone pratiche per l'interfaccia.
frontend-slides|Presentazioni HTML|Crea presentazioni HTML animate da zero o convertendo file PowerPoint.
liquid-glass-design|Design Liquid Glass|Applica il design di iOS 26 con materiali, trasparenze, riflessi e animazioni in SwiftUI, UIKit e WidgetKit.
swiftui-patterns|Schemi SwiftUI|Architettura SwiftUI con @Observable, composizione delle viste, navigazione e prestazioni su iOS e macOS.
backend-patterns|Schemi backend|Architettura, API, accesso ai dati e prestazioni per Node.js, Express e route API di Next.js.
api-design|Progettazione di API|Convenzioni REST per risorse, codici HTTP, paginazione, filtri, errori, versioni e limiti di frequenza.
postgres-patterns|Schemi PostgreSQL|Ottimizzazione delle query, schema, indici, permessi e Row Level Security in PostgreSQL.
clickhouse-io|ClickHouse|Schemi e query ClickHouse, ottimizzazione e ingegneria dei dati per carichi analitici.
python-patterns|Schemi Python|Convenzioni idiomatiche, PEP 8, tipi e buone pratiche per applicazioni Python manutenibili.
python-testing|Test in Python|Test con pytest, TDD, fixture, mock, parametrizzazione e misurazione della copertura.
django-patterns|Schemi Django|Architettura Django con DRF, ORM, cache, segnali, middleware e servizi.
django-tdd|TDD in Django|Test con pytest-django, factory_boy e mock. Include procedure per API e test d'integrazione.
django-verification|Verifica di Django|Controlla ambiente, tipi, lint, migrazioni, sicurezza, test, configurazione e log.
golang-patterns|Schemi Go|Convenzioni idiomatiche, gestione degli errori, concorrenza e struttura dei progetti Go.
golang-testing|Test in Go|Test tabellari, sottotest, benchmark, fuzzing e copertura con gli strumenti Go.
java-coding-standards|Standard di codice Java|Nomi, immutabilità, Optional, stream, eccezioni e organizzazione per servizi Spring Boot e Quarkus.
jpa-patterns|Schemi JPA e Hibernate|Entità, associazioni, query, transazioni, auditing, indici, paginazione e pool di connessioni.
kotlin-patterns|Schemi Kotlin|Convenzioni idiomatiche, sicurezza dei null, coroutine, classi sealed, DSL e struttura del progetto.
kotlin-testing|Test in Kotlin|Test con Kotest, MockK, coroutine, proprietà e misurazione della copertura con Kover.
kotlin-coroutines-flows|Coroutine e Flow in Kotlin|Concorrenza strutturata, operatori Flow, gestione dello stato e test per Android e Kotlin Multiplatform.
kotlin-exposed-patterns|Schemi Kotlin Exposed|Query DSL, DAO, transazioni, pool HikariCP, migrazioni Flyway e repository.
kotlin-ktor-patterns|Schemi Kotlin Ktor|Routing, plugin, autenticazione, serializzazione, WebSocket e test dei servizi Ktor.
android-clean-architecture|Clean Architecture su Android|Moduli, direzione delle dipendenze, casi d'uso e accesso ai dati per Android e Kotlin Multiplatform.
compose-multiplatform-patterns|Schemi Compose Multiplatform|Gestione dello stato, navigazione, temi, prestazioni e interfaccia condivisa tra piattaforme.
springboot-patterns|Schemi Spring Boot|API REST, servizi a strati, accesso ai dati, cache, elaborazione asincrona e log.
springboot-tdd|TDD in Spring Boot|Test con JUnit 5, Mockito, MockMvc e Testcontainers, con copertura JaCoCo.
springboot-verification|Verifica di Spring Boot|Verifica build Maven o Gradle, tipi, lint, test d'integrazione e sicurezza delle dipendenze.
swift-concurrency-6-2|Concorrenza in Swift 6.2|Isolamento predefinito e parallelismo esplicito con @concurrent. Include le conformità isolate al main actor.
swift-actor-persistence|Persistenza con actor in Swift|Cache concorrente con salvataggio su file, isolamento dei dati ed eliminazione delle race condition.
cpp-coding-standards|Standard di codice C++|Buone pratiche delle C++ Core Guidelines per scrivere e rivedere codice moderno e manutenibile.
cpp-testing|Test in C++|Imposta o aggiorna test GoogleTest e CTest. Aiuta a diagnosticare errori e ad aggiungere copertura e sanitizer.
perl-patterns|Schemi Perl|Costrutti di Perl 5.36+, convenzioni, gestione degli errori e struttura del codice.
perl-testing|Test in Perl|Test con Test2::V0 o Test::More, Test::MockModule, copertura e approccio TDD.
carrier-relationship-management|Gestione dei vettori|Selezione dei trasportatori, qualificazione, tariffe, richieste d'offerta e valutazione delle prestazioni.
customs-trade-compliance|Dogane e commercio internazionale|Classificazioni HS/HTS, fatture e documenti d'ingresso, Incoterms, accordi commerciali e dazi.
energy-procurement|Acquisto di energia|Acquisto di elettricità e gas, ottimizzazione tariffaria, riduzione dei picchi e confronto delle offerte.
inventory-demand-planning|Pianificazione di scorte e domanda|Previsioni per più punti vendita, segmentazione ABC/XYZ, scorte di sicurezza, riordino e promozioni.
logistics-exception-management|Gestione delle anomalie logistiche|Ritardi, danni, perdite, consegne incomplete e contestazioni con procedure di escalation e reclamo.
production-scheduling|Pianificazione della produzione|Sequenze di lavoro, bilanciamento delle linee, cambi di produzione e gestione dei colli di bottiglia.
quality-nonconformance|Non conformità e qualità|Gestione delle non conformità in produzioni regolamentate. Include analisi delle cause e metodi 5 Perché e 8D.
returns-reverse-logistics|Resi e logistica inversa|Autorizzazione, ricezione e ispezione dei resi, scelta della destinazione, rimborsi e garanzie.
visa-doc-translate|Traduzione dei documenti per visti|Usa l'OCR per tradurre documenti e certificati in inglese. Produce un PDF bilingue con l'immagine originale.
article-writing|Scrittura di articoli|Scrivi articoli, guide, tutorial e newsletter rispettando esempi di tono e linee guida editoriali.
content-engine|Produzione di contenuti|Organizza contenuti nativi per X, LinkedIn, TikTok, YouTube e newsletter, riadattando i materiali esistenti.
crosspost|Pubblicazione su più piattaforme|Adatta il contenuto ai formati e alle convenzioni di X, LinkedIn, Threads e Bluesky.
investor-materials|Materiali per investitori|Prepara o aggiorna pitch deck, schede, memo, candidature ad acceleratori e modelli finanziari.
investor-outreach|Contatti con investitori|Scrivi email di primo contatto, richieste di presentazione, follow-up e aggiornamenti per la raccolta fondi.
x-api|API di X|Pubblicazione, lettura, ricerca e analisi su X tramite API. Include autenticazione OAuth, limiti e formati.
fal-ai-media|Media con fal.ai|Generazione di immagini, video e audio tramite fal.ai MCP, con modalità da testo, immagini e video.
nanoclaw-repl|Console NanoClaw|Usa ed estendi NanoClaw con sessioni Markdown, cambio modello, caricamento di skill e diramazione delle conversazioni.
nutrient-document-processing|Elaborazione documenti con Nutrient|Conversione, OCR, estrazione, oscuramento, firma e compilazione di PDF, documenti, fogli e immagini.
plankton-code-quality|Qualità del codice con Plankton|Controlli durante la scrittura con formattazione, lint e correzioni di Claude tramite hook.
ralphinho-rfc-pipeline|Flusso RFC con Ralphinho|Scompone una RFC in attività con dipendenze e test di accettazione. Coordina ricerca, implementazione e revisione.
regex-vs-llm-structured-text|Regex o LLM per testo strutturato|Usa regex per i casi prevedibili e ricorri a un LLM quando la confidenza è bassa, ad esempio per moduli, fatture e tabelle.
skill-stocktake|Inventario delle skill|Rivedi le skill e i comandi di Claude. Puoi controllare solo quelli modificati oppure fare un inventario completo.
video-editing|Montaggio video|Montaggio assistito di riprese, dalla selezione delle clip alla rifinitura con FFmpeg, Remotion e strumenti audio.
videodb|VideoDB|Carica, indicizza, cerca e modifica video e audio con il Python SDK. Supporta trascrizioni e scene con riferimenti temporali.
project-guidelines-example|Linee guida di progetto|
planner|Pianificatore|Scompone funzionalità complesse e refactoring in passaggi pratici, con rischi, dipendenze e verifiche.
architect|Architetto software|Valuta architettura, scalabilità e decisioni tecniche per funzionalità, nuovi sistemi e refactoring estesi.
tdd-guide|Guida TDD|Guida lo sviluppo partendo dai test e punta ad almeno l'80% di copertura.
code-reviewer|Revisore del codice|Rivede le modifiche per qualità, sicurezza e manutenibilità.
security-reviewer|Revisore della sicurezza|Individua problemi nel trattamento di input, autenticazione, API e dati sensibili. Suggerisce correzioni.
build-error-resolver|Risoluzione degli errori di build|Risolve errori di build e TypeScript con modifiche mirate e di piccola entità.
e2e-runner|Esecuzione dei test end-to-end|Crea, aggiorna ed esegue percorsi utente con Vercel Agent Browser o Playwright.
doc-updater|Aggiornamento della documentazione|Aggiorna README, guide e mappe del codice a partire dai sorgenti.
refactor-cleaner|Pulizia del codice|Analizza codice morto, dipendenze inutilizzate e duplicazioni con knip, depcheck e ts-prune.
database-reviewer|Revisore dei database|Rivede query, migrazioni, schemi, sicurezza e prestazioni di PostgreSQL.
chief-of-staff|Assistente per le comunicazioni|Organizza email, Slack, LINE e Messenger per priorità e prepara bozze di risposta.
harness-optimizer|Ottimizzazione dell'ambiente degli agenti|Misura e migliora affidabilità e costi con valutazioni pass@k e pass^k.
loop-operator|Operatore dei cicli|Monitora processi autonomi e interviene quando il lavoro si blocca.
go-build-resolver|Risoluzione della build Go|Corregge compilazione, vet e lint in Go con modifiche mirate.
go-reviewer|Revisore Go|Rivede codice Go per convenzioni, concorrenza, errori e prestazioni.
kotlin-build-resolver|Risoluzione della build Kotlin|Corregge problemi di compilazione, Gradle e dipendenze Kotlin con modifiche mirate.
kotlin-reviewer|Revisore Kotlin|Rivede convenzioni, coroutine, sicurezza dei null, Compose e architettura Android e KMP.
python-reviewer|Revisore Python|Rivede convenzioni PEP 8, tipi, sicurezza, prestazioni e uso idiomatico di Python.
plan|Pianifica|Riformula i requisiti, valuta i rischi e propone un piano. Attende conferma prima di modificare il codice.
verify|Verifica|Controlla build, tipi, lint, test, sicurezza e diff, con un rapporto finale.
tdd|Sviluppo guidato dai test|Scrivi prima il test, poi l'implementazione minima. Rifattorizza con i test verdi e controlla la copertura.
code-review|Rivedi il codice|Rivedi le modifiche locali o una pull request GitHub con una lista di controlli.
build-fix|Correggi la build|Identifica il sistema di build e corregge gradualmente gli errori di compilazione o dei tipi.
e2e|Test end-to-end|Imposta test Playwright con page object, configurazione CI e gestione dei test instabili.
eval|Valuta|Definisci valutazioni delle capacità e delle regressioni. Misura e confronta i risultati.
checkpoint|Punto di controllo|Crea, verifica o elenca i punti di controllo del flusso di lavoro dopo le verifiche.
test-coverage|Copertura dei test|Analizza la copertura, individua le lacune e aggiunge test per raggiungere la soglia prevista.
update-docs|Aggiorna la documentazione|Sincronizza la documentazione con script, schemi, route ed esportazioni che fanno da fonte.
update-codemaps|Aggiorna le mappe del codice|Analizza il progetto e produce mappe sintetiche della sua architettura.
refactor-clean|Rimuovi il codice inutilizzato|Individua e rimuove il codice morto, verificando il progetto a ogni passaggio.
orchestrate|Coordina gli agenti|Organizza più agenti in parallelo con dmux e tmux, usando ambienti come Claude Code, Codex o OpenCode.
aside|Domanda a margine|Risponde a una domanda breve e riprende il lavoro precedente conservandone il contesto.
claw|Claw|Usa la console NanoClaw per sessioni persistenti, cambio modello, skill e diramazioni della conversazione.
evolve|Fai evolvere le regole|Analizza le regole apprese e propone di combinarle o promuoverle in guide più strutturate.
learn|Apprendi dalla sessione|Estrae schemi riutilizzabili dalla sessione e suggerisce guide o skill da salvare dopo approvazione.
learn-eval|Valuta ciò che hai appreso|Estrae schemi dalla sessione, li valuta prima del salvataggio e propone l'ambito globale o di progetto.
loop-start|Avvia un ciclo|Prepara un ciclo autonomo con criteri di arresto e indica i comandi per avviarlo e monitorarlo.
loop-status|Stato del ciclo|Mostra stato, avanzamento, segnali di errore e interventi consigliati.
model-route|Scegli il modello|Consiglia la fascia di modello in base a complessità, rischio e budget dell'attività.
multi-plan|Piano con più modelli|Prepara un piano con Codex e Antigravity senza modificare il codice. Richiede il runtime ccg-workflow.
multi-execute|Esegui il piano con più modelli|Attua un piano elaborato da più modelli lasciando a Claude la scrittura sul filesystem.
multi-frontend|Frontend con più modelli|Coordina più modelli per componenti, layout, animazioni e rifinitura dell'interfaccia.
multi-backend|Backend con più modelli|Coordina più modelli per API, algoritmi, dati e logica applicativa.
multi-workflow|Sviluppo con più modelli|Coordina ricerca, pianificazione, esecuzione, ottimizzazione e revisione.
prompt-optimize|Ottimizza il prompt|Analizza il prompt, propone guide ECC pertinenti e restituisce una riscrittura con motivazione.
instinct-export|Esporta le regole apprese|Esporta in un file le regole apprese nell'ambito di progetto o globale.
instinct-import|Importa le regole apprese|Importa regole da un file o da un URL nell'ambito di progetto o globale.
instinct-status|Stato delle regole apprese|Mostra le regole di progetto e globali con i rispettivi livelli di confidenza.
promote|Promuovi le regole|Estende all'ambito globale le regole apprese per un singolo progetto.
skill-create|Crea una skill|Analizza la cronologia Git locale per ricavare convenzioni e generare file SKILL.md.
quality-gate|Controllo qualità|Esegue il controllo di formattazione ECC su un file e indica le correzioni necessarie.
harness-audit|Verifica dell'ambiente degli agenti|Esegue un controllo riproducibile del repository e restituisce una lista di priorità.
save-session|Salva la sessione|Salva lo stato della sessione con la data, per poter riprendere il lavoro in seguito.
resume-session|Riprendi la sessione|Carica la sessione salvata più recente e riprende il lavoro dal contesto disponibile.
sessions|Sessioni|Gestisce cronologia, alias e metadati delle sessioni di Claude Code.
projects|Progetti|Elenca i progetti conosciuti con le statistiche delle regole apprese.
setup-pm|Configura il gestore pacchetti|Imposta il gestore preferito tra npm, pnpm, Yarn e Bun.
pm2|PM2|Analizza il progetto e genera comandi PM2 per i servizi frontend, backend o database rilevati.
go-build|Compila Go|Corregge incrementalmente errori di build, avvisi vet e problemi di lint in Go.
go-review|Rivedi il codice Go|Rivede convenzioni, concorrenza, gestione degli errori e sicurezza di Go.
go-test|Testa il codice Go|Applica il TDD con test tabellari e verifica l'80% di copertura con go test -cover.
kotlin-build|Compila Kotlin|Corregge incrementalmente errori di Gradle, compilazione e dipendenze Kotlin.
kotlin-review|Rivedi il codice Kotlin|Rivede convenzioni, coroutine, sicurezza dei null e sicurezza applicativa.
kotlin-test|Testa il codice Kotlin|Applica il TDD con Kotest e verifica almeno l'80% di copertura con Kover.
gradle-build|Compila con Gradle|Corregge errori di build Gradle nei progetti Android e Kotlin Multiplatform.
python-review|Rivedi il codice Python|Rivede conformità a PEP 8, uso idiomatico, tipi, sicurezza e prestazioni.
"""

ITEMS_IT = {guide_id: (name, description) for guide_id, name, description in
            (line.split("|", 2) for line in _ROWS.strip().splitlines())}
