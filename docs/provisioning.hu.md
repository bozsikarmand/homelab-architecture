[English](provisioning.md) · **Magyar**

# Példányok létrehozása (provisioning)

Ez a dokumentum a provisioning három szintjét tárgyalja:

1. **Szolgáltatás telepítése:** hogyan lesz egy katalógusbeli szolgáltatásból futó VM (megvalósítva).
2. **Teljes stack telepítése:** hogyan áll fel egy teljes környezet egy üres hypervisoron (üzemeltetői szkriptekként megvalósítva).
3. **Titkok kezdeti betöltése termékméretben:** hogyan kapják meg az új ügyfélpéldányok az első titkaikat (ADR-006, állapot: javasolt).

## 1. Szolgáltatás telepítése

Egy szolgáltatást a katalógusban egy YAML-definíció ír le: a telepítési űrlapon megjelenő változók, az erőforrásigény, a függőségek, a futtatandó OpenTofu-modul, a rögzítendő kimenetek és a telepítés utáni műveletek. A jelszóként jelölt űrlapmezők a titoktárba kerülnek, és ha a definíció kéri, a rendszer generálja őket.

Amikor a felhasználó jóváhagy egy telepítést, az API létrehoz egy jobot, és egy worker a következő lépéseket futtatja:

1. Dedikált OpenTofu-munkaterület előkészítése a szervezet és a szolgáltatás számára, az állapottár, a provider-konfiguráció és egy ideiglenes SSH-kulcspár.
2. A szolgáltatás tényleges konfigurációjának feloldása (globális és szervezeti alapértékek, függőségek).
3. Az OpenTofu-változók összeállítása és kiírása JSON-ként. HCL helyett azért JSON, hogy a felhasználótól érkező szövegek ne injektálhassanak konfigurációt.
4. `init` és `apply` futtatása a Proxmox API ellen. A VM cloud-inittel indul.
5. A provider hitelesítőadat-fájljainak eltávolítása a munkaterületről, amint az OpenTofu végzett.
6. A kimenetek beolvasása, a VM címének és azonosítójának mentése a szolgáltatásrekordba.
7. A generált hitelesítő adatok begyűjtése SSH-n és tárolásuk a titokkezelő háttértárban.
8. A telepítés utáni hookok futtatása: a titokagent telepítése, ahol releváns, dinamikus adatbázis-hitelesítő adatok regisztrálása, Keycloak-, OpenBao- vagy Traefik-integráció beállítása, ha ezek a szolgáltatások telepítve vannak, valamint Cloudflare DNS-rekord és tunnel ingress létrehozása.
9. Az ideiglenes SSH-kulcspár megsemmisítése.

Két alternatív út is van: egy meglévő VM átvétele újralétrehozás nélkül, illetve egy szolgáltatás konténerként való telepítése egy közös konténerhosztra.

```mermaid
sequenceDiagram
    autonumber
    actor U as Üzemeltető
    participant W as Webes felület
    participant A as API
    participant Q as Redis-sor
    participant J as Job worker
    participant T as OpenTofu
    participant P as Proxmox
    participant V as Szolgáltatás-VM
    participant S as Titoktár
    participant C as Cloudflare

    U->>W: Szolgáltatás kiválasztása, telepítési űrlap kitöltése
    W->>A: Telepítés létrehozása
    A->>Q: Job sorba állítása
    Q->>J: Job kézbesítése
    J->>J: Munkaterület és ideiglenes SSH-kulcs előkészítése
    J->>T: Változók írása (JSON), init, apply
    T->>P: VM létrehozása modulból
    P->>V: Indítás cloud-inittel
    V->>V: Agent-felhasználó és könyvtárak létrehozása, agent bináris telepítése
    T-->>J: Kimenetek (cím, VM-azonosító)
    J->>J: Provider hitelesítőadat-fájlok törlése
    J->>V: SSH: generált hitelesítő adatok begyűjtése
    J->>S: Szolgáltatás-hitelesítő adatok tárolása
    J->>V: SSH: agent-hitelesítő adatok és konfiguráció átadása
    V->>S: Az agent hitelesít, olvassa a saját titkait
    J->>C: DNS-rekord és tunnel ingress
    J->>J: Ideiglenes SSH-kulcs megsemmisítése
    J-->>W: Előrehaladás és naplók WebSocketen
```

**Hogyan jut el az agent hitelesítő adata a VM-re.** A cloud-inittel előkészített moduloknál a cloud-init csak felkészíti a VM-et a titokagentre (rendszerfelhasználó, könyvtárak és a bináris). Az agent hitelesítő adatát és konfigurációját ezután a telepítőmotor SSH-n juttatja el a már futó VM-re, így ez a hitelesítő adat nem kerül a hypervisor cloud-init user datájába és az OpenTofu-állapotba sem. Egyes szolgáltatásmodulok ehelyett az OpenTofu futása közben telepítik az agentet.

