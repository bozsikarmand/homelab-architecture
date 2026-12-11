[English](decisions.md) · **Magyar**

# Architektúra-döntések

A projekt architektúra-döntési rekordokat (ADR) vezet. Az alábbi szakaszok mindegyike egy ADR-t foglal össze három részben. Az állapotértékek az ADR-naplót követik.

| ADR | Cím | Állapot |
| --- | --- | --- |
| ADR-001 | Hitelesítési modell | Elfogadva |
| ADR-002 | Titoktárolás | Elfogadva |
| ADR-003 | Több bérlő (multi-tenancy) | Elfogadva |
| ADR-004 | Telepítési architektúra | Elfogadva |
| ADR-005 | VM-enkénti lemeztitkosítás | Elfogadva (átdolgozva) |
| ADR-006 | Titkok kezdeti betöltése új példányoknál | Javasolt |

## ADR-001: Hitelesítési modell

**Kontextus.** A rendszernek olyan helyi adminisztrátorra van szüksége, amely akkor is működik, ha az egyszeri bejelentkezés (SSO) rosszul van beállítva, ugyanakkor vállalati SSO-ra is szükség van. Az SSO-felhasználókhoz nem szabad hosszú élettartamú jelszót tárolnia, a helyi fiókoknál támogatnia kell az MFA-t, és rövid élettartamú hozzáférési tokeneket kell használnia, cserélődő frissítő tokenekkel.

**Döntés.** Két mód, amelyek ugyanolyan munkamenettel végződnek. A helyi fiókok argon2 jelszóhash-t és opcionális TOTP-t használnak. Az SSO-felhasználók Keycloakon (OIDC) keresztül lépnek be, és a rendszer létrehozza vagy összekapcsolja őket egy helyi felhasználói rekorddal. Mindkét típus httpOnly sütikben kapja a hozzáférési tokent, a frissítő tokenek hash-elve kerülnek a PostgreSQL-be. Az MFA külön lépés: a jelszó ellenőrzése után a felhasználó korlátozott tokent kap, amely csak az MFA-ellenőrző végpontot éri el.

**Következmény.** A helyi hitelesítő adatok megmaradnak, de sebességkorlátozás, kiszivárgott jelszavak elleni ellenőrzés és a szervezetek által kötelezővé tehető MFA védi őket. Mivel az SSO-felhasználók összekapcsolása ellenőrzött e-mail-cím alapján történik, az identitásszolgáltatónak garantálnia kell az e-mail-címek hitelességét. A sütik miatt a tokenek nem kerülnek URL-ekbe és naplókba.

## ADR-002: Titoktárolás

**Kontextus.** A rendszer adatbázisjelszavakat, API-tokeneket, TLS-kulcsokat és felhőszolgáltatói hitelesítő adatokat kezel. Egyszerű környezeti fájlok vagy titkosítatlan adatbázisoszlopok esetén egyetlen kompromittálódás teljes veszteséggel járna. A tárnak tároláskor titkosítania kell, támogatnia kell a szűkített hozzáférést, és felhőfüggőségek nélkül kell futnia.

**Döntés.** A futásidejű titkok OpenBao KV v2-ben vannak. Az orchestrator szűkített tokent használ, soha nem a root tokent, és első használatkor automatikusan szűkíti a jogosultságait. Minden szolgáltatás-VM saját AppRole-t kap, amely csak a saját útvonalát olvashatja. Az adatbázisban tárolt érzékeny konfigurációs értékeket OpenBao Transit titkosítja.

**Következmény.** A titoktár rendelkezésre állása függőséggé válik, ezért a readiness probe ellenőrzi. Egy korábbi statikus titkosítókulcs teljesen kikerült; a maradék kezdeti (bootstrap) titkokat konténer-titokfájlok biztosítják. A hozzáférések naplózását és a rotációs szabályokat OpenBao policyk és audit device-ok kezelik. Részletek: [secrets.hu.md](secrets.hu.md).

## ADR-003: Több bérlő (multi-tenancy)

**Kontextus.** A platform egyetlen adminisztrátorral indult. Több szervezet kiszolgálásához szervezetenkénti adatelkülönítés, szerepkör-alapú hozzáférés-szabályozás, valamint a route-okban és a jobkezelőkben egyformán alkalmazott jogosultságkezelés kell.

**Döntés.** Egyetlen közös adatbázis, soronkénti szervezeti hatókörrel. Minden szervezethez kötött tábla szervezeti idegen kulcsot tartalmaz. Újrahasznosítható middleware oldja fel az aktív szervezetet és szerepkört (owner, admin, member, viewer). A tömeges műveletek minden hivatkozott erőforrást ellenőriznek. A platformadminisztrátorok a globális konfigurációt kezelik, de szervezeti adatot csak az aktív szervezetükön belül látnak. Egy repository-réteg központosítja a lekérdezéseket.

