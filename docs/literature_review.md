
# Litteraturgenomgång (kort) – vad driver klimatavtrycket för flerbostadshus?

Den här Streamlit-applikationen bygger en **förenklad** modell för *whole-life carbon* (WLC) / *life-cycle carbon* för ett flerbostadshus över **50 år** och visar hur resultatet påverkas av designval i nyproduktion och renovering.

## Återkommande “stora drivare” i vetenskaplig litteratur

### 1) Bärande stomme och grund
- Betong och stål är ofta **stora hotspots** i A1–A5. I svenska exempel nämns nivåer i storleksordningen hundratals kgCO2e/m² för A1–A5 för nya flerbostadshus (beroende på systemgränser och data).  
- Stommens klimatpåverkan kan reduceras via materialval (t.ex. mer trä, lägre cementhalt, återbruk) och via effektiv mängdoptimering (mindre material genom smart konstruktion).

### 2) Operativ energi och energimix
- När byggnader blir mer energieffektiva minskar driftens andel av livscykeln, och **embodied** blir relativt viktigare.
- Flera studier betonar att **antaganden om elmixens framtida avkarbonisering** påverkar både resultat och “optimalt” designval (t.ex. hur mycket man ska investera i extra isolering jämfört med material med lägre GWP).

### 3) Byggnadsdelar som byts ut under livslängden (B4)
- Material- och systems **livslängder** samt antalet utbyten (fönster, ventilationsaggregat, värmepumpar, PV) kan bli en betydande del av WLC.
- I flera fallstudier kan **utbyten stå för en stor del** av total påverkan över längre tidshorisonter.

### 4) Klimatskal och ventilation
- Isoleringstjocklek/material och fönster-U-värde påverkar energibehovet, men ger även *embodied*.
- Ventilationssystem med värmeåtervinning kan ge stora energibesparingar, men har egen *embodied* och eldrift.

### 5) Solceller
- PV minskar nät-elbehovet (driftutsläpp) men tillför *embodied* (och ofta utbyte efter ~25 år).
- Nettoeffekten beror starkt på elmixens emissionsfaktor och hur mycket el som kan användas/exporteras.

## Hur det här verktyget använder era bilagor

- **Shadram & Mukkavaara (2024)**: Parametrar/ranger för isolering, fönster, HVAC, ventilation och PV (optimeringsvariabler), samt tabeller med **embodied energy** (MJ/FU) och livslängder.  
- **Johari et al. (2024)**: Svenska byggnadsarchetyper för flerbostadshus med **U-värden** per byggperiod, samt typiska renoveringsmål (BBR/Passivhus).  
- **Li et al. (2025)**: Översikt (review) av LCNZE-studier med diskussion om systemgränser, vanligt antagen livslängd (50 år vanligt) och vilka åtgärder som oftast driver resultat.  
- **Johari et al. (2022)**: Exempel på förenklade energimodeller och antaganden om interna laster (för transparens; appen använder en förenklad degree-day-metod).

## Referenser (urval)
- Röck et al. 2020, Applied Energy: “Embodied GHG emissions of buildings – the hidden challenge…” (systematisk analys av många LCA-fall; embodied-andelen ökar vid energieffektiva byggnader).  
- Kiss & Szalay 2023 (publicerad 2023), Int. J. LCA: om känslighet för elmix/avkarbonisering i byggnadsoptimering.  
- Andersen et al. 2021, Energy & Buildings: CLT vs betong för flerbostadshus + biogent kol.  
- “Comparative whole-building LCA of renovation and new construction” (Building and Environment): lyfter metodik för jämförbar renoverings-LCA och visar stora potentiella minskningar via återbruk/adaptive reuse.
