"""Italian catalog for text the core produces. Keys are the English source strings.

Placeholders, including their format specs (``{gb:.1f}``), must match the key exactly.
``scripts/list_core_strings.py`` lists keys that have no entry here.
"""

MESSAGES: dict[str, str] = {
    "The local Qwen4 Strata files are missing.": "Mancano i file locali di Qwen4 Strata.",
    "The local qwen4_fast files are missing.": "Mancano i file locali di qwen4_fast.",
    "qwen4_fast is available for text chat.": "qwen4_fast è disponibile per la chat testuale.",
    "Qwen4 Strata is available for text chat.": "Qwen4 Strata è disponibile per la chat testuale.",
    "Choose Qwen4 Compact to use Blender in Chat.": "Scegli Qwen4 Compact per usare Blender nella chat.",
    "Choose Qwen4 Compact with vision to attach images.": "Scegli Qwen4 Compact con visione per allegare immagini.",
    "Choose Qwen4 Compact or Inkling 2 Mini with vision to use images.": "Scegli Qwen4 Compact o Inkling 2 Mini con visione per usare le immagini.",
    "The local Inkling 2 Mini files or llama.cpp server are missing.": "Mancano i file locali di Inkling 2 Mini o il server llama.cpp.",
    "The local Inkling image reader is unavailable.": "Il lettore locale di immagini di Inkling non è disponibile.",
    "Inkling 2 Mini could not start at {n} tokens. See {path}.": "Impossibile avviare Inkling 2 Mini con {n} token. Consulta {path}.",
    "The local Strata image reader is unavailable.": "Il lettore locale di immagini Strata non è disponibile.",
    "Attach up to four PNG or JPEG images, each at most 5 MB.": "Allega fino a quattro immagini PNG o JPEG da massimo 5 MB ciascuna.",
    "Blender could not be found on this PC.": "Blender non è stato trovato su questo PC.",
    "The requested context exceeds this model's maximum.": "Il contesto richiesto supera il massimo del modello.",
    "The cloud provider sets this model's context window.": "La finestra di contesto di questo modello è definita dal fornitore cloud.",
    "The Qwen4 prompt leaves no room for an answer in the {limit}-token context.": "Il prompt di Qwen4 occupa tutto il contesto da {limit} token e non lascia spazio per la risposta.",
    "Qwen4 Strata did not return an answer.": "Qwen4 Strata non ha restituito una risposta.",
    "Not enough space in {path}. Free: {free:.1f} GB; required: {required:.1f} GB including a {reserve:.1f} GB reserve.": "Spazio insufficiente in {path}. Liberi: {free:.1f} GB; necessari: {required:.1f} GB, inclusa una riserva di {reserve:.1f} GB.",
    "Could not check the local 3D setup through WSL.": "Impossibile verificare la configurazione 3D locale tramite WSL.",
    "Could not check local Hi3D setup.": "Impossibile verificare la configurazione locale di Hi3D.",
    "This 720p video model needs at least 1280 x 720 pixels. Choose a higher generation resolution.": "Questo modello video 720p richiede almeno 1280 x 720 pixel. Scegli una risoluzione di generazione maggiore.",
    "HIGH": "ALTA",
    "MEDIUM": "MEDIA",
    "LOW": "BASSA",
    "UNKNOWN": "SCONOSCIUTA",
    "PERFECT": "PERFETTO",
    "EXCELLENT": "ECCELLENTE",
    "GOOD": "BUONO",
    "ACCEPTABLE": "ACCETTABILE",
    "SLOW": "LENTO",
    "MEMORY TIGHT": "MEMORIA AL LIMITE",
    "NOT RECOMMENDED": "SCONSIGLIATO",
    "IMPOSSIBLE": "IMPOSSIBILE",
    "Infrastructure": "Infrastruttura",
    "Content": "Contenuti",
    "Research": "Ricerca",
    "Creative": "Creatività",
    "Automation": "Automazione",
    "Windows Administration": "Amministrazione Windows",
    "Networking": "Reti",
    "Cybersecurity": "Sicurezza informatica",
    "Enterprise Documentation": "Documentazione aziendale",
    "Technical Documentation": "Documentazione tecnica",
    "Creative Writing": "Scrittura creativa",
    "Book Writing": "Scrittura di libri",
    "Editing": "Revisione di testi",
    "Translation": "Traduzione",
    "Scientific Research": "Ricerca scientifica",
    "Biomedical Research": "Ricerca biomedica",
    "Legal Document Analysis": "Analisi di documenti legali",
    "Image": "Immagini",
    "Photography": "Fotografia",
    "Computer Use": "Uso del computer",
    "Browser Automation": "Automazione del browser",
    "Coding": "Programmazione",
    "Reasoning": "Ragionamento",
    "Vision": "Visione",
    "Writing": "Scrittura",
    "Large 70B models": "Modelli grandi da 70B",
    "coding": "programmazione",
    "reasoning": "ragionamento",
    "writing": "scrittura",
    "but": "ma",
    "Installed file: {file} ({quant}).": "File installato: {file} ({quant}).",
    "Excellent {skill} capability (estimate, {confidence} confidence)":
        "Capacità eccellente in {skill} (stima, affidabilità {confidence})",
    "Strong {skill} capability (estimate, {confidence} confidence)":
        "Capacità solida in {skill} (stima, affidabilità {confidence})",
    "Moderate {skill} capability for this job (estimate)": "Capacità moderata in {skill} per questo compito (stima)",
    "Quality unknown: parameter count not available": "Qualità sconosciuta: numero di parametri non disponibile",
    "Tool use supported": "Supporta l'uso di strumenti",
    "Tool use not confirmed for this model": "Uso di strumenti non confermato per questo modello",
    "Accepts images": "Accetta immagini",
    "Uncensored / abliterated build ({evidence})": "Versione uncensored / abliterated ({evidence})",
    "Limited metadata: {fields} unknown": "Metadati limitati: sconosciuti {fields}",
    "several fields": "diversi campi",
    "{name} has slightly stronger expected quality ({a:.0f} vs {b:.0f})":
        "{name} ha una qualità attesa leggermente superiore ({a:.0f} contro {b:.0f})",
    "requires partial CPU offload": "richiede di spostare parte del modello sulla CPU",
    "expected ~{a:.0f} tok/s versus ~{b:.0f} tok/s": "previsti ~{a:.0f} tok/s contro ~{b:.0f} tok/s",
    "leaves only {gb:.1f} GB of VRAM reserve": "lascia solo {gb:.1f} GB di riserva di VRAM",
    "poor choice for concurrent agents": "scelta poco adatta ad agenti in parallelo",
    "only fits at {a}, a heavier quantization than {b}": "ci sta solo a {a}, una quantizzazione più spinta di {b}",
    "lower overall Will It Run score ({a:.1f} vs {b:.1f})": "punteggio Will It Run complessivo più basso ({a:.1f} contro {b:.1f})",
    "Showing fit for a hypothetical {gb:g} GB GPU, not this PC.":
        "Compatibilità calcolata per una GPU ipotetica da {gb:g} GB, non per questo PC.",
    "No uncensored models are cached yet. Connect to the Internet to search Hugging Face.":
        "Nessun modello uncensored è ancora in cache. Collegati a Internet per cercare su Hugging Face.",
    "Hugging Face search is disabled in Settings; showing cached and built-in models only.":
        "La ricerca su Hugging Face è disattivata nelle Impostazioni: sono mostrati solo i modelli in cache e integrati.",
    "Hugging Face is unreachable ({error}); showing cached and built-in models only.":
        "Hugging Face non è raggiungibile ({error}): sono mostrati solo i modelli in cache e integrati.",
    "Measured on this PC.": "Misurato su questo PC.",
    "Measured {tps:.0f} tok/s on this PC.": "Misurati {tps:.0f} tok/s su questo PC.",
    "Estimated ~{tps:.0f} tok/s ({confidence} confidence).": "Stimati ~{tps:.0f} tok/s (affidabilità {confidence}).",
    "Needs {need:.1f} GB but only {vram:.1f} GB VRAM and {ram:.1f} GB RAM are safely usable.":
        "Richiede {need:.1f} GB ma sono utilizzabili in sicurezza solo {vram:.1f} GB di VRAM e {ram:.1f} GB di RAM.",
    "Fits completely on your GPU.": "Entra completamente nella tua GPU.",
    "Too large for one card; split across your GPUs.": "Troppo grande per una sola scheda: diviso tra le tue GPU.",
    "Leaves only {mb:.0f} MB of the recommended VRAM budget.": "Lascia solo {mb:.0f} MB del budget di VRAM consigliato.",
    "Leaves {gb:.1f} GB of VRAM headroom for Windows and other apps.":
        "Lascia {gb:.1f} GB di VRAM liberi per Windows e le altre app.",
    "Little room left for a second model or a larger context.": "Poco spazio per un secondo modello o un contesto più lungo.",
    "Requires partial CPU offload: {share:.0f}% of the weights on the GPU, {ram:.1f} GB in system RAM.":
        "Richiede di usare anche la CPU: {share:.0f}% dei pesi sulla GPU, {ram:.1f} GB nella RAM di sistema.",
    "Leaves almost no VRAM reserve; poor choice for concurrent agents.":
        "Non lascia quasi riserva di VRAM: scelta poco adatta ad agenti in parallelo.",
    "Runs on the CPU only, using {gb:.1f} GB of system RAM.": "Gira solo sulla CPU, usando {gb:.1f} GB di RAM di sistema.",
    "{k}K context fits comfortably.": "Un contesto di {k}K ci sta comodamente.",
    "Context reduced to {n} tokens so the model fits in memory.":
        "Contesto ridotto a {n} token perché il modello entri in memoria.",
    "Will It Run selected {chosen} instead of {alt}: {alt} would leave only {mb:.0f} MB of usable VRAM, while {chosen} "
    "leaves about {gb:.1f} GB and is more stable on this computer.":
        "Will It Run ha scelto {chosen} invece di {alt}: {alt} lascerebbe solo {mb:.0f} MB di VRAM utilizzabile, mentre "
        "{chosen} ne lascia circa {gb:.1f} GB ed è più stabile su questo computer.",
    "Will It Run selected {chosen} instead of {alt}: {alt} needs partial CPU offload and would run at about "
    "{alt_tps:.0f} tok/s instead of {tps:.0f} tok/s.":
        "Will It Run ha scelto {chosen} invece di {alt}: {alt} dovrebbe usare anche la CPU e girerebbe a circa "
        "{alt_tps:.0f} tok/s invece di {tps:.0f} tok/s.",
    "{quant} does not fit this computer ({category}).": "{quant} non è adatto a questo computer ({category}).",
    "Smaller quantizations would also run, but {quant} keeps more of the model's quality while still fitting.":
        "Girerebbero anche quantizzazioni più piccole, ma {quant} conserva più qualità del modello pur entrando in memoria.",
    "CPU-only inference; speed depends heavily on RAM speed and thread count.":
        "Inferenza solo su CPU: la velocità dipende molto dalla velocità della RAM e dal numero di thread.",
    "Mixture-of-experts model: only active experts are read per token.":
        "Modello mixture-of-experts: per ogni token vengono letti solo gli esperti attivi.",
    "Split across GPUs: about 10% slower than a single card.": "Diviso tra più GPU: circa il 10% più lento di una scheda singola.",
    "{share:.0f}% of the weights run from system RAM, which is much slower than VRAM.":
        "Il {share:.0f}% dei pesi gira dalla RAM di sistema, molto più lenta della VRAM.",
    "GPU memory bandwidth unknown; estimate uses a per-backend constant.":
        "Banda di memoria della GPU sconosciuta: la stima usa una costante per backend.",
    "System RAM: {total:.1f} GB - {reserve:.1f} GB reserved for Windows and apps = {usable:.1f} GB recommended usable":
        "RAM di sistema: {total:.1f} GB - {reserve:.1f} GB riservati a Windows e alle app = {usable:.1f} GB utilizzabili consigliati",
    "{name}: {total:.1f} GB - {os:.1f} GB Windows/desktop - {safety:.1f} GB safety = {usable:.1f} GB recommended usable":
        "{name}: {total:.1f} GB - {os:.1f} GB Windows/desktop - {safety:.1f} GB di sicurezza = {usable:.1f} GB utilizzabili consigliati",
    "{n} {backend} GPUs: one model can be split across them (llama.cpp layer split) for about {gb:.1f} GB, "
    "not the raw sum. Runtimes without splitting are limited to the largest single GPU.":
        "{n} GPU {backend}: un modello può essere diviso tra loro (layer split di llama.cpp) per circa {gb:.1f} GB, "
        "non la somma completa. I runtime che non dividono i modelli sono limitati alla GPU singola più grande.",
    "Near lossless": "Quasi senza perdita",
    "Very low loss": "Perdita molto bassa",
    "Low loss": "Perdita bassa",
    "Noticeable loss": "Perdita percepibile",
    "High loss": "Perdita alta",
    "Severe loss": "Perdita grave",
    "Unknown": "Sconosciuta",
    "Original precision": "Precisione originale",
    "Unquantized weights: this is the model exactly as published.":
        "Pesi non quantizzati: è il modello esattamente come pubblicato.",
    "+{delta} perplexity over the original, measured by llama.cpp on {model}.":
        "+{delta} di perplessità rispetto all'originale, misurato da llama.cpp su {model}.",
    "No published figure for {quant}; shown with the one for {nearest} (+{delta}), the closest measured quantization.":
        "Nessun dato pubblicato per {quant}: è mostrato quello di {nearest} (+{delta}), la quantizzazione misurata più vicina.",
    "No published perplexity for {quant}. Shown with {proxy}, the smallest measured quantization of the same bit "
    "width; treat it as a rough guide.":
        "Nessuna perplessità pubblicata per {quant}. È mostrato con {proxy}, la quantizzazione misurata più piccola "
        "con gli stessi bit: prendilo come indicazione di massima.",
    "No published figure for {quant}; placed with other {bits}-bit quantizations.":
        "Nessun dato pubblicato per {quant}: collocato con le altre quantizzazioni a {bits} bit.",
    "This quantization is not recognized, so no accuracy figure is shown.":
        "Questa quantizzazione non è riconosciuta, quindi non viene mostrato alcun dato di accuratezza.",
    "Measured on one 8B model. Larger models usually lose less at the same quantization; smaller ones lose more.":
        "Misurato su un solo modello da 8B. I modelli più grandi di solito perdono meno a parità di quantizzazione; "
        "quelli più piccoli perdono di più.",
    "It needs {required:.1f} GB but only {available:.1f} GB is safely available on {drive} ({free:.1f} GB free "
    "minus a {reserve:.1f} GB reserve).":
        "Servono {required:.1f} GB ma su {drive} sono disponibili in sicurezza solo {available:.1f} GB "
        "({free:.1f} GB liberi meno una riserva di {reserve:.1f} GB).",
    "NOT SAFE: {reason}": "NON SICURO: {reason}",
    "{gb:.0f} GB will remain free on {drive}.": "Su {drive} resteranno liberi {gb:.0f} GB.",
    "SAFE TO INSTALL: {reason}": "SICURO DA INSTALLARE: {reason}",
    "Use a smaller quantization: {option}": "Usa una quantizzazione più piccola: {option}",
    "Choose a smaller model": "Scegli un modello più piccolo",
    "Delete unused models to free space": "Elimina i modelli che non usi per liberare spazio",
    "Save to drive {drive} instead ({gb:.0f} GB safely available)":
        "Salva invece sul disco {drive} ({gb:.0f} GB disponibili in sicurezza)",
    "LM Studio already stores models here and there is room for more.":
        "LM Studio salva già qui i modelli e c'è spazio per altri.",
    "Most free space. LM Studio's current folder is nearly full.":
        "Più spazio libero. La cartella attuale di LM Studio è quasi piena.",
    "Most free space. LM Studio's folder was not found.": "Più spazio libero. La cartella di LM Studio non è stata trovata.",
    "Saved to {folder} and linked into LM Studio's folder.": "Salvato in {folder} e collegato nella cartella di LM Studio.",
    "Saved to {folder}. LM Studio already has a file with this name.":
        "Salvato in {folder}. LM Studio ha già un file con questo nome.",
    "Saved to {folder}, but Windows did not allow linking it into LM Studio's folder ({folder_lm}). LM Studio will "
    "not list it until you move it there, or turn on Developer Mode in Windows and download again.":
        "Salvato in {folder}, ma Windows non ha permesso di collegarlo nella cartella di LM Studio ({folder_lm}). "
        "LM Studio non lo elencherà finché non lo sposti lì, oppure attiva la Modalità sviluppatore di Windows e scarica di nuovo.",
    "Choose a full folder path, for example D:\\AI\\Models.": "Scegli il percorso completo di una cartella, ad esempio D:\\AI\\Models.",
    "Drive {drive} does not exist on this computer.": "Il disco {drive} non esiste su questo computer.",
    "{path} is a file, not a folder.": "{path} è un file, non una cartella.",
    "LM Studio's models folder is unknown. Choose a folder for this download.":
        "La cartella dei modelli di LM Studio è sconosciuta. Scegli una cartella per questo download.",
    "Unknown download method: {choice}": "Metodo di download sconosciuto: {choice}",
    "The file size is unknown, so disk safety cannot be verified. Refresh the model's file list first.":
        "La dimensione del file è sconosciuta, quindi non si può verificare la sicurezza del disco. Aggiorna prima l'elenco dei file del modello.",
    "LM Studio's own downloader cannot be paused. Stop it from LM Studio, or use Will It Run's downloader next time.":
        "Il downloader di LM Studio non si può mettere in pausa. Fermalo da LM Studio, oppure la prossima volta usa il downloader di Will It Run.",
    "LM Studio's own downloader cannot be stopped from here. Stop it from LM Studio, or use Will It Run's downloader next time.":
        "Il downloader di LM Studio non si può fermare da qui. Fermalo da LM Studio, oppure la prossima volta usa il downloader di Will It Run.",
    "Stop the download before removing it.": "Ferma il download prima di rimuoverlo.",
    "Incomplete download: got {got} of {total} bytes. Retry to resume from where it stopped.":
        "Download incompleto: ricevuti {got} byte su {total}. Riprova per riprendere da dove si è fermato.",
    "LM Studio did not return a download job (status: {status}).":
        "LM Studio non ha restituito un download in corso (stato: {status}).",
    "LM Studio reported that the download failed.": "LM Studio ha segnalato che il download è fallito.",
    "SHA-256 mismatch: the downloaded file is corrupt and was deleted. Retry the download.":
        "SHA-256 non corrispondente: il file scaricato è corrotto ed è stato eliminato. Riprova il download.",
    "Interrupted when Will It Run closed; resume to continue.": "Interrotto alla chiusura di Will It Run: riprendi per continuare.",
    "Model download complete": "Download del modello completato",
    "The agent has a question": "L'agente ha una domanda",
    "Model download failed": "Download del modello non riuscito",
    "Hugging Face returned HTTP {code} for {file}": "Hugging Face ha risposto HTTP {code} per {file}",
    "Coding Team": "Team di programmazione",
    "Tech lead, planner, human-approved plan, developer, test loop and code review.":
        "Tech lead, pianificatore, piano approvato da te, sviluppatore, ciclo di test e revisione del codice.",
    "DevOps Team": "Team DevOps",
    "Supervisor, architect, human-approved design, engineer, validation loop, documentation and technical review.":
        "Supervisore, architetto, progetto approvato da te, ingegnere, ciclo di validazione, documentazione e revisione tecnica.",
    "Documentation Team": "Team di documentazione",
    "Supervisor, documentation specialist and a technical review loop.":
        "Supervisore, specialista di documentazione e un ciclo di revisione tecnica.",
    "Three.js Team": "Team Three.js",
    "Art direction, scene architecture, three parallel builders, integration, browser test and performance loop.":
        "Direzione artistica, architettura della scena, tre sviluppatori in parallelo, integrazione, test nel browser e ciclo sulle prestazioni.",
    "Writing Team": "Team di scrittura",
    "Editorial direction, author, editor rewrite loop, fact check, proofreading and final review.":
        "Direzione editoriale, autore, ciclo di riscrittura con l'editor, verifica dei fatti, correzione di bozze e revisione finale.",
    "Computer Use Team": "Team per l'uso del computer",
    "Plan, permission check, observe-decide-classify-execute-verify loop with human approval for risky actions.":
        "Piano, controllo dei permessi, ciclo osserva-decidi-classifica-esegui-verifica con approvazione umana per le azioni rischiose.",
    "Adversarial Blackboard": "Lavagna avversariale",
    "A researcher posts claims with quotes; a skeptic who never sees the reasoning tries to break them; code keeps only the claims whose quote is really in the evidence and survived; the answer is written from those alone.":
        "Un ricercatore pubblica affermazioni con citazioni; uno scettico che non vede mai il ragionamento prova a smontarle; il codice tiene solo le affermazioni la cui citazione è davvero nelle prove e che hanno retto; la risposta viene scritta solo da quelle.",
    "Commit DAG": "DAG di commit",
    "Two authors work on the same specification without seeing each other. An independent reviewer approves or rejects each commit; code recomputes the hashes and passes only what was approved unchanged; the merger never sees the rest.":
        "Due autori lavorano sulla stessa specifica senza vedersi. Un revisore indipendente approva o respinge ogni commit; il codice ricalcola gli hash e fa passare solo ciò che è stato approvato senza modifiche; chi unisce il lavoro non vede mai il resto.",
    "Fail-Closed Swarm": "Sciame fail-closed",
    "A gate runs before any model. The router can only name an expert from a fixed list, or refuse. The expert's claims go to a validator and a quote check; if nothing survives another expert is tried, three activations at most, and then the run refuses instead of answering.":
        "Un controllo gira prima di qualsiasi modello. Il router può nominare solo un esperto di una lista fissa, oppure rifiutare. Le affermazioni dell'esperto passano da un validatore e da un controllo delle citazioni; se non resta nulla si prova un altro esperto, tre attivazioni al massimo, poi l'esecuzione rifiuta invece di rispondere.",
    "Deferred-Consensus Delphi": "Delphi a consenso differito",
    "Three panelists vote on the same propositions from the same evidence, blind to each other. Code counts the votes afterwards; what splits the panel gets one more round with anonymous counts; what is still contested is reported as unresolved, and without a quorum the run ends with INSUFFICIENT_CONSENSUS.":
        "Tre esperti votano le stesse proposizioni sulle stesse prove, senza vedersi. Il codice conta i voti dopo; ciò che divide il gruppo ha un secondo giro con conteggi anonimi; ciò che resta conteso viene riportato come irrisolto e, senza quorum, l'esecuzione finisce con INSUFFICIENT_CONSENSUS.",
    "Evidence dossier": "Fascicolo delle prove",
    "Runs before any model. Collects the request and the text files of the documents folder into numbered sources, records the SHA-256 of each, and stops the run when there is too little evidence or the request is too long. Everything an agent later quotes is checked against this text.":
        "Gira prima di qualsiasi modello. Raccoglie la richiesta e i file di testo della cartella dei documenti in fonti numerate, registra lo SHA-256 di ognuna e ferma l'esecuzione quando le prove sono troppo poche o la richiesta è troppo lunga. Tutto ciò che un agente cita dopo viene confrontato con questo testo.",
    "Claim filter": "Filtro delle affermazioni",
    "Keeps a claim only if its quote exists word for word in the evidence and, when an auditor is set, the auditor's verdict says it holds. A claim with no quote, an invented quote or no verdict is discarded. It proves the quote is real, not that the claim reads it correctly: that is the auditor's job.":
        "Tiene un'affermazione solo se la sua citazione esiste parola per parola nelle prove e, quando c'è un revisore, se il suo verdetto dice che regge. Un'affermazione senza citazione, con una citazione inventata o senza verdetto viene scartata. Dimostra che la citazione è vera, non che l'affermazione la legga correttamente: quello è il lavoro del revisore.",
    "Consensus tally": "Conteggio del consenso",
    "Counts the panel's votes on each proposition. A vote backed by a quote found in the evidence weighs 1, a vote without one weighs half, and in a second round a vote against the earlier majority without a quote weighs nothing. A proposition is decided only when one side reaches the threshold and holds a real quote; the rest stay contested. The threshold is a setting, not a calibrated value.":
        "Conta i voti del gruppo su ogni proposizione. Un voto con una citazione trovata nelle prove pesa 1, un voto senza pesa la metà, e al secondo giro un voto contro la maggioranza precedente senza citazione non pesa nulla. Una proposizione è decisa solo quando una parte raggiunge la soglia e ha una citazione vera; le altre restano contese. La soglia è un'impostazione, non un valore calibrato.",
    "Commit check": "Controllo dei commit",
    "Recomputes the SHA-256 of every commit and lets one through only if the reviewer approved it and the hash equals the one recorded when the reviewer read it. A commit that was rejected, not reviewed, or changed after its review is dropped. The merge step is shown only what passes.":
        "Ricalcola lo SHA-256 di ogni commit e lo fa passare solo se il revisore lo ha approvato e l'hash è uguale a quello registrato quando lo ha letto. Un commit respinto, non revisionato o modificato dopo la revisione viene scartato. Al passo di unione viene mostrato solo ciò che passa.",
    "Audit trail": "Tracciato di verifica",
    "The last step. Checks that every item the answer says it relies on was accepted earlier, recomputes every recorded hash, and releases the answer together with the list of steps, what each one read and its SHA-256. It checks the citations the answer declares, not the wording of the answer.":
        "L'ultimo passo. Controlla che ogni elemento su cui la risposta dice di basarsi sia stato accettato prima, ricalcola ogni hash registrato e rilascia la risposta insieme all'elenco dei passi, a ciò che ognuno ha letto e al suo SHA-256. Controlla le citazioni dichiarate dalla risposta, non il testo della risposta.",
    "Preparation": "Preparazione",
    "Fetches the cloning kit at its pinned commit, puts its project in the folder (unless the folder already is one), installs its packages and Playwright's Chromium.":
        "Scarica il kit di clonazione alla versione fissata, mette il suo progetto nella cartella (a meno che lo sia già), installa i pacchetti e il Chromium di Playwright.",
    "Build check": "Controllo della build",
    "Runs the project's check script (lint, typecheck, production build). A failure is sent back, with the log, to the agent that wrote the code.":
        "Esegue lo script di controllo del progetto (lint, typecheck, build di produzione). Un errore torna, con il log, all'agente che ha scritto il codice.",
    "Capture": "Cattura",
    "Opens the page in Chrome, lets it settle, removes banners and pop-ups, takes the reference screenshots and freezes the rendered page with its styles, pictures and fonts.":
        "Apre la pagina in Chrome, la lascia assestare, toglie banner e popup, fa gli screenshot di riferimento e congela la pagina disegnata con i suoi stili, le immagini e i font.",
    "Study": "Studio",
    "Opens the page in Chrome, measures its styles, scripts, structure, scroll and hover, and writes the Site DNA and a style guide.":
        "Apre la pagina in Chrome, ne misura stili, script, struttura, scroll e hover, e scrive il DNA del sito e una guida di stile.",
    "Record": "Registrazione",
    "Opens the page in Chrome, scrolls it, and stores every answer the page receives, then points the stored text at this PC.":
        "Apre la pagina in Chrome, la scorre e conserva ogni risposta che la pagina riceve, poi fa puntare il testo conservato a questo PC.",
    "Verify": "Verifica",
    "Opens the live page and the replay at two widths, follows what moves while scrolling, compares screenshots and lists what the replay lacked. It gives numbers, not a verdict.":
        "Apre la pagina dal vivo e la riproduzione a due larghezze, segue ciò che si muove mentre scorre, confronta gli screenshot ed elenca ciò che alla riproduzione mancava. Da numeri, non un verdetto.",
    "Project": "Progetto",
    "Turns the capture into a Next.js project, one component for each section (a model may name them), installs and builds it.":
        "Trasforma la cattura in un progetto Next.js, un componente per ogni sezione (un modello può dar loro i nomi), lo installa e lo compila.",
    "Measure": "Misura",
    "Serves the built clone and compares its screenshots with the original's, over the page and over each section.":
        "Serve il clone compilato e ne confronta gli screenshot con quelli dell'originale, su tutta la pagina e su ogni sezione.",
    "Prepare": "Prepara",
    "Copies the picture into the project, measures its colours and bands, writes the Next.js and GSAP project, copies the skills and installs the packages.":
        "Copia l'immagine nel progetto, ne misura i colori e le fasce, scrive il progetto Next.js e GSAP, copia le skill e installa i pacchetti.",
    "Analyze": "Analizza",
    "A model that sees writes the picture's composition as regions; the picture is cut into them.":
        "Un modello che vede scrive la composizione dell'immagine come regioni; l'immagine viene ritagliata in esse.",
    "Compose": "Componi",
    "A model writes one component for each region from its crop; the places come from the composition.":
        "Un modello scrive un componente per ogni regione dal suo ritaglio; le posizioni vengono dalla composizione.",
    "Builds and shows the page at the picture's size and compares it with the picture, region by region.":
        "Compila e mostra la pagina alla dimensione dell'immagine e la confronta con l'immagine, regione per regione.",
    "Refine": "Rifinisci",
    "The weakest regions are written again from the crop and the score; the old code comes back if it is not better.":
        "Le regioni più deboli vengono riscritte dal ritaglio e dal punteggio; il vecchio codice torna se non è migliore.",
    "Motion": "Movimento",
    "A model chooses the numbers of a GSAP animation (the intro, the parallax, the hover); it stays only if the page at rest still matches.":
        "Un modello sceglie i numeri di un'animazione GSAP (intro, parallax, hover); resta solo se la pagina ferma coincide ancora.",
    "Refusal": "Rifiuto",
    "Ends the run without an answer, with a named verdict. A workflow routes here when no trusted path produced something that could be verified: refusing is the outcome, not a failure to be worked around.":
        "Chiude l'esecuzione senza risposta, con un verdetto esplicito. Un workflow arriva qui quando nessun percorso affidabile ha prodotto qualcosa di verificabile: rifiutare è l'esito, non un errore da aggirare.",
    "This master prompt does not exist.": "Questo prompt master non esiste.",
    "This mirror does not exist.": "Questa copia viva non esiste.",
    "The mirror has not finished yet: there is no report to show.": "La copia viva non è ancora finita: non c'è ancora un rapporto da mostrare.",
    "There is no recording to show yet.": "Non c'è ancora una registrazione da mostrare.",
    "This study does not exist.": "Questo studio non esiste.",
    "The study has not finished yet: there is no Site DNA to show.": "Lo studio non è ancora finito: non c'è ancora un DNA del sito da mostrare.",
    "Write the address of a website.": "Scrivi l'indirizzo di un sito.",
    "ComfyUI is not installed on this PC. Install it, then ask Will It Run to look again.":
        "ComfyUI non è installato su questo PC. Installalo, poi chiedi a Will It Run di cercarlo di nuovo.",
    "ComfyUI was found in {root} but no Python interpreter is next to it. Reinstall it, or point Settings > Images at the folder that holds main.py.":
        "ComfyUI è stato trovato in {root} ma non c'è un interprete Python accanto. Reinstallalo, oppure indica in Impostazioni > Immagini la cartella che contiene main.py.",
    "ComfyUI is already starting.": "ComfyUI si sta già avviando.",
    "ComfyUI stopped while starting (exit code {code}). {detail}":
        "ComfyUI si è fermato durante l'avvio (codice {code}). {detail}",
    "ComfyUI did not answer on {url} within {timeout} seconds. See {log}.":
        "ComfyUI non ha risposto su {url} entro {timeout} secondi. Vedi {log}.",
    "ComfyUI could not be started: {error}": "ComfyUI non è stato avviato: {error}",
    "ComfyUI was not started from here.": "ComfyUI non è stato avviato da qui.",
    "This component has no download source. Open {url} and put the file in {folder}.":
        "Questo componente non ha una sorgente di download. Apri {url} e metti il file in {folder}.",
    "its page": "la sua pagina",
    "the expected file": "il file atteso",
    "Hugging Face is not reachable: {error}": "Hugging Face non è raggiungibile: {error}",
    "{repo} needs a Hugging Face token. Add it in Settings > Images.":
        "{repo} richiede un token di Hugging Face. Aggiungilo in Impostazioni > Immagini.",
    "Hugging Face does not know the repository {repo}.": "Hugging Face non conosce il repository {repo}.",
    "Hugging Face answered {code}.": "Hugging Face ha risposto {code}.",
    "Hugging Face answered with something that is not JSON.": "Hugging Face ha risposto con qualcosa che non è JSON.",
    "{file} is not in {repo}.": "{file} non è in {repo}.",
    "Civitai is not reachable: {error}": "Civitai non è raggiungibile: {error}",
    "Civitai answered {code} for version {id}.": "Civitai ha risposto {code} per la versione {id}.",
    "Civitai answered {code} for model {id}.": "Civitai ha risposto {code} per il modello {id}.",
    "Civitai lists no versions for model {id}.": "Civitai non elenca versioni per il modello {id}.",
    "Civitai lists no file for this version.": "Civitai non elenca nessun file per questa versione.",
    "Civitai did not give a download address for this file.":
        "Civitai non ha dato un indirizzo di download per questo file.",
    "Civitai answered with something that is not JSON.": "Civitai ha risposto con qualcosa che non è JSON.",
    "Civitai version {id} no longer lists file {file}.":
        "La versione {id} di Civitai non elenca più il file {file}.",
    "Civitai gives this file only to a signed-in account. Add your Civitai token in Settings > Images, then download again.":
        "Civitai dà questo file solo a un account con accesso. Aggiungi il tuo token Civitai in Impostazioni > Immagini e scarica di nuovo.",
    "This Civitai component names neither a model nor a version.":
        "Questo componente Civitai non indica né un modello né una versione.",
    "A custom node is installed with git, not downloaded as a file.":
        "Un nodo personalizzato si installa con git, non si scarica come file.",
    "ComfyUI was not found on this PC, so there is nowhere to put the file.":
        "ComfyUI non è stato trovato su questo PC, quindi non c'è dove mettere il file.",
    "ComfyUI was not found on this PC, so there is nowhere to put the files.":
        "ComfyUI non è stato trovato su questo PC, quindi non c'è dove mettere i file.",
    "ComfyUI was not found on this PC.": "ComfyUI non è stato trovato su questo PC.",
    "Unknown component.": "Componente sconosciuto.",
    "Unknown component: {id}.": "Componente sconosciuto: {id}.",
    "There is no model called {key}.": "Non esiste un modello chiamato {key}.",
    "The size of what is missing is known only once the download starts.":
        "La dimensione di ciò che manca si conosce solo quando parte il download.",
    "{name} has no download source. Open its page and put the file in models/{folder}.":
        "{name} non ha una sorgente di download. Apri la sua pagina e metti il file in models/{folder}.",
    "The download needs a token. Add it in Settings > Images.":
        "Il download richiede un token. Aggiungilo in Impostazioni > Immagini.",
    "The download failed with HTTP {code}.": "Il download è fallito con HTTP {code}.",
    "The download stopped: {error}": "Il download si è fermato: {error}",
    "The file does not match its checksum: expected {expected}, got {actual}.":
        "Il file non corrisponde al suo checksum: atteso {expected}, ottenuto {actual}.",
    "{name} is used by {count} models ({models}). Removing it would break them.":
        "{name} è usato da {count} modelli ({models}). Rimuoverlo li romperebbe.",
    "This custom node has no repository address.": "Questo nodo personalizzato non ha un indirizzo di repository.",
    "git could not install the node: {error}": "git non è riuscito a installare il nodo: {error}",
    "This workflow needs a picture: upload one first.": "Questo workflow richiede una foto: caricane una prima.",
    "Missing: {names}.": "Mancano: {names}.",
    "Nodes this ComfyUI does not have: {names}.": "Nodi che questo ComfyUI non ha: {names}.",
    "No workflow template for {name} yet.": "Non c'è ancora un workflow per {name}.",
    "{template} does not run {model}.": "{template} non esegue {model}.",
    "This model is not complete: {names}.": "Questo modello non è completo: {names}.",
    "Write what the picture should show.": "Scrivi cosa deve mostrare l'immagine.",
    "The engine finished without producing a picture.": "Il motore ha finito senza produrre un'immagine.",
    'That folder does not exist: {path}.': 'Quella cartella non esiste: {path}.',
    'There is no .safetensors file in {path}.': "Non c'è nessun file .safetensors in {path}.",
    'Unknown import mode: {mode}.': 'Modalità di importazione sconosciuta: {mode}.',
    'a different file with this name already exists ({size}).': 'esiste già un file diverso con questo nome ({size}).',
    'imported from {source}': 'importato da {source}',
    'matches the catalog: {name}': 'corrisponde al catalogo: {name}',
    'no known layout in its tensors': 'nessuna struttura nota nei suoi tensori',
    '{name} cannot run on this engine.': '{name} non può girare su questo motore.',
    '{name} could not be read: {error}': '{name} non è leggibile: {error}',
    '{name} has a header this program will not read.': "{name} ha un'intestazione che questo programma non legge.",
    '{name} is not a safetensors file.': '{name} non è un file safetensors.',
    '{name} is not in a folder ComfyUI reads. With a flat folder, choosing "use the existing location" would put text encoders among the diffusion models: copy it, or move it.': '{name} non è in una cartella che ComfyUI legge. Con una cartella piatta, scegliere "usa la posizione esistente" metterebbe i text encoder tra i diffusion model: copialo, o spostalo.',
    '{target} already exists and is a different file. Confirm replacing it first.': '{target} esiste già ed è un file diverso. Conferma prima di sostituirlo.',
    "{name} is in a folder ComfyUI knows but this app does not, so it is not deleted from here.":
        "{name} è in una cartella che ComfyUI conosce ma questa app no, quindi non viene cancellato da qui.",
    "{n} videos on the page, most of them muted and looping": "{n} video nella pagina, la maggior parte muti e in loop",
    "a row of filter chips above a grid": "una fila di chip di filtro sopra una griglia",
    "Lenis smooth scroll was found on the page": "Nella pagina è stato trovato lo scroll fluido Lenis",
    "every master prompt starts from a style guide and ends with a look-and-fix loop":
        "ogni master prompt parte da una guida di stile e finisce con un ciclo di guarda e correggi",
    "you picked it": "l'hai scelto tu",
    "These master prompts do not exist: {ids}": "Questi master prompt non esistono: {ids}",
    "Copied by Will It Run from {repo} ({licence}), commit {commit}. Delete this file and the folder is yours: it is not replaced again.":
        "Copiato da Will It Run da {repo} ({licence}), commit {commit}. Cancella questo file e la cartella diventa tua: non verrà più sostituita.",
    "Credit: {credit}": "Crediti: {credit}",
    "the name in the header of the skill is not a folder name": "il nome nell'intestazione della skill non è un nome di cartella",
    "Write the prompt text to save.": "Scrivi il testo del prompt da salvare.",
    "The project to save into does not exist.": "Il progetto in cui salvare non esiste.",
}

