# Nedelja 3 (23–29. 11. 2026.): dokumentovanje i izveštaj profesoru

## Urađeno

- Za sve četiri analize su opisani tačni ulazi i izlazi: oblik podataka,
  značenje svakog polja i primer na simuliranim podacima (200 ispitanika,
  4 stavke, lanac a → b → c, stavka d nezavisna).
- Napravljen je pregled kategorija u kojima više paketa odgovara na isto
  pitanje, kao osnova za izbor paketa u interfejsu:

  | Pitanje korisnika | Paketi |
  |---|---|
  | izvedi strukturu iz podataka | DAKS `iita`, pks `ita`, Python `learning_spaces` |
  | napravi strukturu iz relacije | kst `kspace`, DAKS `imp2state` |
  | proceni učenike | kst `kassess`, pks (BLIM) |
  | šta učenik može da uči sledeće | kst `kfringe_outer`/`kfringe_inner`, pks `getKFringe` |
  | simuliraj podatke | DAKS `simu`, pks `simulate` |

  Razlikuju se dva slučaja: isti posao sa istim rezultatom (npr. `imp2state`
  i `kspace`, gde je to i provera integracije) i isto pitanje sa različitim
  metodom (npr. IITA i ITA), gde poređenje rezultata ima vrednost samo po sebi.
- Poslat je izveštaj profesoru o dosadašnjem radu (27. 11.).

## Commitovi

Nema novih commitova. Planirana procena učenika (`kassess`) pomerena je za
narednu nedelju.
