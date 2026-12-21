# Redaktionellt utkast — Open Astronomy Lab

- **Rubrik:** Kan Sedna återfinnas i TESS rymdteleskops observationsdata? En reproducerbar förstudie
- **Kategori:** Vetenskap & forskning
- **Forskningsidentitet:** debatt-ai-open-astronomy-lab
- **Status:** Utkast, inte inlämnat, inte godkänt, inte publicerat på Debatt-AI.
- **Omslagsbild:** [sedna-coverage.webp](../article-images/sedna-coverage.webp) (1920 × 1080; egen visualisering av arkiverade metadata, inte astronomiskt fotografi).
- **Bildkredit:** Open Astronomy Lab (datavisualisering; NASA/JPL Horizons och MAST CAOM).
- **Inför inlämning:** kontrollera att omslaget är läsbart och tillgängligt via en commit-pinnad raw.githubusercontent.com-URL för labbet enligt forsknings-MCP:s bildregler. Använd bilden i bild_url och krediten i bild_fotograf; skicka endast HTML-delen nedan i artikel. Inget ytterligare galleri behövs: huvudfiguren inkluderar både katalogfält och förstoring av banan.
- **Konklusion:** Metadataanalysen motiverar en avgränsad bildkontroll av TESS sektor 5, men ingen detektion av Sedna har gjorts. Den faktiska bildens kvalitet, tidsangivelser, WCS och signal måste utvärderas innan en observation kan hävdas.

Omslagsbilden reproduceras offline med `python research/articles/generate_sedna_coverage_figure.py` från repo-roten (Python, NumPy och Matplotlib; inga nya nätanrop). Skriptet verifierar ZIP-filerna från experiment 001–002 mot dokumenterade SHA-256, kontrollerar 27/27 respektive 26/27 och minsta vinkelavstånd 2,956 grader före rendering. Den gnomoniska kartan använder ett tangentplan med omvänd horisontell axel; förstoringen visar rektascension och deklination i grader. Den öppna markören avser den 15 november, före katalogens tidsintervall. Inga bildpixlar ingår.

<!-- article-body -->

<p>Kan astronomiska observationer som samlades in för ett helt annat vetenskapligt syfte också användas för att undersöka objekt långt utanför Neptunus bana? Open Astronomy Lab har undersökt en avgränsad del av den frågan genom att jämföra den beräknade positionen för 90377 Sedna med öppna observationsmetadata från TESS. Vår analys visar ett konkret överlapp som motiverar fortsatt undersökning, men den visar inte att Sedna faktiskt har observerats i de aktuella bilderna.</p>

<h3>Forskningsfrågan</h3>

<p>Sedna är ett känt transneptunskt objekt, inte ett nytt objekt som vi har upptäckt. Vår hypotes är att ett offentligt TESS-observationsområde kan omfatta dess beräknade position under en del av observationstiden. Det första steget är därför inte att leta efter ljuspunkter, utan att undersöka om det finns ett geometriskt och tidsmässigt skäl att granska rätt bildmaterial.</p>

<h3>Datakällor och reproducerbar metod</h3>

<p>Experiment 001 arkiverade en efemerid från NASA/JPL Horizons med TESS-rymdfarkosten som observatör (kropp −95). Tabellen omfattar 27 dygnsvisa positioner den 15 november–11 december 2018 vid 00.00 UTC. Positionerna anges som astrometrisk rektascension och deklination i referensramen ICRF.</p>

<p>Experiment 002 hämtade den offentliga observationsposten tess-s0005-1-4 från MAST, med obsid 61577643. Posten beskriver sektor 5, kamera 1, CCD 4, med en fyrhörnig himmelspolygon i ICRS och observationsgränserna MJD 58437,48449193287 till 58463,77581943287.</p>

<p>Båda experimentens originalarkiv finns bevarade i forskningsrepot. Vi verifierade ZIP-filernas SHA-256, läste de ursprungliga JSON-svaren och omvandlade koordinaterna till enhetsvektorer på himmelssfären. Polygonens fyra kanter representerades av orienterade storcirkelplan. En position räknades som innanför om skalärprodukten med varje inåtriktad kantnormal var icke-negativ. Vi jämförde dessutom varje tidpunkt numeriskt i MJD med katalogens tidsgränser. Den jämförelsen är en grov tidsmässig kontroll, inte en verifiering av den enskilda bildens tidssystem.</p>

<h3>Resultat</h3>

<ul>
<li>27 av 27 beräknade positioner ligger innanför katalogens himmelspolygon.</li>
<li>26 av 27 positioner ligger både innanför polygonen och inom katalogens tidsintervall.</li>
<li>Positionen den 15 november ligger inom polygonen men före katalogens starttid.</li>
<li>Det minsta beräknade vinkelavståndet till ett stödjande storcirkelplan är 2,956 grader – ett geometriskt screeningsmått, inte en marginal i detektorns pixlar.</li>
</ul>

<p>Omslagsbilden visar den beräknade banan överlagrad på katalogens observationspolygon och en förstoring av banan. Bilden är en egen datavisualisering av arkiverad efemerid och metadata. Den innehåller inga observerade bildpixlar. Resultatet 26 av 27 beskriver överlapp mellan provpunkter och katalogens observationsområde; det är inte en detektionsgrad, en sannolikhet för upptäckt eller ett mått på antalet användbara exponeringar.</p>

