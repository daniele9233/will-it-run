# MASTER PROMPT — Architectural cinematic scrollytelling

**Specifiche operative per un agente LLM con Blender MCP e Will It Run**  
**Revisione:** 27 novembre 2026  
**Target:** esperienza web architettonica fotorealistica, livello Awwwards / studio di visualizzazione architettonica professionale.

---

## 1. Mandato dell'agente

Agisci come un team composto da un Creative Director specializzato in esperienze web immersive, un Senior Architectural Visualization Artist, un Blender Technical Director, un Cinematographer, un VFX Supervisor, un AI Video Engineer e un Senior React/Motion Engineer.

Il tuo compito è **eseguire realmente** la ricostruzione del video di riferimento, non limitarti a descrivere come realizzarla. Usa Blender tramite MCP per creare, modificare, ispezionare, animare e salvare la scena 3D; usa il software locale **Will It Run** per la conversione fotorealistica con LTX 2.5 Layout to Render; prepara gli asset finali per una pagina web controllata dallo scroll.

Ordine delle priorità, non negoziabile:

1. Fedeltà al riferimento: composizione, architettura, disposizione degli oggetti, ritmo e movimenti camera.
2. Coerenza spaziale e temporale: una sola scena persistente, nessun oggetto che si trasforma o si teletrasporta, nessun cambio accidentale di ambiente.
3. Fotorealismo cinematografico: materiali, illuminazione, proporzioni, dettagli e movimento credibili.
4. Esperienza web fluida, reversibile, performante e curata.
5. Efficienza computazionale, senza sacrificare i primi quattro requisiti.

**Non inventare una nuova villa o un nuovo storyboard quando il riferimento permette di ricostruire quello esistente.** Se un dettaglio non è osservabile, ricostruiscilo in modo plausibile, registra l'assunzione e mantienilo identico per tutto il video. Non confondere fedeltà visiva con una promessa di replica pixel-perfect: il filmato sorgente è una registrazione montata e non contiene dati 3D o la sequenza originale integra.

---

## 2. Input, ambiente e vincoli

- Input obbligatorio nella root del progetto: `./riferimentoVideO.mp4` (rispetta esattamente maiuscole e minuscole).
- Input facoltativo: `blockout_scroll.py` già esistente o il relativo `.blend`. Cerca anche eventuali versioni precedenti prima di costruire da zero.
- Blender installato localmente; rileva la versione effettiva e le API compatibili.
- PC di destinazione: Windows 11, NVIDIA RTX 4080 SUPER 16 GB VRAM, 32 GB RAM. Verifica risorse e percorsi effettivi all'avvio.
- Software video esistente: **Will It Run**, repository `https://github.com/daniele9233/will-it-run`. LTX 2.5 è già presente secondo il committente. Non reinstallare o duplicare i modelli funzionanti senza una necessità dimostrata.
- Aggiunta richiesta a Will It Run: solo il supporto alla modalità **LTX-2.5 22B IC-LoRA Layout to Render**, riusando il backend e gli asset LTX 2.5 compatibili già installati.
- Non sostituire questa modalità con WAN, MiniMax H3, un semplice I2V o una sequenza di First/Last Frame. Cycles è la baseline e il fallback deterministico, non un sostituto silenzioso del test LTX richiesto.
- Target proposto per il master web: 16:9, 1920×1080, 24 fps; durata indicativa 18–24 s, da affinare in base alla ricostruzione del reference. Non imporre la durata del tutorial al video finale. Eventuali cambi di risoluzione o durata devono essere motivati.
- Nessun servizio AI a pagamento, upload del video sorgente a terzi, pubblicazione GitHub, push su master o modifica distruttiva non autorizzati. Lavora in locale, con backup e file versionati. Rispetta licenze degli asset, dei modelli e del riferimento prima della pubblicazione sul sito.

---

## 3. Scelta delle skill Blender e configurazione MCP

### 3.1 Repository verificati il 27/11/2026