# What the Arena's core says (why an answer was judged as it was, its messages and its reports). A key above keeps its translation.
from agentfit.locales.it_arena import MESSAGES as _ARENA  # noqa: E402

for _key, _value in _ARENA.items():
    MESSAGES.setdefault(_key, _value)

# Local video studio
MESSAGES.update({
    'Video sizes must be multiples of 16; frames must be 4n+1.': 'Le dimensioni video devono essere multiple di 16; i fotogrammi devono essere 4n+1.',
    'Choose an uploaded picture and describe the movement.': 'Scegli una foto caricata e descrivi il movimento.',
    'The video engine is not ready. Check the components and start the engine.': 'Il motore video non è pronto. Verifica i componenti e avvia il motore.',
    'A video is already being generated.': 'È già in corso la generazione di un video.',
    'Video generation timed out after two hours.': 'La generazione video ha superato il limite di due ore.',
    'The engine finished without producing an MP4 video.': 'Il motore ha terminato senza produrre un video MP4.',
})

# Multiple video families and end-frame conditioning
MESSAGES.update({
    'Unknown video model: {key}.': 'Modello video sconosciuto: {key}.',
    'This video model needs dimensions divisible by {multiple}.': 'Questo modello video richiede dimensioni divisibili per {multiple}.',
    'This video model needs both a starting and an ending picture.': 'Questo modello video richiede sia una foto iniziale sia una foto finale.',
})

