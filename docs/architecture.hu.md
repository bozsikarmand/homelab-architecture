[English](architecture.md) · **Magyar**

# Architektúra

Ez a dokumentum az orchestrator komponenseit és azok kommunikációját írja le. A támogatott éles alapkonfigurációt és a magas rendelkezésre állású (HA) kiegészítést tárgyalja.

## Komponensek

| Komponens | Szerep |
| --- | --- |
| Webes felület | Vite-tal épített React egyoldalas alkalmazás (SPA). Irányítópult, szerverkezelés, szolgáltatáspiac, jobelőzmények és naplók, beállítások. A telepítési űrlapok a szolgáltatáskatalógus sémáiból jönnek létre. Három nyelvi változat: angol, magyar magázó és magyar tegező. |
| API | TypeScriptben írt Express-alkalmazás. REST végpontok, WebSocket az élő jobállapothoz, kérésvalidálás Zoddal, auditnapló a biztonsági szempontból lényeges műveletekhez, OpenAPI-leírás. |
| Job workerek | Az API folyamatán belül futó BullMQ workerek. Ezek végzik a telepítést, a megszüntetést, az indítást és leállítást, a szerverek átvételét és megerősítését (hardening), a mentéseket és visszaállítási gyakorlatokat, a titok- és kulcscserét, a szkenneléseket és más ütemezett feladatokat. |
| PostgreSQL | Az elsődleges adattár: felhasználók, szervezetek, szerverek, szolgáltatások, jobok, beállítások, auditnapló. Prismán keresztül érhető el. A sémaváltozások Prisma-migrációk. |
| Redis | Jobsor a BullMQ számára és közös állapot az API-replikák között. |
| OpenBao | Titoktár. A KV v2 a szolgáltatás- és platformtitkokat tárolja. A Transit titkosítja a PostgreSQL-ben tárolt érzékeny konfigurációs értékeket. |
| Keycloak | Identitásszolgáltató az OIDC-bejelentkezéshez, a helyi kezdeti (bootstrap) fiókok mellett. |
| Proxmox VE | Hypervisor. Az API OpenTofu-modulokon és a Proxmox API-n keresztül vezérli. |
| Szolgáltatáskatalógus | Deklaratív szolgáltatásdefiníciók csomagja (mindegyik egy YAML és egy opcionális OpenTofu-modul), valamint egy alkalmazáskatalógus. |
| Ansible playbookok | Megerősítő (hardening) playbookok a hypervisor hosthoz és a vendég operációs rendszerhez. |
| Cloudflare | DNS-rekordok, tunnel ingress és Access-alkalmazások, amelyeket az API a telepítések után állít be. |

Az API forráskódja Proxmox, Hetzner, DigitalOcean és bare-metal szerverek számára is tartalmaz provider modulokat, egy közös provider registry mögött.

## Kommunikáció

```mermaid
flowchart TB
    browser([Böngésző])
    subgraph edge[Bejövő forgalom]
        tunnel[Cloudflare Tunnel<br/>és Access]
        proxy[Reverse proxy]
    end
    subgraph stack[Orchestrator compose stack]
        web[Webes konténer]
        api[API-konténer<br/>routes, services, repositories]
        workers[BullMQ workerek<br/>az API folyamatában]
    end
    pg[(PostgreSQL)]
    redis[(Redis)]
    bao[OpenBao]
    kc[Keycloak]
    tofu[OpenTofu munkaterületek]
    pve[Proxmox API]
    vm[Szolgáltatás-VM]
    agent[OpenBao Agent<br/>a VM-en]

    browser --> tunnel --> proxy --> web
    web -->|REST, WebSocket| api
    api -->|sorba állítás| redis
    redis -->|kivétel a sorból| workers
    api -->|Prisma| pg
    workers -->|Prisma| pg
    api -->|OIDC-tokenellenőrzés| kc
    api -->|titkok olvasása, Transit| bao
    workers -->|generált hitelesítő adatok írása| bao
    workers -->|init, apply, destroy| tofu --> pve --> vm
    workers -->|SSH rövid élettartamú kulccsal| vm
    workers -->|DNS, tunnel ingress| tunnel
    agent -->|AppRole, csak a saját útvonal| bao
    agent --> vm
```

