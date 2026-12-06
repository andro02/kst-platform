# Nedelja 1 (9–15. 11. 2026.): pregled paketa

## Istraženo

Pregledani su paketi koje platforma treba da objedini: šta svaki radi, koje
funkcije nudi i kakve ulaze očekuje.

| Paket | Uloga | Glavna funkcija | Ulaz | Izlaz |
|---|---|---|---|---|
| DAKS (R) | izvođenje relacije preduslova iz podataka (IITA) | `iita(dataset, v)` | binarna matrica ispitanici × stavke | skup implikacija, diff, stopa greške |
| kst (R) | rad sa strukturama i prostorima znanja | `kstructure()`, `kspace()`, `kassess()`, `kvalidate()` | relacija ili skup stanja (paket `sets`) | struktura, atomi, baza, rubovi, procena, mere slaganja |
| pks (R) | probabilistički modeli (BLIM, SLM) | `blim(K, N.R, method)` | matrica stanja × stavke + frekvencije obrazaca odgovora | parametri greške i pogađanja, verovatnoće stanja, slaganje |
| learning_spaces (Python) | osnovni KST algoritmi | `iita(df, v)` | pandas DataFrame | implikacije |
| kstpy, knowledgespaces (Python) | alternativne implementacije | | | |

## Zaključci

- Paketi se prirodno nadovezuju: odgovori → IITA (DAKS) → relacija →
  prostor znanja (kst) → BLIM (pks) → procena učenika.
- Svaki paket koristi drugi oblik podataka, pa platformi treba zajednički
  interni oblik (odgovori kao matrica 0/1, relacija kao lista parova,
  struktura kao matrica stanja × stavke) i prevod za svaki paket.
- Razmatrane su tri opcije povezivanja R-a: Python sa `rpy2`, R servis
  (Plumber) ili poziv R skripti iz Pythona.
- Kandidati za praćenje literature: OpenAlex, Crossref, arXiv, Semantic Scholar.

## Commitovi

Nema; nedelja je bila istraživačka.