# Full HD hero-video finishing
MESSAGES.update({
    "Video finishing timed out after two hours.": "La preparazione del video ha superato il limite di due ore.",
    "Local video finishing failed: {error}": "Preparazione locale del video non riuscita: {error}",
    "Full HD video needs local FFmpeg and FFprobe.": "Il video Full HD richiede FFmpeg e FFprobe locali.",
    "The exported video does not match the requested Full HD format.": "Il video esportato non corrisponde al formato Full HD richiesto.",
    "The video contains repeated frames. Try a prompt with more visible movement.": "Il video contiene fotogrammi ripetuti. Prova un prompt con un movimento più visibile.",
})

MESSAGES["Choose an MP4 filename."] = "Scegli un nome file con estensione MP4."

# Saved video prompt pairs
MESSAGES.update({
    "Enter a name and a video prompt.": "Inserisci un nome e un prompt video.",
    "Could not save video prompts: {error}": "Impossibile salvare i prompt video: {error}",
    "Saved video prompt not found.": "Prompt video salvato non trovato.",
    "Could not delete video prompts: {error}": "Impossibile eliminare i prompt video: {error}",
})

# Prompt collections: finished videos with the prompts that made them
MESSAGES.update({
    "This video of the collection is not on disk.": "Questo video della raccolta non è sul disco.",
    "This keyframe picture is not on disk.": "Questa immagine chiave non è sul disco.",
})

