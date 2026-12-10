# Do zrobienia

Lista roboczych zadań Vintyla. Zrobione rzeczy przechodzą do
[CHANGELOG.md](CHANGELOG.md).

## Paczki

- [ ] **Flathub.** Flatpak jest gotowy (od 0.9.3, plik w wydaniach:
  `packaging/flatpak/io.github.cyryllo.Vintyl.yml`). Żeby był w sklepie
  Flathub: wniosek (pull request) do github.com/flathub/flathub z tym
  manifestem; robi go właściciel (konto, przegląd Flathuba). Uprawnienie
  `--device=all` (port plotera) trzeba tam uzasadnić.

## Później

- [ ] **Dopracowanie kolorów (0.9).** Uwagi po testach właściciela, gdy
  będzie na nie czas.

## W toku: plotery na GRBL / FluidNC (od 10.12.2026)

Plotery z pisakiem (i nożem wleczonym) na płytach GRBL i FluidNC, G-code.
Decyzje właściciela: **tylko USB, nic po Wi-Fi**. Kod połączenia z Kerfly
(`kerfly/core/grbl.py`, gałąź 2.0 na GitHubie; sprawdzony na laserze
GRBL 19.11.2026). Testy: właściciel ma ploter GRBL z laserem (może dorobić
serwo z pisakiem; uwaga: `M3 S…` zapala laser), znajomy ma ploter z
pisakiem.

- [x] **1. Koder G-code i plik `.gcode`.** Pola profilu `tool_up`,
  `tool_down`, `tool_delay_s`, `gcode_start`, `gcode_end`; dwa wbudowane
  profile (serwo M3/M5, oś Z); Start i test noża mówią, że wysyłanie
  będzie później.
- [x] **2. Połączenie** (`core/grbl.py` z Kerfly): powitanie Grbl/FluidNC,
  `$$`, ostrzeżenie o `$32=1` przy serwie na wyjściu wrzeciona, błędy i
  alarmy po ludzku, liczenie znaków, koniec zadania przez `G4 P0.01` i
  `Idle`, Stop (`!`, reset dopiero w `Hold:0`, pisak w górę), błąd w
  linii zatrzymuje maszynę; udawana płyta `tests/fake_grbl.py`.
- [x] **3. Start i Stop w oknie**: wysyłanie przez `core/grbl.py` w wątku
  (`GrblSendWorker`), połączenie trzymane między zadaniami (ponowne
  otwarcie portu restartuje Arduino), ostrzeżenia płyty (`$32`) i alarm
  blokują start, kolejny kolor po `Idle`, lista „sprawdź” w wersji dla
  stołu. Blokada z kroku 1 usunięta.
- [x] **4. Okno ustawień plotera**: karta „Pisak i nóż (G-code)” z
  wzorami (serwo M3/M5, oś Z, serwo/elektromagnes na Z w FluidNC,
  elektromagnes M8/M9, własne), pauza, polecenia na początek i koniec;
  pola HPGL/DMPL schowane; zmiana na G-code ustawia port szeregowy,
  115200 i oś Z (nie serwo: M3 zapala laser); „Zapisz .gcode/.dmpl”.
- [x] **5. Sterowanie maszyną**: okno „Sterowanie ploterem” (przycisk w
  panelu maszyny przy profilu G-code): Połącz/Rozłącz, stan i pozycja od
  zera, Bazuj `$H`, Odblokuj `$X`, strzałki jak na ekranie (krok 0,1–50 mm,
  prędkość), „Zero tutaj” (`G10 L20 P1 X0 Y0`), „Na zero”, pisak w górę /
  w dół; każde polecenie w osobnym wątku, nic w trakcie zadania.
- [x] **6.** Dokumentacja (README, instrukcja EN/PL, strona, zrzuty
  `gcode-settings.png`, `plotter-control.png`), wydanie 0.9.7. FluidNC
  `rc_servo` sprawdzone w bdring/fluidnc-config-files (serwo = motor0 osi
  Z, zakres = `max_travel_mm`); `solenoid` niesprawdzony (wiki
  nieosiągalne 10.12.2026).
- [ ] **Po testach na maszynie** (właściciel: laser GRBL + serwo; znajomy:
  ploter z pisakiem): poprawić wartości startowe profili, opisać wynik.

## Bardzo później: kolejne style obrazu

Na razie wystarczą: fale, spirala, kreskowanie, szkic (1 albo 2 kolory),
szkic liniami, półton (decyzja właściciela 4.12.2026). Wzór: style
DrawingBotV3 (docs.drawingbotv3.com/en/latest/pfms.html, GPL-3; algorytmy
po swojemu, w czystym Pythonie). Próbki zrobione 4.12.2026:

- [ ] **Linie płynące** (ich „Streamlines”): linie wzdłuż kierunku krawędzi
  (tensor struktury z gradientu Sobela, wygładzony ~3 mm), rozstaw
  0,55–3 mm zależnie od ciemności, start z siatki punktów od
  najciemniejszych, linia kończy się przy innej linii albo na jasnym.
  Na zdjęciu wygląda jak rycina (najlepiej); na komiksie czarne plamy
  wychodzą za rzadko. Liczenie 4–7 s.
- [ ] **Voronoi (kropkowanie)**: punkty losowane według ciemności, kilka
  przebiegów Lloyda ważonych ciemnością, kropka = małe kółko. Ładne, ale
  każda kropka to podniesienie pisaka (np. 4700 na obrazek 150 mm).
- [ ] **Mozaika**: prostokąty (podział jak w drzewie) wypełnione różnymi
  stylami (kreskowanie, fale, szkic liniami). Efekt zaskakujący, ale
  chaotyczny.

Odrzucone, nie proponować: jedna ciągła linia (TSP), Sketch Curves, Sketch
Squares, Sketch Sweeping Curves, linie środkiem (centerline).

## Na koniec

- [ ] **Wersja 1.0**, kiedy właściciel uzna, że program jest gotowy.
