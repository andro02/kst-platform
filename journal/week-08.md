# Nedelja 8 (28. 12. 2026.–3. 1. 2027.): alati u kontejnerima

## Plan za nedelju

| Šta | Zašto |
|---|---|
| **Alati u kontejnerima:** dogovor kako se alat opisuje i pokreće, šabloni i uputstvo | da se nova analiza doda što lakše, bez menjanja platforme |
| **DINA preko Q-matrica** kao prvi takav alat | srodni psihometrijski okvir iz specifikacije, i provera da dogovor radi |
| **Evaluacija upotrebljivosti:** materijali usklađeni sa novim verzijama stranica, pa sesije | treći deo specifikacije |

## Urađeno

### Alati u kontejnerima

- Analiza sada može da živi u svom kontejneru, sa svojim jezikom, paketima i
  verzijama. Platforma joj postavlja dva zahteva: „opiši se“ i „pokreni“. Iz
  opisa sami nastaju stavka u katalogu, forma za parametre, provera toka, API
  i MCP alat, isto kao za analize koje su u samoj platformi.
- Autor alata piše `tool.json` i skriptu. Server (`tools/serve.py`) je gotov i
  ne menja se. Postoje šabloni za Python i R i uputstvo (`tools/README.md`), a
  komanda `python -m ksplatform tool <adresa>` proverava da li platforma može
  da koristi alat i kaže šta ne valja.
- Alat koji ne radi ili je pogrešno opisan izostavlja se iz kataloga, a na
  stranici piše zašto. Ostatak platforme radi dalje.
- **Paketi kst, DAKS, pks i learning_spaces su takođe prebačeni u svoje
  kontejnere** (28. 12), pa je sada svaki paket alat i postoji samo jedan način
  da se analiza doda. Slika platforme više nema R.
- Provera selidbe: katalog i 52 pokretanja (sve analize, svi izbori parametara,
  dva skupa podataka) isti su pre i posle. Testovi projekta grafa znanja prolaze
  bez izmena.
- **Granice brzine** (28. 12). Pri probi na 20 zadataka IITA iz paketa DAKS nije
  završila ni za 9 minuta. Za 8 zadataka traje 5 s, za 10 zadataka 27 s, a za 12
  dva minuta. `learning_spaces` daje isti rezultat za 20 zadataka za 2 s. Zato
  DAKS sada odbija više od 12 zadataka i kaže šta da se koristi, a
  `kst.validate` iznad 16 izostavlja jednu meru koja prolazi kroz sve podskupove.
- Bez Dockera platforma iste foldere pokreće direktno na računaru, pa testovi i
  razvoj ne traže kontejnere.

### Pokretanja u pozadini (28. 12)

- Stranica više ne čeka kraj analize. Pokretanje ide u red, a izvršava ga
  poseban servis (`worker`), do tri odjednom. Red je u bazi, pa se ništa ne
  gubi kad se servis restartuje: prekinuto pokretanje kreće ispočetka.
- Stanja su vidljiva uživo: na čekanju, izvršava se (koji korak i koliko dugo),
  uspelo, palo. Rezultati završenih koraka se vide i dok ostali traju.
- U meniju pored **Runs** stoji tačka dok nešto radi i broj novih završenih
  pokretanja, a na ostalim stranicama se pojavi kratko obaveštenje.
- API i dalje čeka rezultat ako se ne traži drugačije, pa MCP i graf znanja
  rade bez izmena. Provereno i na PostgreSQL-u, sa gašenjem servisa usred rada.

### DINA model i Q-matrice

- Prvi alat je R paket CDM sa modelima DINA i DINO. Iz Q-matrice i odgovora
  procenjuje koje je veštine svaki učenik savladao. Dosadašnje procene govore
  koje zadatke učenik može da reši, a ova koje veštine stoje iza toga.
- Q-matrica je nova vrsta podataka: otprema se kao CSV ili Excel, ili se uzima
  iz grafa znanja. Od 13 Q-matrica u grafu može da se uzme 12; jedna ima
  nepoznato polje, a model traži sva.
- Verovatnoća oko 50 % ne znači da je veština napola savladana, nego da
  odgovori o njoj ne govore ništa. Zato na stranici piše „unsure“.
- Dodat je primer sa stvarnim podacima: test oduzimanja razlomaka, 536 učenika,
  20 zadataka i 8 veština (podaci iz paketa CDM).
- Provera: na simuliranim podacima sa poznatim veštinama model pogađa preko
  90 % veština, a na podacima iz paketa daje iste vrednosti kao direktan poziv
  funkcije `din`.
- Dokument o objedinjavanju paketa ima novo poglavlje o tome
  (`docs/package-integration.md`, poglavlje 7).