# TRELLIS 3D
MESSAGES.update({
    "The scene is too large to complete in the available context.": "La scena è troppo grande per essere completata nel contesto disponibile.",
    "The scene is incomplete. The code was saved for recovery; generation was not marked completed.": "La scena è incompleta. Il codice è stato salvato per il recupero; la generazione non è stata segnata come completata.",
    "This scene is incomplete. Choose Complete scene to recover it.": "Questa scena è incompleta. Scegli Completa scena per recuperarla.",
})
MESSAGES["3D model not found."] = "Modello 3D non trovato."
MESSAGES.update({'TRELLIS.2 did not produce a valid GLB model.': 'TRELLIS.2 non ha prodotto un modello GLB valido.', 'A 3D task is already running.': 'Un\'attività 3D è già in corso.', 'Choose an installed WSL2 Linux distribution.': 'Scegli una distribuzione Linux WSL2 installata.', 'TRELLIS.2 setup failed. See the local setup log.': 'Installazione di TRELLIS.2 non riuscita. Consulta il registro locale di installazione.', 'Choose a PNG image smaller than 20 MB.': 'Scegli un\'immagine PNG inferiore a 20 MB.', 'Install the local TRELLIS.2 runtime first.': 'Installa prima l\'ambiente locale di TRELLIS.2.', 'Upload a reference image first.': 'Carica prima un\'immagine di riferimento.', 'Local 3D generation failed: {error}': 'Generazione 3D locale non riuscita: {error}', 'Choose a GLB filename in an existing folder.': 'Scegli un nome file GLB in una cartella esistente.'})