Fő útvonalak:

1. **Felhasználói kérések.** A böngésző a bejövő forgalmi rétegen keresztül éri el a webes felületet. A felület REST-en hívja az API-t, és WebSocketen kapja az élő jobállapotot.
2. **Jobok.** Az infrastruktúrát módosító kérés egy jobrekordot hoz létre a PostgreSQL-ben, és sorba állítja a Redisben. Egy worker felveszi, a naplósorokat és az előrehaladást a jobnaplózónak továbbítja, majd rögzíti az eredményt. A jobok megszakíthatók; a megszakítás a futó OpenTofu-folyamatra is kihat.
3. **Provisioning.** A workerek szervezetenként és szolgáltatásonként külön munkaterületen futtatják az OpenTofut a Proxmox API ellen, majd SSH-n csatlakoznak az új VM-hez, hogy begyűjtsék a hitelesítő adatokat és lefuttassák a telepítés utáni lépéseket. Lásd: [provisioning.hu.md](provisioning.hu.md).
4. **Titkok.** Az API a konténer indulásakor a beállított titokkezelő háttértárból olvassa a platformtitkokat, és a telepítések után oda menti a generált szolgáltatás-hitelesítő adatokat. A VM-ek egy agenten keresztül olvassák a saját titkaikat. Lásd: [secrets.hu.md](secrets.hu.md).
5. **Identitás.** A helyi fiókok és a Keycloak (OIDC) felhasználói egyaránt ugyanolyan sütialapú munkamenetet kapnak. Lásd az ADR-001-et: [decisions.hu.md](decisions.hu.md).

## Rétegek az API-n belül

Az API rétegekre tagolódik, a függőségi szabályokat a CI a dependency-cruiserrel kényszeríti ki:

| Réteg | Szabály |
| --- | --- |
| providers | Levélréteg, alkalmazásrétegekből nem importál |
| repositories | Csak adatelérés, nem importál services, routes, jobs vagy middleware rétegből |
| services | Nem importálhat routes vagy middleware réteget |
| routes | Nem hívhat közvetlenül jobokat |
| lib | Nem importálhat alkalmazásrétegeket |

A webalkalmazásban a közös komponensek, hookok és könyvtári kód nem importálhat oldalmodulokat.

## Több bérlő és hozzáférés-szabályozás

Minden szervezethez kötött tábla szervezeti idegen kulcsot tartalmaz. A route-middleware feloldja a hívó aktív szervezetét és szerepkörét (owner, admin, member, viewer). A tömeges műveletek ellenőrzik, hogy minden hivatkozott erőforrás az aktív szervezethez tartozik. Egy repository-réteg központosítja az adatbázis-lekérdezéseket, így a jogosultsági logika nem ismétlődik minden route-ban.

## Telepítési topológiák

**Alapkonfiguráció (támogatott éles üzem).** Egy API- és egy webes konténer fut compose stackként egyetlen VM-en. Éles környezetben a PostgreSQL és a Redis külső adattárként, saját VM-eken fut. Egy fejlesztői compose fájl a PostgreSQL-t és a Redist helyi konténerként futtatja.

**HA kiegészítés.** Egy további compose fájl megszünteti a rögzített konténerneveket, az API-t és a webes felületet kettő vagy több replikára skálázza, és egy nginx terheléselosztót ad hozzá. Az API-replikák állapotmentesek; minden replika futtat job workereket, a BullMQ jobzárolásai pedig biztosítják, hogy egy adott jobot egyszerre csak egy replika futtasson.

```mermaid
flowchart LR
    lb[nginx terheléselosztó]
    lb --> w1[webes replika]
    lb --> w2[webes replika]
    lb --> a1[API-replika + workerek]
    lb --> a2[API-replika + workerek]
    a1 --> pg[(PostgreSQL)]
    a2 --> pg
    a1 --> r[(Redis)]
    a2 --> r
```

A mentésről, a helyreállításról és a rendelkezésreállási célokról lásd: [operations.hu.md](operations.hu.md).