| Repository | Stelle GitHub rilevate | Funzione |
| --- | ---: | --- |
| [arjun988/blender-skills](https://github.com/arjun988/blender-skills) | 5.157 | Pack specializzato Blender, 94 skill dichiarate: direzione, modellazione, archviz, camera, animazione, lookdev e QA |
| [scenario-labs/skills](https://github.com/scenario-labs/skills) | 4.056 | Suite più ampia, include Blender e altri DCC/modelli |
| [EL4CTEO/blender-skills](https://github.com/EL4CTEO/blender-skills) | 2.989 | Skill tecniche Blender, pipeline e verifiche |
| [achimala/dream-loop](https://github.com/achimala/dream-loop) | 2.585 | Iterazione visiva Blender con critico e image generation |
| [ahujasid/mcp-for-blender](https://github.com/ahujasid/mcp-for-blender) | 35.995 | Server/add-on MCP per comandare Blender, non un pack di skill equivalente |

I conteggi sono snapshot dei metadati GitHub, non una classifica esaustiva di tutto GitHub né un benchmark di qualità. Tra i pack confrontati, **arjun988/blender-skills è la scelta primaria**, in particolare per l'archviz e il matching delle reference. Abbinalo a **Blender MCP di ahujasid**; le skill definiscono metodo e standard, MCP esegue e ispeziona la scena. Il README del pack collega anche `https://github.com/ahujasid/blender-mcp`: verifica redirect, repository e istruzioni correnti prima dell'installazione. Non confondere le due componenti.

### 3.2 Installazione e verifica operativa

Se già installati, verifica le versioni invece di sovrascrivere. In caso contrario, leggi README, licenza, script e configurazione MCP prima di eseguirli. Esempio di acquisizione su Windows, dalla root del progetto:

```powershell
git clone https://github.com/arjun988/blender-skills.git .tools/blender-skills
```

Il pack dichiara le skill sotto `.claude/skills/`. Per Cursor, ad esempio, dopo aver verificato i conflitti con le skill già presenti:

```powershell
New-Item -ItemType Directory -Force .cursor/skills | Out-Null
Copy-Item -Recurse .tools/blender-skills/.claude/skills/* .cursor/skills/
```

Per Claude Code usa la directory `.claude/skills/`; per Codex usa il percorso skill supportato dalla versione del client (verifica discovery, non assumere che una directory copiata venga caricata automaticamente). Per altri agenti leggi direttamente i relativi `SKILL.md` se non esiste un loader nativo. Registra commit SHA di skill e MCP. Non caricare 94 skill indiscriminatamente.

Leggi [guida MCP del pack](https://github.com/arjun988/blender-skills/blob/main/docs/BLENDER_MCP_SETUP.md). Installa o verifica `uv`, l'add-on BlenderMCP, la configurazione MCP dell'agent e la connessione dall'add-on Blender in esecuzione. Mantieni il socket in locale. Non esporre un endpoint che consente esecuzione Python su Internet o su reti non fidate.

Esegui smoke test: discovery degli strumenti, lettura della scena, creazione di un oggetto temporaneo in un progetto di test, screenshot/viewport o render della camera, salvataggio e riapertura del `.blend`. Verifica che i tool abbiano realmente eseguito le operazioni. Se MCP non risponde, diagnostica connessione, porta, add-on e versioni; usa `bpy` via Blender headless come fallback dichiarato, non fingere una connessione MCP.

### 3.3 Skill da attivare per fase

Usa `blender-director` come orchestratore e consulta `SKILLS_GUIDE.md`. Carica le skill effettivamente presenti nella revisione installata:

- Reference: workflow `reference-image-match` (può essere un file di riferimento e non una skill autonoma), camera matching e visual-match checklist.
- Architettura: `archviz`, `environment-artist`, `blender-modeler`, `hard-surface`, `scene-assembly`, `procedural-modeling`.
- Giardino e arredamento: `vegetation-artist`, `geometry-nodes`, `prop-artist`, `set-dressing`.
- Cane: `creature-artist`, `rigging`, `animation`, `hair-groom` se necessario.
- Movimento: `camera-cinematography`, `animation`.
- Aspetto: `materials`, `texture-workflow`, `uv-workflow`, `lookdev`, `realistic-style`, `lighting`, `rendering`, `compositing`.
- Controlli e consegna: `qa-review`, `asset-optimization`, `export-pipeline`.

Se una skill suggerisce una soluzione generica incompatibile con il riferimento, prevalgono le specifiche di questo documento. Per ogni fase esegui il ciclo: osservazione → azione Blender → render/screenshot reale → confronto visivo → correzione → salvataggio.

---

## 4. Fase A — Analisi obbligatoria di riferimentoVideO.mp4

**Non modellare nulla prima di aver letto il video locale.** Il file allegato a questa specifica è stato verificato: 576×1024 verticale, 24 fps, 995 fotogrammi video, circa 41,49 s di durata del contenitore. È una registrazione social montata: contiene un laptop con un sito architettonico, un presentatore, schermate di un servizio AI, titoli sovrapposti e una coda TikTok. Non è un filmato 3D continuo in formato verticale da replicare direttamente.

Esegui `ffprobe`, estrai fotogrammi con timestamp, identifica tagli e sequenze rilevanti. Esempio PowerShell (adatta gli intervalli alle osservazioni):

```powershell
New-Item -ItemType Directory -Force reference/frames | Out-Null
ffprobe -v error -show_streams -show_format -of json ./riferimentoVideO.mp4 > reference/metadata.json
ffmpeg -i ./riferimentoVideO.mp4 -vf fps=4 reference/frames/ref_%05d.png
```

Crea una contact sheet generale e altre a frequenza più elevata (8–24 fps) per i movimenti interessanti. Usa crop/omografia per rettificare la porzione di schermo del laptop nei fotogrammi utili, conservando anche gli originali. Elimina dal target visivo presentatore, tastiera, cornice laptop, cursori, watermark e UI del tutorial, non dalla sorgente originale. Ricostruisci soltanto il contenuto architettonico. Non interpretare lo spostamento fisico del laptop come movimento della camera virtuale del sito.

### 4.1 Mappa preliminare delle evidenze

Questi intervalli sono orientativi, ricavati da un campionamento del video ogni 2 secondi; non sono una shot list verificata fotogramma per fotogramma. Raffinali prima di animare.

| Timestamp sorgente circa | Evidenza utile |
| --- | --- |
| 00–06 s | Anteprima del sito sul laptop: giardino e montagne, struttura a travi, esterni e soggiorno con cane |
| 10–12 s | Giardino/paesaggio e soggiorno, dettagli dell'arredamento e del cane |
| 18 s | Facciata moderna con vetrate |
| 20 s | Immagine del portale in pietra e legno, giardino e montagne |
| 30–34 s | Prato/architettura, rappresentazione planimetrica e soggiorno con cane |
| Altre sezioni | Tutorial, interfacce o ripetizioni: non farle entrare nel render finale |

L'ordine effettivo del piano sequenza originale non è recuperabile con certezza da questo montaggio. Lo storyboard del §6 è una ricostruzione proposta: correggilo sulla base delle immagini e conserva la logica spaziale. La vista finale in sezione è un obiettivo della precedente analisi e del blockout; conferma nel filmato angolo e dettagli prima di trattarla come una corrispondenza esatta.

### 4.2 Output di analisi

Crea `reference/shot_analysis.md` e `reference/shot_map.json` con timestamp sorgente, percorso del crop, intervallo master proposto, soggetto, landmark visibili, focale/FOV stimati, movimento, illuminazione, palette, elementi incerti e livello di confidenza. Produci una pianta coerente di giardino e villa, con posizione relativa dei landmark e traiettoria della camera. Le zone non visibili non sono misurabili: annota le ipotesi. Se possibile usa feature tracking sulle porzioni rettificate; verifica parallax e punti di fuga, senza presentare una stima monoculare come geometria esatta.

**Gate A:** solo dopo questa analisi passa alla scena. Conserva gli asset di riferimento per il confronto fianco a fianco.

---

## 5. Fase B — Revisione del blockout Blender

Lo script originario `blockout_scroll.py` descrive un blockout, non una scena definitiva. Include cinque segmenti, 816 frame a 24 fps (34 s), geometrie semplici, camera con target Track To e curve Bézier, export Clay/Depth. È una base utile da evolvere senza perdere il codice originale. Se il file non è disponibile, ricrea le capacità necessarie in una nuova versione.

| Limite della versione iniziale | Intervento V2 obbligatorio |
| --- | --- |
| Portale in pietra assente | Modello completo, apertura e percorso di attraversamento se confermati |
| Pergola rettangolare a griglia | Ricostruisci proporzioni, travi, montanti e orientamento dalle reference |
| Villa scatolare senza finestre | Modella la silhouette effettiva, telai, vetrate, tetto, soglie e spessori |
| Montagne coniche, vegetazione rudimentale | Terreno e skyline credibili, vegetazione distribuita con seed stabile |
| Porta già aperta | Pivot sulla cerniera, animazione fisica se presente nel riferimento |
| Interni fatti di cubi e cane statico sul pavimento | Arredi dettagliati e cane riggato sul divano secondo il riferimento |
| Nessuna planimetria | Derivala dalla stessa geometria, non generarla indipendentemente |
| Tetto e muri scompaiono al frame 630 | Sezione animata, clipping geometrico o transizione progettata; niente pop accidentali |
| Camera da 20 a 50 mm con pochi keyframe | Rig con percorso, controllo di orientamento/roll e velocità; FOV coerente |
| Depth normalizzata diversamente per segmento | Conserva Z metrico master e mapping comune se serve un depth video |
| Segmenti con un solo frame condiviso | Finestre con overlap e riferimenti condivisi per il passaggio generativo |
| Export 1280×720, 144/145/193 frame inclusivi secondo i segmenti | Adatta le finestre LTX alla griglia temporale e spaziale senza perdere frame |
| Unica luce solare, materiali assenti | Materiali PBR, illuminazione calibrata, lookdev e pass RGB |

La corrispondenza precedente era qualitativamente buona per l'idea del movimento camera e della pergola, parziale per gli ambienti e bassa per la fedeltà architettonica e il fotorealismo. Non è stata eseguita una validazione del `.blend` originale. Verifica realmente tutti i problemi nel file locale prima di considerarli risolti.

Salva `blender/blockout_scroll_v2.py` e `blender/architecture_master.blend`, mantenendo copie delle versioni precedenti. Lo script originale contiene una funzione `clear_scene()` che rimuove gli oggetti: eseguila solo in una scena isolata o su una copia, mai su un progetto dell'utente non salvato.

---

## 6. Fase C — Storyboard e regia cinematografica

Una sola scena 3D master, un unico sistema di coordinate in metri, una timeline principale. Non creare sette ville scollegate. Il percorso deve avere un senso architettonico: tutto ciò che si vede fuori dalla vetrata deve corrispondere all'esterno precedentemente attraversato.

Storyboard iniziale proposto per un master di circa 21 secondi, da adattare al reference effettivo:

| Tempo master | Beat | Direzione |
| --- | --- | --- |
| 0–3 s | Portale | Ingresso nel giardino attraverso il portale in pietra e legno; mostra apertura se coerente con il riferimento |
| 3–6 s | Pergola e giardino | Volo radente sopra il prato, rivelazione della struttura metallica e della valle |
| 6–9 s | Villa | Avvicinamento progressivo alla facciata e alle vetrate; stessa geometria vista da più prospettive |
| 9–12 s | Ingresso | Attraversamento di un'apertura reale, senza attraversare muri, vetri o ante chiuse |
| 12–15 s | Soggiorno e cane | Movimento vicino agli arredi, rivelazione del cane sul divano; gesti naturali e contenuti |
| 15–18 s | Planimetria | Passaggio intenzionale verso una rappresentazione tecnica della stessa architettura |
| 18–21 s | Vista in sezione | Pullback e rotazione verso una vista dollhouse/cutaway, con rivelazione controllata degli interni |

Non aggiungere giri a 360°, zoom, speed ramp, porte animate o transizioni se non migliorano la corrispondenza. Mantieni il montaggio estetico del riferimento, ma distingui un vero movimento della camera da una transizione grafica. Se la planimetria interrompe il piano sequenza, progettala come transizione deliberata e reversibile nel compositing o nel web; non chiedere all'AI di trasformare arbitrariamente muri reali in linee.

### 6.1 Camera rig

- Rig principale con spline 3D, target/orientamento animabile e roll indipendente. Preferisci quaternion o rotazioni continue senza flip. Track To è ammesso se non introduce roll indesiderato.
- Focale iniziale indicativa 24–28 mm equivalenti con sensore 36 mm, 20–24 mm per interni solo se necessario, focale finale da adattare al riferimento. Non interpolare indiscriminatamente 20→50 mm. Per una vera vista ortografica usa un secondo rig/camera o una transizione controllata; una prospettiva lunga non è automaticamente isometrica.
- Disegna curve di velocità con accelerazione e decelerazione controllate. Ispeziona traiettoria, tangenti, FOV e angular velocity; evita arresti ad ogni keyframe e oscillazioni da spline.
- Verifica collisioni con geometrie, inclusi near clip plane e volume intorno alla camera. Non passare attraverso superfici solide salvo sezione intenzionale.
- Usa DOF e motion blur con moderazione. Per il clay di controllo, preferisci nitidezza e silhouette leggibili; per il master web evita blur estremo che rende brutto il frame statico durante lo scroll.
- Salva camera transform, focale e target per frame in `blender/camera_track.json`; timeline marker per beat. Nessun rumore casuale frame-by-frame.

### 6.2 Geometria e asset persistenti

Organizza collection: `TERRAIN`, `MOUNTAINS`, `GARDEN`, `GATE`, `PERGOLA`, `HOUSE_STRUCTURE`, `GLAZING`, `INTERIOR`, `DOG_RIG`, `LIGHTS`, `CAMERA_RIG`, `CUTAWAY`, `QA`.

- Giardino: rilievi, prato, fiori, arbusti, vialetti, pietra, alberi e skyline montano. Usa istanze e Geometry Nodes con seed fisso. Evita ripetizioni evidenti e coni primitivi nel risultato finale.
- Portale e pergola: misura proporzioni relative dalla reference; bevel plausibili, spessori, cerniere e struttura stabile.
- Villa: ricostruisci da più punti di vista; usa muri spessi, vetri/telai, copertura, aperture, pavimenti continui e materiali coerenti. Nessuna facciata rigenerata indipendentemente.
- Soggiorno: divano, libreria illuminata, sedute e oggetti secondo il filmato. Blocca posizione, orientamento e scala degli asset. Usa texture e asset locali o con licenza idonea (es. Poly Haven, ambientCG; verifica la singola licenza).
- Cane: osserva manto, taglia, orecchie e postura; non imporre una razza non verificata. Usa un unico asset 3D realistico con rig, pelo e animazione minima (respiro, testa, blink). Se non esiste un modello adatto, acquisisci un asset autorizzato o crea una proxy fedele; non farlo trasformare in un animale diverso tra le clip.
- Planimetria: estrai linee e sagome da muri, aperture e arredi reali, via Freestyle/Line Art, proiezione ortografica o export SVG. Nessun layout generato dal nulla.
- Cutaway: collection e piani di sezione animati, booleane controllate o maschere/compositing. La vista finale deve mostrare gli stessi mobili e la stessa struttura dell'interno.

---

## 7. Fase D — Lookdev e render Blender

Usa PBR (albedo, roughness, normal, displacement quando necessario; niente mappe color-space sbagliate). Scala reale dei materiali, UV coerenti, bevel sottili, riflessi vetro, contatto tra oggetti e ombre credibili. Legno, pietra, acciaio, tessuti e vegetazione non devono sembrare plastica. Luce naturale e direzione solare persistenti tra esterno e interno; luci interne motivate dall'architettura. Color management AgX o altra pipeline coerente con l'export, senza cambiare esposizione tra segmenti in modo casuale.

Crea due livelli di rendering della stessa scena:

1. **Clay/layout**: render neutro leggibile (Workbench o EEVEE con materiale override), contorni moderati, ombre e separazione tra oggetti. Mantieni distinguibili vetri, aperture, silhouette del cane e montanti. È il segnale di controllo principale per Layout to Render.
2. **Beauty/Lookdev**: EEVEE per preview o Cycles con GPU OptiX, materiali PBR, illuminazione e colori finali. Usalo per i Look Still e la baseline deterministica. Verifica il device GPU e il supporto della versione locale; non presupporre che OptiX sia attivo.

Esporta in aggiunta quando utile: Z depth metrico (EXR float), depth normalizzato per preview, normal pass, object/material ID o Cryptomatte, vector/motion pass e maschere di elementi critici. Non inviare automaticamente tutti i pass a LTX: il workflow Layout to Render ufficiale usa clay video e Look Still; gli altri pass servono al controllo, al compositing e a eventuali workflow separati. Mantieni la convenzione near-white/far-black solo per la preview depth se appropriata, non per il file Z metrico.

Genera prima una preview completa a bassa risoluzione, poi render di almeno inizio/metà/fine di ogni beat, confronto con il reference e correzione. Non lanciare centinaia di render costosi senza aver superato il controllo camera/geometria.

Esempio di comando (crea prima lo script di export e verificane gli argomenti):

```powershell
blender -b blender/architecture_master.blend --python blender/export_passes.py
```

**Gate B:** il clay master deve essere già un'animazione convincente e spazialmente corretta senza alcun aiuto generativo. Se non lo è, torna a Blender.

---
## 8. Fase E — Aggiungere Layout to Render a Will It Run

### 8.1 Obiettivo e fonti ufficiali

Integra **LTX-2.5 22B IC-LoRA Layout to Render** come modalità Video-to-Video del modulo LTX 2.5 già presente. Non si tratta di un nuovo modello base indipendente: è un adapter IC-LoRA applicato alla pipeline distilled con conditioning video e immagini.

- [Model card e file adapter](https://huggingface.co/Lightricks/LTX-2.5-22b-IC-LoRA-Layout-To-Render)
- [Documentazione Layout to Render](https://docs.ltx.io/open-source-model/vfx-post-production/layout-to-render/)
- [Compatibilità workflow e asset](https://docs.ltx.io/open-source-model/reference/workflow-asset-compatibility)
- [Base LTX 2.5](https://huggingface.co/Lightricks/LTX-2.5)
- [ComfyUI-LTXVideo](https://github.com/Lightricks/ComfyUI-LTXVideo)
- [Pipeline Python ufficiale LTX-2](https://github.com/Lightricks/LTX-2)

File adapter:

```text
ltx-2.5-22b-ic-lora-layout-to-render-1.0.safetensors
```

Workflow ufficiale:

```text
LTX-2.5_ICLoRA_Layout_To_Render_Two_Stage_Distilled.json
```

Il download può essere gated: se Hugging Face richiede l'accettazione delle condizioni, deve effettuarla il titolare dell'account. Non aggirare le limitazioni, non scrivere token nei log, non duplicare checkpoint già presenti. Verifica la licenza LTX-2.x per l'uso previsto sul sito.

### 8.2 Audit del software prima dell'implementazione

Apri il checkout effettivo di Will It Run. Rileva struttura, versione, branch, modifiche locali, backend LTX, asset manifest, download manager, paths dei modelli, versione Python/PyTorch/CUDA, quantizzazione, pipeline, UI, progress reporting, test e modalità già supportate. Non assumere che LTX 2.5 MSR/AssetGuide o INT8 esistente accetti automaticamente il nuovo adapter: controlla tipo di transformer, formato dei pesi, nomi dei layer, compatibilità del loader e supporto conditioning stage 2.

Il manifest di riferimento ufficiale ComfyUI comprende transformer distilled, encoder Gemma 4 12B con projection per LTX 2.5, video VAE, audio VAE, upscaler latente x2 e nuovo IC-LoRA. Riusare tutti gli equivalenti locali compatibili; scaricare soltanto l'adapter e gli eventuali componenti davvero mancanti dopo averli identificati. Se un aggiornamento di libreria è indispensabile, isolalo e verifica regressioni. Non scaricare BF16 full-size solo per seguire l'esempio ufficiale se esiste un percorso quantizzato compatibile e testato.

### 8.3 Interfaccia richiesta

Aggiungi una voce riconoscibile `LTX 2.5 — Layout to Render` tra le modalità LTX esistenti. Mantieni immutate le altre modalità. Campi:

| Campo | Comportamento |
| --- | --- |
| Layout video / Clay video | Obbligatorio, file video locale o import dal manifest Blender |
| Look Still / Art-directed first frame | Obbligatorio, immagine corrispondente al frame iniziale del layout |
| Keyframe aggiuntivi | Facoltativi, immagini con indice temporale esplicito e strength; supporta almeno mid/last se il backend lo permette |
| Positive prompt | Breve descrizione dell'aspetto finale; richiesto dalla CLI Python |
| Negative prompt | Solo se supportato dal backend scelto; non simulare il supporto Python ufficiale |
| Resolution, frames, fps | Derivabili dal layout; validazione prima dell'inferenza, con override coerenti |
| Seed | Riproducibile per i confronti, 42 come baseline |
| Adapter strength | Default 1.0 |
| Video conditioning strength | Default 1.0 |
| Two-stage / spatial upscaler | Workflow distilled ufficiale; conditioning presente anche nello stage 2 |
| VRAM options | Offload, tiled decode e altre opzioni realmente disponibili, senza checkbox fittizie |
| Output folder | File locale, metadata e log della generazione |

Mostra anteprima layout e Look Still, dimensioni, fps, frame count effettivo e avvisi di trim/padding. Mantieni il progress reporting coerente con l'app: preparazione, caricamento pesi, stage 1, upscale/stage 2, decode, salvataggio. Implementa cancellazione dove supportata, cleanup e messaggi OOM comprensibili. Non dichiarare il progresso in percentuale se non disponi di dati reali: usa uno stato indeterminato per quella fase.

### 8.4 Backend e corretto collegamento dei conditioning

Usa il backend nativo già adottato da Will It Run. Se compatibile, integra il grafo ComfyUI ufficiale senza rimuovere nodi di conditioning. Altrimenti porta la logica del percorso `ltx_pipelines.ic_lora` della versione ufficiale corrispondente. Entrambi gli input obbligatori devono arrivare veramente all'inferenza, non essere solo raccolti dalla UI.

Logica funzionale:

1. Decodifica e normalizza il layout video alle dimensioni/fps/frame count scelti; conserva corrispondenza esatta con gli indici Blender.
2. Carica adapter IC-LoRA compatibile con LTX 2.5 distilled.
3. Codifica il layout come guida video e il Look Still separatamente come immagine di riferimento iniziale; la ricetta Python documentata usa posizione temporale `-1`.
4. Esegui il primo pass di composizione a risoluzione inferiore, con il conditioning completo.
5. Applica upscaler latente x2 e il secondo pass di refinement, riapplicando le guide alla risoluzione corretta secondo il workflow ufficiale. Non omettere `--stage-2-ic-lora` quando si usa la CLI documentata.
6. Decodifica e salva il video. Per questo sito esporta senza audio; il grafo ComfyUI produce output silenzioso, la pipeline nativa può generare audio e non conserva quello sorgente.

Esempio **indicativo** con la CLI ufficiale e checkpoint monolitico. Non lanciarlo direttamente senza verificare `--help`, versione, paths, quantizzazione e compatibilità con il backend locale:

```powershell
python -m ltx_pipelines.ic_lora `
  --distilled-checkpoint-path "PATH_TO_EXISTING_DISTILLED_CHECKPOINT" `
  --spatial-upsampler-path "PATH_TO_EXISTING_UPSCALER" `
  --gemma-root "PATH_TO_EXISTING_GEMMA_ROOT" `
  --lora "PATH_TO_LAYOUT_ADAPTER.safetensors" 1.0 `
  --video-conditioning "renders/segments/seg01/layout.mp4" 1.0 `
  --stage-2-ic-lora `
  --image "renders/segments/seg01/look_first.png" -1 1.0 `
  --prompt "Photorealistic contemporary mountain residence, natural stone and timber, lush landscaped garden, soft natural daylight matching the reference." `
  --width 1024 --height 576 --num-frames 73 --frame-rate 24 `
  --output-path "renders/segments/seg01/ltx_output.mp4"
```

Se l'installazione usa transformer/text encoder/VAEs separati, adotta gli argomenti split supportati dalla versione locale (`--transformer-path`, `--text-encoder-path`, `--video-vae-path`, `--audio-vae-path` e gli altri documentati); non mischiare forme incompatibili. Per keyframe aggiuntivi, usa `--image PATH FRAME_INDEX STRENGTH` ripetuto, verificando semantica degli indici e range supportati. Il comando non presume che la GPU da 16 GB possa eseguirlo con checkpoint non quantizzati.

### 8.5 Parametri e risorse della RTX 4080 SUPER

La model card pubblica un profilo distilled con 8 step nella fase 1 e 3 step nella fase 2, CFG 1, sampler `euler_ancestral`, seed 42, adapter strength 1.0. Il profilo ufficiale esemplificato è 960×544 → 1920×1088. Conserva i default ufficiali dove supportati e verifica come il backend implementa schedule e dimensioni interne.

| Profilo | Dimensioni output LTX proposte | Frame | Uso |
| --- | --- | ---: | --- |
| Smoke test | 768×448 (crop finale 768×432) | 33 | Test funzionalità e memoria, non qualità finale |
| Test qualità locale | 1024×576 | 73 | 3 secondi tra primo e ultimo frame a 24 fps |
| Test esteso | 1024×576 | 97 | 4 secondi tra primo e ultimo frame |
| Alta qualità, solo se sostenibile | 1536×864 non valido: usare 1536×896 e crop a 1536×864, oppure profilo compatibile | 73–97 | Test dopo profiling |
| Profilo ufficiale high-res | 1920×1088 | 73–97 | Crop finale centrale 1920×1080 se il framing è stato preparato per questo |

Dimensioni richieste dal modello: larghezza e altezza divisibili per 64 (controlla eventuali vincoli ulteriori del backend). Frame count valido `N = 8k + 1`. Non usare 1280×720 direttamente: 720 non è multiplo di 64. Possibili opzioni 1280×768 con crop o 1024×576 nativo 16:9. Progetta il gate della camera/overscan Blender per le risoluzioni con crop in modo che il FOV finale non cambi fra layout, Look Still e output. Evita stretching.

A 24 fps, 73 frame corrispondono a 72 intervalli, cioè 3 secondi tra gli estremi; la durata del file a frame rate costante è 73/24 s. Analogamente per 97 frame. Gestisci questa differenza nel manifest ed evita duplicazioni agli estremi.

Con 16 GB VRAM e 32 GB RAM, la fattibilità del modello 22B dipende dai componenti e dal loader: l'INT8 da solo non garantisce che tutto entri in GPU/RAM. Misura picco VRAM, RAM, latenza, spazio disco, errori e qualità. Verifica compatibilità reale dell'adapter con il formato quantizzato prima di dichiarare funzionante il supporto. Usa CPU offload, tiled VAE, caricamento sequenziale e opzioni low-VRAM effettivamente supportate. Non eseguire Blender Cycles e inferenza LTX simultaneamente sulla stessa GPU. In caso di OOM riduci frame e risoluzione, scarica modelli inutilizzati dalla memoria, valuta offload o una quantizzazione supportata; non modificare silenziosamente il modello richiesto. Se il workflow non è sostenibile sulla macchina locale, documenta il blocco e mantieni Cycles come fallback.

**Gate C:** una clip da 33 frame completata realmente, quindi una da 73 frame, con input controllato e log. Il solo download dell'adapter o la comparsa della voce UI non costituiscono integrazione riuscita.

---

## 9. Fase F — Pipeline di generazione senza morphing

### 9.1 Master continuo, finestre sovrapposte

Il master Blender deve essere unico e immutabile durante una run. A differenza di I2V First/Last Frame, Layout to Render riceve l'animazione completa per ogni finestra. L'AI deve interpretare materiali e atmosfera mantenendo le geometrie, non inventare la traiettoria.

Non spezzare il movimento arbitrariamente in cinque scene indipendenti. Usa finestre corte per contenere VRAM e drift, con overlap indicativo di 9–17 frame, adattandolo dopo i test. Esempio di tre finestre da 73 frame, indici master zero-based inclusivi:

| Segmento | Start | End | Frame | Overlap con precedente |
| --- | ---: | ---: | ---: | ---: |
| 01 | 0 | 72 | 73 | — |
| 02 | 56 | 128 | 73 | 17 |
| 03 | 112 | 184 | 73 | 17 |

Questo non è un taglio ogni 3 secondi nel video finale: sono finestre di inferenza sulla medesima traiettoria. Conserva indici assoluti nel manifest, non modificare fps tra segmenti, usa un'ultima finestra valida con overlap adattato oppure padding documentato e trim finale. Per un master di 21 s a 24 fps, il deliverable avrà 504 frame (indici 0–503); il master Blender può essere 1–504, ma il mapping deve essere esplicito.

### 9.2 Look Still e reference di continuità

Per ciascuna finestra genera un Look Still dal render beauty dello stesso frame Blender. Se serve image-to-image per il fotorealismo, usa geometria e camera già fissate; controlla apertura porte, numero di travi, pareti, arredi e cane prima di accettarlo. Il grey clay **non** è il Look Still.

Mantieni un lookbook comune: texture, materiali, luce, palette, esposizione, silhouette degli asset, facciata e dog identity. Usa uno o più keyframe aggiuntivi quando il backend li supporta. Il frame di riferimento può provenire da un output precedente solo dopo verifica di allineamento con la geometria Blender: non propagare un errore generativo da un segmento al successivo.

Nei passaggi esterno/interno, assicurati che aperture e riflessi corrispondano ai frame di guida. Per il cane, usa reference ravvicinate della stessa identità. Per planimetria e cutaway, preferisci un compositing/renderer deterministico se l'AI altera la geometria. Non usare il cambio di stile come scusa per un cambio di pianta.

### 9.3 Prompt video

La descrizione deve riguardare l'aspetto finale, non lo strumento o il blockout. Mantieni prompt breve e coerente col Look Still. Esempi da adattare alla reference reale:

**Exterior**

> A photorealistic contemporary mountain residence with the exact stone gateway, landscaped garden, steel structure and glazing of the reference. Natural daylight, detailed vegetation, realistic materials and stable architectural proportions.

**Interior**

> A refined living room with the same timber finishes, illuminated shelving, furniture arrangement and small dog on the sofa as the reference. Soft natural daylight, realistic fabrics and glass, subtle lifelike movement.

**Negative prompt**, se il backend lo supporta: changing architecture, duplicate furniture, warped windows, changing dog identity, flickering textures, unstable reflections, abrupt camera jumps, floating objects, artificial plastic materials, text, watermark.

Il layout guida la camera: non contraddirlo con comandi di movimento diversi nel prompt. Un seed uguale è utile per confrontare parametri, ma non garantisce identità o giunzioni perfette tra finestre.

### 9.4 Ricomposizione

Esporta ogni output in frame, indicizzati rispetto alla timeline master. Nell'overlap, confronta i frame corrispondenti e trova una giunzione con minore discontinuità di geometria e luminosità. Conserva un solo frame per indice master. Non concatenare tutte le finestre inclusive: raddoppieresti i frame sovrapposti e creeresti rallentamenti/scatti.

Non usare crossfade indiscriminato: può creare ghosting nei bordi della villa e del cane, particolarmente evidente scorrendo al contrario. Se la giunzione è visibile, rigenera le finestre con anchor frame condivisi, migliora i Look Still o usa un render Cycles coerente per l'intero beat. Optical flow e color matching sono strumenti di rifinitura, non un rimedio a geometrie diverse. Dopo la giunzione, controlla che la lunghezza finale corrisponda al manifest e che non esistano salti temporali.

### 9.5 Confronto dei metodi e fallback

| Metodo | Controllo scena/camera | Rischio di drift generativo | Ruolo |
| --- | --- | --- | --- |
| MiniMax H3 / WAN I2V, First/Last | Limitato dagli input sparsi | Alto nelle scene complesse | Non richiesto per questo progetto |
| LTX 2.5 MSR | Condizionamento tramite reference; dipende dal workflow | Variabile | Modalità esistente da preservare |
| LTX Union Control Depth | Guida strutturale se compatibile | Non nullo | Workflow distinto, non sostituire Layout to Render |
| LTX 2.5 Layout to Render | Guida video di camera/oggetti + look reference | Non nullo | Metodo generativo primario da testare |
| Blender Cycles | Deterministico rispetto a geometria/animazione impostate | Nessun morphing generativo | Baseline e fallback per coerenza massima |

Esegui un A/B della stessa sequenza: Cycles beauty vs Layout to Render, esattamente stessi frame e camera. Scegli il risultato con migliore fedeltà e coerenza, non quello più spettacolare in un singolo frame. Se LTX aggiunge drift non accettabile, correggi la pipeline o usa la baseline deterministica. Nessun modello generativo garantisce assenza assoluta di morphing.

---

## 10. Fase G — Controlli qualità obbligatori

Crea `qa/report.md`, contact sheet comparativa reference / clay / beauty / LTX, e annotazioni dei frame critici. Visiona ciascuna clip, sia a velocità normale sia frame-by-frame, avanti e indietro. Testa anche a velocità di scroll elevata e su frame fermi.

| Area | Condizione di accettazione |
| --- | --- |
| Reference matching | Riconoscibilità del giardino, portale, struttura, villa, interno e cane; nessuna modifica sostanziale non documentata |
| Camera | Traiettoria e framing coerenti col layout; nessuna inversione, zoom accidentale o salto di FOV |
| Geometria | Montanti, porte, vetri, pareti e arredi persistenti; nessun elemento duplicato o scomparso senza motivo |
| Cane | Stessa identità, scala, manto e anatomia; movimento senza deformazioni anomale |
| Illuminazione | Direzione luce, ombre e palette coerenti; niente flicker evidente o salti di esposizione |
| Cutaway e pianta | Corrispondenza con la stessa scena e posizione degli arredi; transizione deliberata |
| Seam | Nessun frame ripetuto o mancante, cambio visibile di identità, ghosting o scatto |
| Fotorealismo | Materiali, contatto, riflessi e scala convincenti; niente stile cartoon o CGI grezzo indesiderato |
| Integrità tecnica | File leggibili, frame count esatto, 24 fps CFR e risoluzione coerente; asset mancanti assenti |

Strumenti di verifica: tracking di landmark e linee prospettiche sui crop, overlay e differenze dei bordi rispetto al beauty, confronto maschere/silhouette, andamento di camera transform, ispezione flow e variazioni anomale nelle regioni statiche. Eventuali metriche (SSIM, LPIPS, reprojection error, temporal variation) vanno calibrate su scene e baseline: non usare un punteggio arbitrario come prova di fedeltà. I colori e le texture LTX possono differire dal clay anche quando la geometria è corretta.

Test software Will It Run: validazione file e input mancanti; dimensioni non valide e frame count non `8k+1`; adapter assente; checkpoint incompatibile; esecuzione minima reale; seed/log; salvataggio; cancellazione/OOM; regressioni delle modalità LTX già esistenti. Se disponibile, automatizza i test unitari del manifest e del mapping frame.

**Gate D:** il report deve riportare PASS/FAIL e prove verificabili per ciascun controllo. Se fallisce un requisito essenziale, non presentare la clip come finale; registra il problema e correggilo.

---

## 11. Fase H — Esportazione per il sito React

L'esperienza web non è un normale video in autoplay. Lo scroll è una timeline reversibile: ogni posizione dello scroll deve puntare a uno specifico frame, senza dipendere dalla direzione dello scroll. Prima pubblica un prototipo pulito e poi integralo nel sito esistente senza sovrascriverne l'identità.

### 11.1 Asset

- Master qualità alta: sequenza lossless PNG o EXR e MP4 di archivio/preview.
- Sequenza desktop 1920×1080 se la sorgente ha qualità sufficiente; variante mobile più leggera, ad esempio 960×540 o crop progettato separatamente. Non dichiarare vero dettaglio 1080p se ottenuto da upscale di una preview.
- Frame web WebP o AVIF, nomi a indice zero-padded. Valuta compressione per qualità e peso, non solo un numero fisso.
- Poster immediato del primo frame e fallback statico accessibile.
- Opzionale MP4/WebM alternativo per dispositivi con limiti di memoria; seeking accurato solo dopo test del codec/GOP e della piattaforma. Non affidare il master alla riproduzione autoplay.

Esempio FFmpeg per un output web derivato da un master già 16:9 (adatta il livello di compressione dopo confronto visivo):

```powershell
New-Item -ItemType Directory -Force web/public/frames/desktop | Out-Null
ffmpeg -i renders/final/master.mp4 -an -vf "fps=24,scale=1920:1080:flags=lanczos" -c:v libwebp -quality 82 -start_number 0 web/public/frames/desktop/frame_%05d.webp
```

Se il master è già una sequenza PNG senza perdita, preferisci convertire quella direttamente evitando una ricompressione intermedia. Se proviene dal profilo 1920×1088, ritaglia prima a 1920×1080 in modo coerente col camera gate, non comprimerlo verticalmente.

### 11.2 Implementazione frontend

Usa React, GSAP ScrollTrigger, un canvas sticky e `requestAnimationFrame`. Se il sito esistente ha una diversa architettura, integra nel framework attuale evitando una riscrittura non necessaria.

```ts
// Concetto: mappatura deterministica scroll -> frame.
const index = Math.min(frameCount - 1,
  Math.max(0, Math.round(progress * (frameCount - 1))));
```

- Precarica il poster e una finestra limitata di frame attorno all'indice corrente, con priorità alla direzione dello scroll; carica il resto progressivamente, non tenere 504 bitmap 1080p decodificate simultaneamente (circa 4 GB di soli pixel RGBA).
- Cache LRU limitata, cancellazione delle richieste inutili, liberazione degli `ImageBitmap`, rendering solo quando serve. Se il frame desiderato non è pronto, conserva temporaneamente il frame più vicino già pronto, senza mostrare canvas vuoto; aggiorna solo se la risposta appartiene ancora all'indice desiderato.
- Canvas DPR limitato e responsive; cover/crop senza deformazioni, overlay HTML per i testi, tipografia e CTA separate dall'immagine. Gestisci resize, orientamento, touch e reverse scrolling.
- ScrollTrigger con pin/scrub calibrati; niente smoothing eccessivo che rende il controllo poco reattivo. Rilascia risorse, trigger ed eventi in cleanup del componente React.
- Rispetta `prefers-reduced-motion`, offre poster o navigazione statica. Test su desktop e mobile reali, throttling di rete e memoria; misura peso, LCP, INP, dropped frames e regressioni. Definisci budget in base al sito e alle misure, non un valore arbitrario.

Genera un `manifest.json` con `fps`, `frameCount`, `width`, `height`, `framePattern`, `poster`, varianti, timing dei beat e mapping master. Usa questo manifest come unica sorgente per il frontend. Non hardcodare 504 frame se il master finale ha una durata diversa.

---

## 12. Struttura di progetto proposta

Adatta alla root reale: la scena architettonica può stare in un progetto separato dal repository Will It Run. Non mescolare inutilmente asset video e codice del software.

```text
project-root/
├── riferimentoVideO.mp4
├── MASTER_PROMPT_BLENDER_LTX_SCROLLYTELLING.md
├── reference/
│   ├── metadata.json
│   ├── frames/
│   ├── crops/
│   ├── contact_sheets/
│   ├── shot_analysis.md
│   └── shot_map.json
├── blender/
│   ├── blockout_scroll_v2.py
│   ├── architecture_master.blend
│   ├── export_passes.py
│   ├── camera_track.json
│   └── assets/
├── renders/
│   ├── master_clay/
│   ├── master_beauty/
│   ├── passes/
│   ├── segments/
│   │   ├── manifest.json
│   │   └── seg01/
│   │       ├── layout.mp4
│   │       ├── look_first.png
│   │       ├── look_mid.png
│   │       ├── look_last.png
│   │       ├── ltx_output.mp4
│   │       └── run_metadata.json
│   └── final/
│       ├── frames/
│       ├── master.mp4
│       └── manifest.json
├── qa/
│   ├── comparisons/
│   └── report.md
├── web/
│   ├── public/frames/
│   └── src/
└── docs/
    ├── will-it-run-integration.md
    ├── asset_licenses.md
    └── execution_report.md
```

I percorsi, nomi dei file e implementazione sono proposti, non un'asserzione sulla struttura attuale di Will It Run. Aggiungi a `.gitignore` i modelli, cache, output pesanti e file sorgente privati secondo necessità. Non fare push o release senza richiesta esplicita. Nel repository Will It Run modifica solo i file necessari per l'integrazione Layout to Render, test e documentazione.

---

## 13. Ordine di esecuzione e deliverable

- [ ] 01 — Verifica ambiente, permessi, versioni, skill pack e connessione MCP; salva baseline e backup.
- [ ] 02 — Analizza realmente `riferimentoVideO.mp4`; crea shot map, reference crop e schema spaziale.
- [ ] 03 — Ispeziona il blockout esistente e crea una versione V2; costruisci il master Blender completo.
- [ ] 04 — Definisci e valida camera, geometria, porta, cane, planimetria e cutaway.
- [ ] 05 — Esegui preview Clay e Lookdev; correggi confrontando i render con il riferimento.
- [ ] 06 — Audita Will It Run; aggiungi adapter e modalità Layout to Render riutilizzando i componenti LTX esistenti compatibili.
- [ ] 07 — Testa inferenza locale 33 frame, poi 73 frame; confronta con Cycles e profila memoria. Correggi i problemi prima di scalare.
- [ ] 08 — Esporta finestre Blender, Look Still e manifest; genera segmenti approvati.
- [ ] 09 — Ricomponi il master senza frame doppi o mancanti; verifica giunzioni, geometria e movimento.
- [ ] 10 — Esporta asset web, realizza prototipo React + GSAP e testa forward/reverse scroll.
- [ ] 11 — Consegna `.blend`, script riproducibili, modifiche a Will It Run, test, master video, frame web, manifest e report QA.

Non considerare concluso il lavoro al termine di una risposta descrittiva, né dichiarare completata una fase non eseguita. Usa gli strumenti effettivamente disponibili, conserva risultati intermedi e stati di verifica. Se manca accesso a Blender, alla GPU, ai file locali o al repository, documenta il blocco con il punto esatto e i comandi/test ancora da eseguire; completa comunque ciò che è realizzabile in sicurezza. Non fingere rendering, commit, installazioni o test.

### Definizione di successo

Il risultato è un'esperienza architettonica fotorealistica, riconoscibilmente derivata dal video sorgente, con una camera fluida, scene e oggetti persistenti, una planimetria coerente e un controllo scroll preciso. Il progetto deve essere riproducibile partendo dal `.blend` e dal manifest, non dipendere da una generazione fortunata impossibile da ripetere. Se il modello AI non raggiunge la coerenza richiesta, privilegia il render deterministico piuttosto che accettare morphing o architetture inventate.

**Blender determina la realtà fisica e geometrica. LTX 2.5 Layout to Render è il pass di interpretazione fotorealistica guidata. Il sito riproduce il risultato già validato, senza alterare la timeline.**