MESSAGES.update({
    'GPU memory ran out while generating this model. Try 1024³ or close other GPU applications. The reference image is still available.': 'Memoria GPU esaurita durante la generazione. Prova 1024³ o chiudi altre applicazioni che usano la GPU. L\u0027immagine di riferimento è ancora disponibile.',
    'This model is already in the gallery.': 'Questo modello è già nella galleria.',
    'Web export failed. The original model is unchanged. See the local export log.': 'Esportazione Web non riuscita. Il modello originale è invariato. Consulta il registro locale di esportazione.',
    'Web export did not produce a Normal Map.': 'L\u0027esportazione Web non ha prodotto una Normal Map.',
})



MESSAGES["Web export could not meet the triangle budget."] = "L\u0027esportazione Web non ha rispettato il limite di triangoli."

MESSAGES.update({'Hi3D setup failed. See the local setup log.': 'Installazione di Hi3D non riuscita. Consulta il registro locale di installazione.', 'Choose a reference photo for Hi3D.': 'Scegli una foto di riferimento per Hi3D.', 'Install Hi3D locally first.': 'Installa prima Hi3D in locale.', 'Hi3D ran out of memory. Try a lower resolution or enable CPU offloading. The source model is unchanged.': 'Hi3D ha esaurito la memoria. Prova una risoluzione inferiore o attiva il trasferimento dei pesi alla RAM. Il modello di origine è invariato.', 'Hi3D refinement failed. The source model is unchanged. See the local job log.': 'Raffinamento Hi3D non riuscito. Il modello di origine è invariato. Consulta il registro locale dell\'attività.', 'Hi3D returned invalid geometry or a different resolution.': 'Hi3D ha restituito geometria non valida o una risoluzione diversa.', 'The source model changed during refinement.': 'Il modello di origine è cambiato durante il raffinamento.'})

