# Nedelja 4 (30. 11.–6. 12. 2026.): poseban repozitorijum i novi zahtevi

## Dogovori sa profesorom

- **Poseban repozitorijum** (30. 11.): sve u vezi sa ovim predmetom izdvaja se
  u zaseban repozitorijum, a projektu grafa znanja se isporučuje kao biblioteka
  ili mikroservis.
- **MCP opisi analiza:** za svaku funkciju dodati opis po Model Context
  Protocol-u (ime, opis, šema ulaza), da bi platformu mogao da koristi i AI
  asistent.
- **Izbor svih koraka pre pokretanja:** korisnik pre pokretanja bira paket i
  funkciju za svaki korak (npr. izvođenje strukture, pa provera slaganja), uz
  opis šta svaka funkcija radi.

## Urađeno

- Platforma je izdvojena iz zajedničkog repozitorijuma u ovaj, **sa
  istorijom commitova** (`git subtree split`).
- Dodat je dnevnik (`journal/`) i ažuriran README za samostalni repozitorijum.
- Zapisan je ugovor sa projektom grafa znanja (`docs/graph-integration.md`).

## Veza sa grafom znanja

Kolega na projektu grafa je napravio adapter na strani grafa: graf čita
rezultat pokretanja kakav platforma već vraća (`AnalysisRun.to_dict()`), a
strukture vraća u obliku koji platforma već prima. Zato na strani platforme
nije potreban poseban format razmene; predlog iz nedelje 2 ostaje samo kao
zapis. Test na strani grafa proverava polja i heševe platforme, pa se ona ne
smeju menjati bez dogovora.

Graf trenutno prima `daks.iita` i `kst.space`; mere slaganja (`kst.validate`,
`pks.blim`) za sada ostaju van grafa.

## Odluke

- **Isporuka kao mikroservis** (Docker kontejner sa HTTP API-jem), a ne kao
  Python biblioteka: kao biblioteka bi svaki korisnik morao da instalira R i
  sve R pakete, a kontejner ih nosi u sebi.
- **Projekat grafa uključuje ovaj repozitorijum kao git submodul** na putanji
  `platform/`, koju njegovi alati već koriste, pa njegov kod ostaje isti.
- **Opis parametara** (tip, dozvoljene vrednosti, značenje) dodaje se svakoj
  analizi. Isti opis koriste i interfejs (forma za izbor koraka) i MCP.

## Otvorena pitanja

- Rokovi i međukontrolne tačke.
- Da li su u obimu i Python paketi i CDM paketi (npr. GDINA).
- Ko su ciljni korisnici za evaluaciju upotrebljivosti i koliko ih je potrebno.

## Commitovi

Izdvajanje repozitorijuma, ugovor sa grafom i dnevnik (vidi istoriju
repozitorijuma za 6. 12. 2026.).
