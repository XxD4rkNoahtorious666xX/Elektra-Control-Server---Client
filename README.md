# Elektra Control Server - Client

Selvstendig klient til Elektra Control Server. Programmet har samme PySide6-grensesnitt og protokoller som den tidligere klienten, men kan bygges, installeres og oppdateres uavhengig av serveren.

## Opprett repository

Pakk ut ZIP-innholdet direkte i en ny mappe, for eksempel `Elektra-Control-Server-Client`. Opprett et tomt GitHub-repo med samme navn under `XxD4rkNoahtorious666xX`. Bruk PowerShell i den nye mappen:

```powershell
git init -b main
git add .
git commit -m "Opprett selvstendig ECS Client"
git remote add origin https://github.com/XxD4rkNoahtorious666xX/Elektra-Control-Server-Client.git
git push -u origin main
```

Husk at `.github` og `.gitignore` skal være med. Ikke kopier `dist`, `build`, `Output`, `.venv`, config.json eller tokens til GitHub.

## Kjør lokalt

Installer Python 3.12 (64-bit), Git og ved behov Visual Studio C++ Build Tools. Dobbeltklikk `Start_Client.bat` for å starte klienten. Første gang opprettes `.venv` og nødvendige pakker installeres. Nettverkstilkobling kreves ved første installasjon av bibliotekene.

For bygging: installer Inno Setup 6 eller 7 og kjør `build.bat`. Bygget kjører tester, bygger EXE med PyInstaller og lager en selvstendig installer i Output. Hvis du har en ferdig kompatibel E-Link-wheel (CPython 3.12 x64), kan du sette miljøvariabelen `ELINK_WHEEL` til den før oppstart/bygg. Ellers bygges biblioteket fra den samme kjente Git-revisjonen som ECS (`df182e4`).

## Tilkobling

- Vanlig TCP: legg inn serverens faktiske IP-adresse og TCP-port, som normalt er 12000. Standardadressen 127.0.0.1 er kun for lokal testing.
- E-Link: velg E-Link under Nettverk, og oppgi serverens E-Link-ID (standard EKS-Server) og samme Search-port som serveren (standard 25001). Hver klient må ha unik egen ID. Klientens egen TCP-port er normalt 15002. Ved flere E-Link-programmer på samme PC kan egne TCP-porter måtte endres. Bruk samme felles token hvis serveren har konfigurert et.
- Kortleser: velg COM-port eller la feltet være tomt for automatisk valg.
- MP3-opplasting bruker fremdeles vanlig TCP, også når øvrige kommandoer går via E-Link. Serveren må ha åpnet mottak i fem minutter.

Installerens E-Link-regler er avgrenset til klientens EXE, private lokalnett og standardportene (TCP 15002 og UDP 25001). Windows kan be om administratorgodkjenning; nettverksprofil endres ikke automatisk. Ved egendefinerte porter må brannmurreglene tilpasses. Bruk kun betrodd lokalnett.

## Migrering fra gammel klient

- Ny installasjon: `%LOCALAPPDATA%\Programs\Elektra\Control Server - Client`
- Nye klientdata: `%LOCALAPPDATA%\Elektra\Control Server - Client\Client\config.json`
- Ved første oppstart kopieres den gamle klientens `%LOCALAPPDATA%\Elektra\Kontoret System\Client\config.json` hvis det finnes og kan valideres. Det gamle dokumentet slettes ikke.
- Egen `palett.json` kan redigeres i installasjonsmappen. Installerens oppdateringer bevarer paletten. Om du ønsker å beholde den gamle tilpassede server-/klientpaletten, kopier den manuelt fra den gamle installasjonen.
- Ikke avinstaller gamle ECS-klienten eller slett gamle brukerdata før den nye klienten har startet og innstillingene er importert.

## GitHub Actions og Elektra Launcher

Push til main bygger en installer. Uten token kan den lastes ned som Actions-artifact `ecc-installer`. For automatisk publisering til Elektra Launcher, opprett Actions-repository-secret `ELEKTRA_PUBLISH_TOKEN` (samme navn som på serveren), med autorisert skrivetilgang til Contents i `XxD4rkNoahtorious666xX/ElektraLauncher`. Tokenet skal aldri ligge i filer.

Workflowen bruker et selvstendig publiseringsskript med samme katalogformat som den eksisterende launcheren. Første publisering oppretter klientens katalogoppføring; senere versjoner øker som standard med patch. Kjør manuelt med bump minor/major, eller start commit-meldingen med `minor:`/`major:`. Versjon, tag, SHA256, størrelse og kildecommit oppdateres først etter verifisert release-asset. De andre appenes oppføringer beholdes.

| Felt | Verdi |
|---|---|
| Program-ID | ecc |
| AppId | Elektra.ControlServer.Client |
| Programnavn | Elektra Control Server - Client |
| EXE | Elektra Control Server - Client.exe |
| Release-tag | ecc-v1.0.0 (eksempel) |
| Asset | ecc_Setup.exe |
| Kilderepo | XxD4rkNoahtorious666xX/Elektra-Control-Server-Client |

**Separasjon:** Den gamle ECS-oppføringen i Launcher (`eks`) kan fremdeles ha en ekstra client-launcher. Når den nye klienten er installert og fungerer, fjern `extra_launchers.client` fra serverens katalogoppsett/manifest og oppdater serverens installer/build slik at den bare bygger og installerer serveren. Ikke endre serverens AppId eller datafolder. Det er ikke gjort noen endring i det gamle server-repoet i denne pakken.

## Tester

```powershell
.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Testene dekker innstillinger/migrering, GUI, TCP-forespørsel og MP3-protokoll mot lokal testserver, E-Link klient-API med testdobbel og versjons-/kataloglogikk. Windows-installasjon, ekte ECS/ESP og publisering med dine credentials må verifiseres i ditt miljø.