**Következmény.** Az elkülönítést az alkalmazásréteg kényszeríti ki, middleware, repository-segédfüggvények és jogosultsági tesztek támogatásával, és gondos lekérdezés-ellenőrzést igényel. Egyetlen adatbázissal az üzemeltetés egyszerű marad. Ha az elkülönítési igények nőnek, a bérlőnkénti adatbázis vagy bérlőnkénti séma továbbra is lehetőség.

## ADR-004: Telepítési architektúra

**Kontextus.** Az orchestrator személyes használatra készült, egyetlen VM-en futó compose stackként indult. Az éles használathoz és egy későbbi magas rendelkezésre állású változathoz dokumentált, reprodukálható architektúra kellett.

**Döntés.** Az egyetlen VM-en futó compose stack a támogatott éles alapkonfiguráció. Egy cél-HA-architektúra is dokumentálva van: replikált PostgreSQL, Redis Sentinel vagy Cluster, több állapotmentes API-példány terheléselosztó mögött, közös állapot a Redisben és zárolást támogató távoli infrastruktúra-állapottár. Az image-ek digest szerint rögzítettek, és ellenőrzőösszeggel ellenőrzött OpenTofu-binárissal épülnek. A CI lintet, típusellenőrzést, unit teszteket, SBOM-generálást, konténerépítést és biztonsági szkenneléseket futtat.

**Következmény.** Az üzemeltetők ma egy VM-re telepíthetnek, és ismerik a migrációs útvonalat. A vízszintes skálázás előtt a maradék memóriabeli állapotot át kell vinni a Redisbe, csapatmunkához pedig a helyi infrastruktúra-állapotot távoli háttértárba kell költöztetni.

## ADR-005: VM-enkénti lemeztitkosítás

**Kontextus.** A hypervisoron a VM-lemezek közönséges kötetek, így bárki, aki hozzáfér a host tárolójához vagy annak mentéseihez, offline olvashatja őket. A fenyegetési modell a kompromittált hostot és a tároló vagy a mentések kiszivárgását is lefedi. A VM-eknek felügyelet nélkül kell újraindulniuk, ezért a minden indításkor megadandó jelmondat nem elfogadható.

**Döntés.** Választható, VM-enkénti teljes lemeztitkosítás LUKS2-vel, amelyet egy VM-enkénti virtuális TPM automatikusan felold. Az első változat a futó VM-eket a létrehozás után alakította át. Ezt telepítéskori titkosításra dolgozták át: az operációs rendszer telepítője egy kickstart fájl alapján LUKS-ra telepíti a VM-et, majd egy véglegesítő lépés ellenőrzi a titkosítást, átállítja a rendszerindítási sorrendet, törli a jelmondatot tartalmazó telepítőmédiát, igazolja a felügyelet nélküli újraindulást, és egy véletlenszerű helyreállítási jelmondatot letétbe helyez a titoktárban. Az átdolgozás oka az volt, hogy az átalakításos megközelítés egy kézzel épített rendszerindítási láncban folyamatosan újabb hibákat hozott felszínre, a telepítős út viszont a szabványos, kipróbált megoldás.

**Következmény.** A kickstartos telepítés VM-enként tovább tart, mint az átalakítás. A vendégen belüli mentéseket ez nem érinti. A titkosított lemezek host szintű pillanatképei titkosított adatot tartalmaznak, és a visszaállításukhoz a hozzájuk tartozó virtuális TPM-állapot is kell. A megszüntetési folyamatok a TPM-állapotot a lemezekkel együtt törlik. A host szintű tárolótitkosítás külön, későbbi lépés.

## ADR-006: Titkok kezdeti betöltése új példányoknál (javasolt)

**Kontextus.** A projekt több ügyfeles modell felé halad, hosztolt és helyszíni (on-premises) példányokkal. A titkok kézi felvétele az üzemeltető jelszókezelőjén keresztül nem skálázható, a helyszíni ügyfelek pedig nem fogadhatják el, hogy a kezdeti titkaik a szállító felhőbeli jelszókezelőjén haladjanak át. A példányonkénti titkok már most is az egyes példányokon belül jönnek létre.

**Döntés (javasolt).** A példány titkai soha nem hagyják el a példány bizalmi határát. Több titokkezelő háttértár marad egymás mellett támogatott. A hosztolt példányok programozottan, a választott háttértár API-ján keresztül, kézi lépések nélkül jönnek létre. A helyszíni példányok első indításkor generálják a titkaikat, és egyszer adják át őket, harmadik fél bevonása nélkül. Minden új titokosztály a szabványos rotációs életciklust követi: előzetes ellenőrzés, generálás, ellenőrzés, szétosztás, visszavonás, utólagos ellenőrzés.

**Következmény.** Különálló változtatások építési listája (a hosztolt provisioning pipeline, a lezárt helyszíni kezdeti betöltés, példányonkénti paraméterek a rotációs komponensekhez). A meglévő homelab üzemeltetői folyamat marad a referencia-megvalósítás. Nyitott kérdés, hogyan futtatható nagy léptékben példányonként egy titoktár. Részletek: [provisioning.hu.md](provisioning.hu.md).
