[English](operations.md) · **Magyar**

# Üzemeltetés

Az üzemeltetési modell összefoglalása: célértékek, mentés, helyreállítás, magas rendelkezésre állás és incidenskezelés.

## Szolgáltatásszint-célok

Az SLO-dokumentum az alábbi célokat rögzíti:

| Cél | Érték |
| --- | --- |
| Rendelkezésreállási SLO | 99,5% havi rendelkezésre állás |
| Hibakeret (error budget) | Havonta kb. 3,6 óra |
| RPO (legnagyobb adatvesztés) | 24 óra |
| RTO (leghosszabb helyreállítási idő) | 4 óra |

Az incidenskezelési runbookok észlelési és javítási célokat is meghatároznak:

| Cél | Érték | Alap |
| --- | --- | --- |
| MTTD | 5 perc | Állapotellenőrzések és monitoring-riasztások |
| MTTR | 30 perc | Egyetlen szolgáltatást érintő hibák, például az API vagy a Redis újraindítása |

A célokat negyedévente vagy jelentős architekturális változás után felülvizsgálják. A telepítési modellt vagy a mentési stratégiát érintő változások ADR-ként kerülnek rögzítésre.

## Monitoring és riasztások

- Az API liveness és readiness végpontot biztosít. A readiness a titoktár állapotát is tartalmazza.
- A Prometheus riasztási szabályai három esetet fednek le: egy ütemezés legutóbbi sikeres mentése régebbi, mint az ütemezés intervalluma plusz egy türelmi idő; a PostgreSQL, a Redis vagy az OpenBao két percnél tovább nem érhető el az orchestratorból; az API 5xx-aránya öt perc alatt meghaladja az 1%-ot.
- A havi hibakeret-felhasználást egy üzemeltetési visszatekintő megbeszélés értékeli.

## Mentések

- Az ütemezett mentések jobként futnak az orchestratorban, és resticcel, titkosítva íródnak ki.
- Napi ütemezések mentik az orchestrator adatbázisát, az infrastruktúra-állapotot és a titoktárat.
- További mentéstípusok fedik le a VM-pillanatképeket, a szolgáltatásadatokat és az alkalmazásspecifikus mentéseket.
- Egy napi takarító job az egyes ütemezések megőrzési ideje szerint (alapértelmezés: 28 nap) törli a régi pillanatképeket.
- Jobkezelők léteznek a mentések ellenőrzésére, a visszaállítási gyakorlatokra, az integritási jelentésekre és a replikációra is.

## Időponthoz kötött visszaállítás (PITR)

Az orchestrator adatbázisa támogatja az időponthoz kötött visszaállítást:

- Heti alapmentés `pg_basebackup` segítségével.
- Folyamatos WAL-archiválás egy dedikált kötetre. Az archívum minden alapmentés-pillanatképben benne van.
- Visszaállítás: az API leállítása, az alapmentés-pillanatkép visszaállítása, a helyreállítási célidőpont beállítása, a PostgreSQL elindítása, a WAL visszajátszása és az előléptetés kivárása, majd a stack újraindítása.

A PITR csak az orchestrator saját adatbázisára vonatkozik. A szolgáltatás-VM-ek adatait a VM-pillanatképek, a szolgáltatásadat-mentések és az alkalmazásspecifikus mentések védik.

## Adatbázis-migrációk

- A sémaváltozások Prisma-migrációk. A konténer belépési pontja a szerver indulása előtt alkalmazza a függőben lévő migrációkat.
- A Prisma nem készít visszafelé irányuló (down) migrációt, ezért minden migrációhoz kézzel írt visszaállító szkript kell, amelyet kiadás előtt staging környezetben tesztelnek.
- A CI minden migrációt alkalmaz egy eldobható adatbázison, és ellenőrzi, hogy az eredmény egyezik-e a sémával.
- A már alkalmazott migrációkat soha nem szerkesztik; a változások új migrációkba kerülnek.

## Magas rendelkezésre állás

- Az alapkonfiguráció egyetlen VM-en futó compose stack (ADR-004).
- Egy HA compose kiegészítés kettő vagy több API- és webes replikát futtat egy nginx terheléselosztó mögött. Az API-replikák állapotmentesek, a BullMQ jobzárolásai pedig megakadályozzák, hogy két replika ugyanazt a jobot futtassa.
- Éles környezetben a PostgreSQL és a Redis külön adattár-VM-eken fut. Több csomópontos Redis-fürt van telepítve.

## Incidenskezelés

**Súlyossági szintek**

| Szint | Jelentés |
| --- | --- |
| SEV-1 | Teljes elérhetetlenség vagy adatvesztés veszélye |
| SEV-2 | Jelentős funkció romlása |
| SEV-3 | Kisebb romlás vagy biztonsági vizsgálat |

**Folyamat:** észlelés (readiness-ellenőrzések, riasztások, felhasználói bejelentések), osztályozás és súlyossági szint hozzárendelése, kommunikáció az incidenscsatornán, előbb a hatás mérséklése, utána a vizsgálat, végül a megoldás. A SEV-1 és SEV-2 incidensekhez 48 órán belül utólagos elemzés (post-mortem) készül.

**Runbookok a következőkhöz:**

- adatbázis-sérülés, helyreállítás PITR-rel
- az orchestrator VM teljes elvesztése, újraépítés mentésekből
- a titoktár feloldásának (unseal) sikertelensége
- kompromittált adminisztrátori fiók
- sikertelen migráció
- gyanús API-tevékenység, vizsgálat az auditnapló alapján

**Gyakorlatok:** legalább negyedévente asztali (tabletop) vagy staging gyakorlat az adatbázis időponthoz kötött visszaállítására, a mentésből történő teljes újraépítésre és a titoktár feloldására. A runbookokat minden gyakorlat vagy valódi incidens után frissítik.

## Hozzáférési modell

- A nyilvános webes felületek csak Cloudflare Tunnelen keresztül, MFA-t kérő Cloudflare Access mögött érhetők el. A hálózat peremén nincs nyitott bejövő port.
- A belső szolgáltatások csak VPN-en vagy jump hoston keresztüli SSH-val érhetők el.
- Az SSH csak kulcsos hitelesítést fogad el.
