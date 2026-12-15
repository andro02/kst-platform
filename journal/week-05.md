# Nedelja 5 (7–13. 12. 2026.): analiza arhitekture i prikaz rada

Nedelja bez novog koda: posvećena je razumevanju i opisu rešenja iz
nedelje 4 i pripremi prikaza rada profesoru.

## Analizirano

- **Kako se proverava tok od više koraka.** Svaki podatak ima vrstu
  (odgovori, relacija, struktura, …), a svaka analiza navodi koje vrste prima
  i koju vraća. Ponuda sledećih koraka (`next_options`) zato nudi samo
  analize čiji se svi ulazi mogu popuniti iz datih podataka ili izlaza
  ranijih koraka, a provera (`validate`) ide redom kroz korake i pamti šta je
  u kom trenutku dostupno. Ceo tok se proverava pre pokretanja i ništa se ne
  pokreće ako postoji ijedan problem, jer tok ne mora doći iz interfejsa
  (može i iz API-ja ili od AI asistenta).
- **Kako se povezuju paketi koji ne rade jedan sa drugim.** Paketi se ne
  povezuju direktno, niti se prevod pravi za svaki par paketa. Platforma ima
  zajednički oblik za svaku vrstu podataka, a svaka funkcija dobija adapter
  koji prevodi u taj oblik i iz njega (npr. DAKS radi sa rednim brojevima
  stavki, `learning_spaces` broji od nule, kst traži refleksivne parove).
  Zato se sve funkcije koje rade sa istom vrstom podataka mogu kombinovati,
  svaki paket treba samo jedan prevod, a novi paket se dodaje bez izmene
  postojećih. Ovo je odgovor na glavno pitanje projekta: kako heterogene
  pakete objediniti u celinu.
- **Kada paket vraća nešto suštinski drugačije:** izlaz dobija novu vrstu
  podataka, pa mu se nude samo analize koje tu vrstu primaju, ili se dodaje
  analiza-pretvarač kao poseban korak.

## Prikaz profesoru

Pripremljen je pregled rada iz nedelje 4: poseban repozitorijum i dnevnik,
procena učenika (dve metode), opisi funkcija i parametara, izbor svih koraka
pre pokretanja i više paketa za svaki korak, uz objašnjenje principa
povezivanja paketa preko zajedničkog oblika.

## Commitovi

Nema.
