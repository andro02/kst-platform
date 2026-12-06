# Dnevnik rada

Projekat 7 (SOTIS): korisnički interfejs za teoriju prostora znanja (KST) i
srodne psihometrijske metode. Platforma objedinjuje R i Python pakete (kst,
pks, DAKS, …) sa bazom podataka, tako da korisnik može da čuva podatke,
pokreće analize i pregleda rezultate bez programiranja u svakom paketu
posebno. Uz to ide komponenta za praćenje literature i evaluacija
upotrebljivosti.

Platformu kao biblioteku/servis koristi i projekat grafa znanja istraživačke
grupe (predmet Semantički veb,
[dddvnilo/knowledge-graph-storage](https://github.com/dddvnilo/knowledge-graph-storage)).

Dnevnik se vodi jednom nedeljno: šta je urađeno, šta je istraženo, koje su
odluke donete i šta ostaje otvoreno. Uz svaku nedelju su navedeni commitovi.

## Nedelje

| Nedelja | Period | Tema |
|---|---|---|
| [1](week-01.md) | 9–15. 11. 2026. | pregled paketa kst, pks, DAKS |
| [2](week-02.md) | 16–22. 11. 2026. | kostur platforme, četiri analize, provera paketa |
| [3](week-03.md) | 23–29. 11. 2026. | dokumentovanje ulaza i izlaza, izveštaj profesoru |
| [4](week-04.md) | 30. 11.–6. 12. 2026. | poseban repozitorijum, novi zahtevi, veza sa grafom |

## Plan

Rokovi i međukontrolne tačke još nisu poznati; raspored će se prilagoditi.

| Nedelja | Period | Plan |
|---|---|---|
| 5 | 7–13. 12. | baza (PostgreSQL): skupovi odgovora i pokretanja; opis parametara za svaku analizu (tip, dozvoljene vrednosti, značenje) |
| 6 | 14–20. 12. | procena učenika (kst `kassess`, rubovi); alternativni paketi za ista pitanja (pks `ita`, DAKS `imp2state`) |
| 7 | 21–27. 12. | HTTP API (isporuka kao mikroservis) i MCP opisi analiza |
| 8 | 4–10. 1. | web interfejs: izbor paketa i funkcije za svaki korak pre pokretanja, opisi funkcija, prikaz rezultata; Python paket (`learning_spaces`) |
| 9 | 11–17. 1. | komponenta za praćenje literature |
| 10 | 18–24. 1. | evaluacija upotrebljivosti sa korisnicima, izveštaj |