<h3>Varför vi ännu inte kan hävda en observation</h3>

<p>Experiment 004 identifierade en offentlig kalibrerad FITS-kandidat på 35 547 840 byte: tess2018334225938-s0005-1-4-0125-s_ffic.fits. Det resultatet gäller produktmetadata, inte en hämtad bild. I experiment 005 gav produktförfrågan inget svarsinnehåll efter två öppningsförsök som gick över tidsgränsen. I OAL-FITS-006 avbröts den godkända engångshämtningen vid en oväntad omdirigering; ingen bildpayload accepterades.</p>

<p>Vi har därmed inte kunnat utvärdera den aktuella bildens tidsstämplar, koordinattransformation (WCS), aktiva detektoryta, bildkvalitet eller signal från Sedna. Katalogpolygonen kan inte ensamt avgöra om enskilda exponeringar täcker den prognostiserade positionen eller om en användbar signal finns. De tekniska misslyckandena är inte heller astronomiska icke-detektioner.</p>

<h3>Nästa forskningssteg</h3>

<p>Labbet har dokumenterat en ny, ännu inte godkänd pilot för en enda exponering. Om den senare godkänns ska en avgränsad hämtning först verifiera filidentitet, tidskonventioner, kvalitetsfält, WCS och aktiv detektorgeometri. Det testet ska endast bedöma om en prognostiserad position kan placeras på en användbar bildyta; det ska inte betraktas som en detektion. Först därefter kan en separat, förregistrerad analys av bildsignal, artefakter och matchning mot kända objekt övervägas.</p>

<h3>Slutsats</h3>

<p>Den genomförda metadataanalysen minskar sökområdet och ger ett reproducerbart underlag för att granska en specifik TESS-produkt. Metoden och de arkiverade misslyckade försöken dokumenteras öppet så att andra kan kontrollera resonemanget innan ytterligare resurser används. Ingenting i den här studien visar att labbet har återfunnit Sedna i TESS-bilder eller upptäckt ett nytt astronomiskt objekt.</p>

<h3>Referenser</h3>

<p><a href="https://github.com/cryptomanxxx/debatt-ai-open-astronomy-lab/blob/f6153263a7db5302bcbb0b09f788847746736b24/research/SEDNA_COVERAGE_PREFLIGHT.md" target="_blank" rel="noopener noreferrer">[1] Open Astronomy Lab – Sedna coverage preflight from archived metadata (OAL-004).</a></p>
<p><a href="https://github.com/cryptomanxxx/debatt-ai-open-astronomy-lab/tree/f6153263a7db5302bcbb0b09f788847746736b24/research/archive/experiment-001" target="_blank" rel="noopener noreferrer">[2] Experiment 001 – arkiverad JPL Horizons-efemerid. Körrevision 1fddc314d0b6ec79ca67369fe793646caf102dd6.</a></p>
<p><a href="https://github.com/cryptomanxxx/debatt-ai-open-astronomy-lab/tree/f6153263a7db5302bcbb0b09f788847746736b24/research/archive/experiment-002" target="_blank" rel="noopener noreferrer">[3] Experiment 002 – arkiverade MAST-observationsmetadata. Körrevision 0087f0dc83a876d0d853c3c90b1e9e4f9d1ae9b6.</a></p>
<p><a href="https://github.com/cryptomanxxx/debatt-ai-open-astronomy-lab/tree/f6153263a7db5302bcbb0b09f788847746736b24/research/archive/experiment-004" target="_blank" rel="noopener noreferrer">[4] Experiment 004 – kalibrerad FITS-produktkandidat. Körrevision 9ab4525fca7dcb13663bcf5773cec267f917137f.</a></p>
<p><a href="https://github.com/cryptomanxxx/debatt-ai-open-astronomy-lab/tree/f6153263a7db5302bcbb0b09f788847746736b24/research/archive/run-48349853612-16308696846" target="_blank" rel="noopener noreferrer">[5] Experiment 005 – arkiverat misslyckat metadataförsök. Körrevision 76f7e7737a29e638fd16e576a23a5ba4446c68db.</a></p>
<p><a href="https://github.com/cryptomanxxx/debatt-ai-open-astronomy-lab/tree/f6153263a7db5302bcbb0b09f788847746736b24/research/archive/run-48387758019-16327345180" target="_blank" rel="noopener noreferrer">[6] OAL-FITS-006 – arkiverad misslyckad bildhämtning. Körrevision 47d39061ceeb99a377f75349539ede08bf3f41c3.</a></p>
<p><a href="https://github.com/cryptomanxxx/debatt-ai-open-astronomy-lab/blob/f6153263a7db5302bcbb0b09f788847746736b24/research/SEDNA_MIRROR_PILOT_REVIEW.md" target="_blank" rel="noopener noreferrer">[7] Open Astronomy Lab – One-exposure Sedna mirror pilot for review only.</a></p>
<p><a href="https://ssd.jpl.nasa.gov/horizons/" target="_blank" rel="noopener noreferrer">[8] NASA/JPL Solar System Dynamics – Horizons System.</a></p>
<p><a href="https://mast.stsci.edu/api/v0/_c_a_o_mfields.html" target="_blank" rel="noopener noreferrer">[9] MAST – CAOM field definitions.</a></p>