## 2. Teljes stack telepítése

Egy teljes környezetet egy üzemeltetői szkript telepít egy munkaállomásról:

1. A szkript ideiglenes bootstrap VM-et hoz létre a hypervisoron.
2. Szinkronizálja az infrastruktúramodulok repositoryját és az orchestrator repositoryját a bootstrap VM-re.
3. A bootstrap VM a telepítési fázisokat szintekre bontott párhuzamos kötegekben futtatja (először az alapok, majd a verziókezelő stack, végül az ezekre épülő komponensek). Egy sikertelen fázis leállítja a későbbi szinteket.
4. Az OpenTofu-munkaterületek állapota a munkaállomáson lévő titkosított restic repositoryba kerül mentésre.
5. A végén a bootstrap VM megsemmisül.

Egy CI-kapu ellenőrzi, hogy a deklarált fázisgráf egyezik-e a fázisfüggvényekkel, és a teljes láncot próbafuttatási (dry-run) módban futtatja, minden távoli műveletet csonkolva (stub).

**Opcionális telepítéskori lemeztitkosítás (ADR-005).** A VM-ek választhatják a teljes lemeztitkosítást. Egy ilyen VM leállított állapotban, virtuális TPM-mel jön létre, az operációs rendszer telepítője egy kickstart fájl alapján LUKS-ra telepíti, majd véglegesítés következik: a titkosítás ellenőrzése, a rendszerindítási sorrend lemezre állítása, a jelmondatot hordozó telepítőmédia törlése, a felügyelet nélküli újraindulás igazolása és a helyreállítási kulcs letétbe helyezése a titoktárban. A szolgáltatásonkénti cloud-init folyamat nem változik.

## 3. Titkok kezdeti betöltése termékméretben (ADR-006, javasolt)

Az ADR-006 egy jövőbeli, több ügyfeles modellel foglalkozik. **Javasolt, nincs megvalósítva.** A már létező részek külön jelölve vannak.

Már megvan:

- A példányonkénti titkok (a titoktár root és unseal anyaga, adatbázisjelszavak, tokenaláíró titkok, lemez-helyreállítási kulcsok, CI-változók) minden telepítési ciklusban az adott példányon belül jönnek létre.
- A bérlőnkénti titkok szervezetenként, a példányon belül, a példány saját titokkezelő háttértárában vannak.
- A titkok rotációja egyetlen életciklust követ: a régi hitelesítő adat előzetes ellenőrzése, generálás, ellenőrzés a valódi felhasználó komponensen, szétosztás, visszavonás, utólagos ellenőrzés.

Javasolt:

- **Határszabály:** a példány titkai soha nem hagyják el a példány bizalmi határát. Az üzemeltető jelszókezelője csak az üzemeltetői hidegindításhoz szükséges anyagot tárolja.
- **Háttértár-mátrix:** az OpenBao, az Infisical és a Bitwarden Secrets Manager egymás mellett támogatott marad, egyetlen tárolási és lekérési szerződés mögött.
- **A profil, hosztolt példányok:** egy provisioning pipeline a választott háttértár API-ján keresztül létrehozza a példányonkénti projektet és elemeket, generálja a kezdeti titkokat, feltölti velük a példányt, és szűkített tokent ad a munkaállomásnak. Nincs kézi lépés.
- **B profil, helyszíni (on-premises) példányok:** a példány első indításkor maga generálja az összes titkát. A munkaállomás egyszeri csatornán, harmadik fél nélkül kapja meg őket, például ügyfelenként egy titkosított fájlban. A kezdeti betöltés után a példány saját tára a hiteles forrás.

```mermaid
sequenceDiagram
    autonumber
    participant O as Üzemeltetői munkaállomás
    participant B as Üzemeltetői titokkezelő háttértár
    participant I as Új példány
    participant IS as A példány titoktára

    rect rgb(235, 242, 250)
    Note over O,IS: A profil, hosztolt (javasolt)
    O->>B: Példányonkénti projekt létrehozása API-n
    O->>O: A példány kezdeti titkainak generálása
    O->>I: A példány feltöltése
    I->>IS: A példány titkai helyben tárolva
    B-->>O: Szűkített token ehhez a példányhoz
    end

    rect rgb(245, 245, 235)
    Note over O,IS: B profil, helyszíni (javasolt)
    I->>IS: Minden titok generálása első indításkor
    I-->>O: Egyszeri, lezárt átadás, harmadik fél nélkül
    O->>O: Csak a vészhelyzeti (break-glass) anyag megtartása
    end
```

Az ADR-ben rögzített nyitott kérdések: a példányonkénti titoktár költsége nagy léptékben, a példányonkénti projektek felépítése az üzemeltetői háttértárban, valamint a vészhelyzeti (break-glass) hozzáférés kezelhetősége a helyszíni ügyfeleknél.