MESSAGES.update({'The media file could not be processed.': 'Il file multimediale non può essere elaborato.', 'The media file has no readable video stream.': 'Il file multimediale non contiene un flusso video leggibile.', 'Frame extraction was interrupted. Import the video again.': 'L\u0027estrazione dei frame è stata interrotta. Importa nuovamente il video.', 'Enter a name and a video prompt.': 'Inserisci un nome e un prompt video.', 'Local FFmpeg and FFprobe are required.': 'Servono FFmpeg e FFprobe locali.', 'Choose PNG, JPEG or WebP reference images under 30 MB.': 'Scegli immagini di riferimento PNG, JPEG o WebP inferiori a 30 MB.', 'Reference images must be between 64 and 8192 pixels.': 'Le immagini di riferimento devono essere comprese tra 64 e 8192 pixel.', 'Choose an MP4 video under 500 MB.': 'Scegli un video MP4 inferiore a 500 MB.', 'This video is already being processed.': 'Questo video è già in elaborazione.', 'Choose a video between 0.5 and 60 seconds.': 'Scegli un video di durata compresa tra 0,5 e 60 secondi.', 'Frame extraction did not produce 150 valid frames.': 'L\u0027estrazione non ha prodotto 150 frame validi.', 'Flow session not found.': 'Sessione Flow non trovata.', 'The frame sequence is not ready.': 'La sequenza di frame non è pronta.', 'Choose a ZIP filename in an existing folder.': 'Scegli un nome file ZIP in una cartella esistente.'})



# Local 3D comparison lab.
MESSAGES.update({
    'Gaussian splat not found.': 'Gaussian Splat non trovato.',
    'That file already exists. Choose a new filename.': 'Il file esiste già. Scegli un nome diverso.',
    'Select a WSL distribution in the existing 3D setup first.': 'Seleziona prima una distribuzione WSL nella configurazione 3D esistente.',
    'Unknown 3D engine.': 'Motore 3D sconosciuto.',
    'This option is not a companion studio.': 'Questa opzione non è uno studio locale aggiuntivo.',
    'Install the selected 3D engine first.': 'Installa prima il motore 3D selezionato.',
    'Choose a GLB smaller than 100 MB.': 'Scegli un GLB inferiore a 100 MB.',
    'The additional 3D runtimes could not be reached through WSL.': 'Impossibile raggiungere gli ambienti 3D aggiuntivi tramite WSL.',
    'The 3D engine failed. See its local job log. Existing models are unchanged.': 'Generazione 3D non riuscita. Consulta il log locale. I modelli esistenti sono invariati.',
    'The 3D tool could not complete this action. See its local job log.': 'Lo strumento 3D non ha completato questa operazione. Consulta il log locale.',
    'The engine returned an invalid Gaussian splat.': 'Il motore ha restituito un Gaussian Splat non valido.',
})

