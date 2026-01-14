
# Streamlit – Klimatoptimering av flerbostadshus (nyproduktion & renovering)

Det här repo:t innehåller en **förenklad** parametrisk modell (WLCA/WLC) som uppskattar klimatpåverkan för ett flerbostadshus över **50 år** och gör det möjligt att:
- testa design-/renoveringsval interaktivt
- köra en enkel optimering (random search) över valda parametrar
- jämföra nyproduktion vs renovering på ett konsekvent sätt

> **Viktigt:** Modellen är avsedd för tidiga skeden och screening. För projektering/bygglov/klimatdeklaration behöver ni ersätta standardfaktorer med projektspecifika EPD/LCA-data och justera systemgränser enligt ert arbetssätt (EN 15978/ISO 21930 etc).

---

## Kör lokalt

```bash
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

---

## Publicera på webben via GitHub + Streamlit Community Cloud

1) Skapa ett nytt GitHub-repo och ladda upp hela innehållet i denna mapp.
2) Gå till Streamlit Community Cloud (streamlit.io) och välj:
   - “New app”
   - Koppla mot repo:t
   - “Main file path” = `app.py`
3) Deploy.

---

## Modellöversikt (förenklad)

**Output:** `ton CO2e / m² BTA` över 50 år.

**Huvuddelar:**
- *Embodied* (A1–A5 + förenklade utbyten B4): isolering, fönster, HVAC, PV (från tabeller i Shadram & Mukkavaara, 2024). Stomme anges som en användarstyrd “proxy” i kgCO2e/m².
- *Operational* (B6): beräknad årsenergi (degree-day) → levererad energi per energibärare → kgCO2e med emissionsfaktorer.

---

## Källor i bilagor (används i parametrar/ranger)

- Shadram & Mukkavaara (2024): optimeringsvariabler och intervall samt tabeller med embodied energy (MJ/FU) och livslängder.
- Johari et al. (2024): U-värden för svenska flerbostadshus-archetyper och renoveringsmål (BBR/Passivhus).
- Li et al. (2025): review av LCNZE-studier (systemgränser, vanliga antaganden, drivare).
- Johari et al. (2022): bakgrund till förenklade energimodeller.

---

## Licens

MIT (fri att använda/ändra på egen risk).