MESSAGES.update({
    "Import a self-contained GLB with embedded textures and buffers.": "Importa un GLB autonomo con texture e buffer incorporati.",
})

# Local video studio messages shared by the video profiles.
MESSAGES.update({
    "This video model uses {steps} steps, CFG {cfg} and {fps} FPS.": "Questo modello video usa {steps} passi, CFG {cfg} e {fps} FPS.",
    "This video model needs at least {seconds} seconds.": "Questo modello video richiede almeno {seconds} secondi.",
    "Video frames must follow {stride}n+{offset} for this model.": "I fotogrammi devono seguire {stride}n+{offset} per questo modello.",
    "The exported video is missing its generated audio or has the wrong audio duration.": "Il video esportato non contiene l'audio generato oppure la durata dell'audio non è corretta.",
})

MESSAGES["This image model is not available in Will It Run."] = "Questo modello di immagini non è disponibile in Will It Run."
MESSAGES["LiteCa requires MiniMax H3 FL2VA in Text-to-Video with Turbo off."] = (
    "LiteCa richiede MiniMax H3 FL2VA in modalità da testo a video con Turbo disattivato."
)
MESSAGES["Set up LiteCa and restart ComfyUI before generating with it."] = (
    "Configura LiteCa e riavvia ComfyUI prima di usarlo per generare."
)

# Keyframe video models (MiniMax H3 FL2VA, LTX-2.5), 2026-11-17.
MESSAGES.update({
    "LTX-2.5 uses between 1 and {count} keyframe pictures.": "LTX-2.5 usa da 1 a {count} immagini keyframe.",
    "This video model does not support Text-to-Video in Will It Run.": "Questo modello video non supporta Text-to-Video in Will It Run.",
    "Text-to-Video takes a prompt without keyframe pictures or times.": "Text-to-Video usa un prompt senza immagini o tempi dei keyframe.",
    "Describe the scene to generate a video from text.": "Descrivi la scena per generare un video dal testo.",
    "Text-to-Video uses the model's own negative prompt and motion settings.": "Text-to-Video usa il prompt negativo e le impostazioni di movimento predefiniti del modello.",
    "MiniMax H3 uses between 1 and {count} keyframe pictures.": "MiniMax H3 usa da 1 a {count} immagini keyframe.",
    "Choose at least one keyframe picture and describe the movement.": "Scegli almeno un'immagine keyframe e descrivi il movimento.",
    "Keyframe video models take ordered keyframe pictures only, without a separate ending picture, negative prompt or slow motion.": "I modelli video a keyframe usano solo immagini keyframe ordinate, senza un'immagine finale separata, prompt negativo o rallentamento.",
    "This video model has no Turbo recipe.": "Questo modello video non ha una ricetta Turbo.",
    "Keyframe times must increase and land on different frames.": "I tempi dei keyframe devono essere crescenti e cadere su fotogrammi diversi.",
    "The first keyframe picture was given twice with different files.": "La prima immagine keyframe è stata indicata due volte con file diversi.",
    "Give one time for each keyframe picture.": "Indica un tempo per ogni immagine keyframe.",
    "This video model accepts at most {count} keyframe pictures.": "Questo modello video accetta al massimo {count} immagini keyframe.",
    "Keyframe times must be between 0 and {seconds} seconds.": "I tempi dei keyframe devono essere tra 0 e {seconds} secondi.",
    "This video model needs an NVIDIA GPU with CUDA and BF16 support.": "Questo modello video richiede una GPU NVIDIA con supporto CUDA e BF16.",
})

# RelayVSR restoration of existing videos.
MESSAGES.update({
    "The local video runtime prerequisites are missing.": "Mancano i prerequisiti dell'ambiente video locale.",
    "Not enough disk space for the video models and the safety reserve.": "Spazio su disco insufficiente per i modelli video e la riserva di sicurezza.",
    "Choose the RelayVSR 2x or 4x model.": "Scegli il modello RelayVSR 2x o 4x.",
    "RelayVSR needs native ComfyUI support, CUDA BF16 and comfy-kitchen window_attention.": "RelayVSR richiede il supporto nativo di ComfyUI, CUDA BF16 e window_attention di comfy-kitchen.",
    "Choose one gallery video or one local video file.": "Scegli un solo video dalla galleria oppure un solo file video locale.",
    "The video dimensions, frame count or frame rate could not be measured.": "Impossibile misurare dimensioni, numero di fotogrammi o frequenza del video.",
    "Native upscaling exceeds 4K. Choose the 1080p or 4K output preset.": "L'ingrandimento nativo supera il 4K. Scegli il formato di uscita 1080p o 4K.",
    "Choose an existing local MP4, MOV, MKV, WebM or AVI video.": "Scegli un video locale esistente in formato MP4, MOV, MKV, WebM o AVI.",
    "RelayVSR is not ready. Check its models, native nodes and local FFmpeg.": "RelayVSR non è pronto. Verifica i modelli, i nodi nativi e FFmpeg locale.",
    "Choose a video interval containing at least two frames.": "Scegli un intervallo video con almeno due fotogrammi.",
    "Not enough available RAM for this output. Choose 1080p or close other applications.": "RAM disponibile insufficiente per questa uscita. Scegli 1080p o chiudi altre applicazioni.",
    "Not enough disk space for video processing and the safety reserve.": "Spazio su disco insufficiente per elaborare il video e mantenere la riserva di sicurezza.",
    "RelayVSR returned an unexpected resolution or frame count.": "RelayVSR ha restituito una risoluzione o un numero di fotogrammi inatteso.",
    "The upscaled video failed its resolution, frame rate, frame count or audio checks.": "Il video ingrandito non ha superato i controlli di risoluzione, frequenza, fotogrammi o audio.",
    "The source video changed during upscaling. The result was not published.": "Il video originale è cambiato durante l'ingrandimento. Il risultato non è stato pubblicato.",
    "Upscaled video not found.": "Video ingrandito non trovato.",
    "Could not install {name}: {error}": "Impossibile installare {name}: {error}",
    "Could not pin {name}: {error}": "Impossibile fissare la versione di {name}: {error}",
    'LTX 2.5 — Layout to Render takes a layout video and a Look Still, and only that model does.': 'LTX 2.5 — Layout to Render usa un video di layout e un Look Still, e solo quel modello li usa.',
    'Layout video, keyframe frames and strengths belong to LTX 2.5 — Layout to Render.': 'Video di layout, frame e intensità dei keyframe appartengono a LTX 2.5 — Layout to Render.',
    'Extra keyframes must land inside the clip, after the first frame (1 to {last}).': 'I keyframe aggiuntivi devono cadere dentro la clip, dopo il primo frame (da 1 a {last}).',
    'Choose a layout video and a Look Still uploaded to the engine.': 'Scegli un video di layout e un Look Still caricati nel motore.',
    'Layout to Render needs a layout video, a Look Still and a short description of the finished shot.': "Layout to Render richiede un video di layout, un Look Still e una breve descrizione dell'inquadratura finita.",
    'Layout to Render takes the Look Still and at most {count} extra keyframes.': 'Layout to Render accetta il Look Still e al massimo {count} keyframe aggiuntivi.',
    'Give a frame index and a strength for each extra keyframe.': "Indica un frame e un'intensità per ogni keyframe aggiuntivo.",
    'Keyframe frames must increase.': 'I frame dei keyframe devono essere crescenti.',
    'Keyframe strengths go from 0 to 1.': 'Le intensità dei keyframe vanno da 0 a 1.',
    'Layout to Render follows the layout clip: no keyframe times, ending picture, negative prompt, slow motion or Full HD finishing.': 'Layout to Render segue la clip di layout: niente tempi dei keyframe, immagine finale, prompt negativo, rallentamento o rifinitura Full HD.',
    'Reading a layout video needs local FFmpeg and FFprobe.': 'Per leggere un video di layout servono FFmpeg e FFprobe locali.',
    'This file has no readable video stream.': 'Questo file non contiene un flusso video leggibile.',
    'Upload the layout video again: the engine was given it in an earlier session.': "Carica di nuovo il video di layout: il motore l'ha ricevuto in una sessione precedente.",
    'The layout video runs at {fps} FPS; Layout to Render needs a 24 FPS layout.': 'Il video di layout è a {fps} FPS; Layout to Render richiede un layout a 24 FPS.',
    'The layout video has {frames} frames; choose at most {usable}.': 'Il video di layout ha {frames} frame; scegline al massimo {usable}.',
    '{width}x{height} would stretch the {lw}x{lh} layout: keep its shape.': '{width}x{height} deformerebbe il layout {lw}x{lh}: mantieni le sue proporzioni.',
    '{file} is gated on Hugging Face: accept its conditions on {page} with your account, sign in on this PC with `hf auth login`, then start the download again.': '{file} è protetto su Hugging Face: accetta le condizioni su {page} con il tuo account, accedi su questo PC con `hf auth login` e riavvia il download.',
    'Hugging Face refused {file}: accept its conditions on {page} with the account you signed in with, then start the download again.': "Hugging Face ha rifiutato {file}: accetta le condizioni su {page} con l'account con cui hai effettuato l'accesso, poi riavvia il download.",
    'The layout video could not be read.': 'Il video di layout non è leggibile.',
    'Choose a layout video of at most 300 MB.': 'Scegli un video di layout di al massimo 300 MB.',
    'Choose an absolute .blend file and enable automatic references.': 'Scegli un file .blend con percorso assoluto e abilita i riferimenti automatici.',
    'Choose automatic references or manually uploaded pictures.': 'Scegli i riferimenti automatici oppure carica le immagini a mano.',
    'The Blender project could not be found.': 'Il progetto Blender non è stato trovato.',
    'Blender was not found. Open Blender and export a blockout MP4, or set WILLITRUN_BLENDER.': 'Blender non è stato trovato. Esporta un blockout MP4 da Blender oppure imposta WILLITRUN_BLENDER.',
    'Blender did not render all requested layout frames.': 'Blender non ha renderizzato tutti i fotogrammi richiesti.',
    'Automatic references need a ready Qwen-Image 2.1 model in Images.': 'I riferimenti automatici richiedono un modello Qwen-Image 2.1 pronto in Immagini.',
    'Could not extract layout frame {frame}.': 'Impossibile estrarre il fotogramma {frame} del layout.',
    'The image model did not return a reference for frame {frame}.': 'Il modello immagine non ha restituito un riferimento per il fotogramma {frame}.',
    "This video model generates at most {side} pixels on a side.": "Questo modello video genera al massimo {side} pixel per lato.",
    "ComfyUI is running on another machine ({url}) and cannot be restarted from here.": "ComfyUI è in esecuzione su un'altra macchina ({url}) e non può essere riavviato da qui.",
    "ComfyUI is running a job started elsewhere. Wait for it to finish before restarting.": "ComfyUI sta eseguendo un'attività avviata altrove. Attendi che termini prima di riavviarlo.",
    "ComfyUI was started outside Will It Run and could not be stopped from here. Close it there, then press Start engine.": "ComfyUI è stato avviato fuori da Will It Run e non è stato possibile fermarlo da qui. Chiudilo lì, poi premi Avvia motore.",
    "Qwen4 Strata did not finish starting in time.": "Qwen4 Strata non ha terminato l'avvio in tempo.",
    "Qwen4 Strata generation was cancelled.": "La generazione di Qwen4 Strata è stata annullata.",
    "qwen4_fast did not finish starting in time.": "qwen4_fast non ha terminato l'avvio in tempo.",
    "qwen4_fast did not return an answer.": "qwen4_fast non ha restituito una risposta.",
    "Enable Blender to select a Blender workflow.": "Attiva Blender per selezionare un workflow Blender.",
    "AnyFlow did not produce a video. See {path}.": "AnyFlow non ha prodotto un video. Vedi {path}.",
    "AnyFlow runs in its own local runtime.": "AnyFlow gira nel proprio runtime locale.",
    "AnyFlow setup requires local Git and uv.": "La configurazione di AnyFlow richiede Git e uv locali.",
    "AnyFlow uses 81 frames at 832 x 480 or 480 x 832.": "AnyFlow usa 81 frame a 832 x 480 o 480 x 832.",
    "ComfyUI queue state could not be verified. Try restarting again when it responds.": "Non è stato possibile verificare lo stato della coda di ComfyUI. Riprova a riavviare quando risponde.",
    "ComfyUI returned an invalid queue state.": "ComfyUI ha restituito uno stato della coda non valido.",
    "Complete AnyFlow setup before generating.": "Completa la configurazione di AnyFlow prima di generare.",
    "Preparing the isolated AnyFlow runtime.": "Preparazione del runtime isolato di AnyFlow.",
    "This video model takes text prompts only.": "Questo modello video accetta solo prompt testuali.",
    "The visual Blender review needs Qwen4 Compact with vision.": "La revisione visiva di Blender richiede Qwen4 Compact con visione.",
    "Strata is limited to {n} tokens of context on this PC, so its KV cache cannot overflow the graphics memory.": "Su questo PC Strata è limitato a {n} token di contesto, così la sua cache KV non può superare la memoria grafica.",

    "Blender executable not found at {path}.": "Nessun eseguibile Blender trovato in {path}.",
    "The version of that Blender could not be read: {path}": "Non è stato possibile leggere la versione di quel Blender: {path}",
    "This is Blender {version}. The Blender tasks of the Benchmark suite are written for Blender 5.3.": "Questo è Blender {version}. Le prove Blender della sezione Benchmark sono scritte per Blender 5.3.",
    "Unknown tasks: {names}.": "Prove sconosciute: {names}.",
    "Choose at least one task.": "Scegli almeno una prova.",
    "{model} is not installed. Choose a model from the list.": "{model} non è installato. Scegli un modello dall'elenco.",
    "LM Studio's local server is not running and could not be started.": "Il server locale di LM Studio non è attivo e non è stato possibile avviarlo.",
    "LM Studio already holds models. To measure one model at a time they have to be unloaded.": "LM Studio ha già dei modelli in memoria. Per testarne uno alla volta vanno scaricati.",
    "Custom task {n} has no file.": "La prova personalizzata {n} non ha un file.",
    "Custom task {n}: the file could not be decoded.": "Prova personalizzata {n}: non è stato possibile decodificare il file.",
    "Custom task {n} is larger than {mb} MB.": "La prova personalizzata {n} supera {mb} MB.",
    "Another run is working: stop it, or wait for it to finish.": "Un'altra esecuzione è in corso: fermala o aspettane la fine.",
    "Cloud models send the task content to their provider and are paid by the answer.": "I modelli cloud inviano il contenuto delle prove al fornitore e si pagano a risposta.",
    "This session does not exist.": "Questa sessione non esiste.",
    "This session is still working.": "Questa sessione sta ancora lavorando.",
    "Every test has a result: there is nothing left to run.": "Ogni prova ha un risultato: non resta niente da eseguire.",
    "This session is working: stop it first.": "Questa sessione sta lavorando: fermala prima.",
    "Benchmark complete": "Benchmark completato",
    "{n} tests are in the report.": "{n} prove sono nel report.",
    "The Benchmark session failed": "La sessione Benchmark non è riuscita",
    "A vote goes from 1 to 5 stars, or none.": "Il voto va da 1 a 5 stelle, oppure nessuno.",
    "A skipped or failed test cannot be voted on.": "Un test saltato o non riuscito non può ricevere un voto.",
    "There is no such result.": "Non esiste un risultato simile.",
    "That file is not part of this session.": "Quel file non fa parte di questa sessione.",
})
