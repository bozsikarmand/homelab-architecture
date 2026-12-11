[English](README.md) · **Magyar**

# Homelab Orchestrator: architektúra-áttekintés

Ez a repository a Homelab Orchestrator tervét dokumentálja. Csak dokumentációt és ábrákat tartalmaz; a kód privát repositorykban van.

A Homelab Orchestrator saját hardveren futó infrastruktúra kezelésére szolgáló, saját üzemeltetésű webalkalmazás. Az üzemeltető felvesz egy hypervisor hostot, a rendszer megerősíti (hardening), majd a webes felületen egy katalógusból szolgáltatások telepíthetők. Minden telepítés virtuális gépeket vagy konténereket hoz létre, beállítja a DNS-t és a bejövő forgalmat, a generált hitelesítő adatokat pedig egy titoktárban (secret store) tárolja.

A rendszer TypeScript monorepo. A React webes felület egy Express API-val kommunikál. A hosszan futó műveletek (telepítés, mentés, kulcscsere, szkennelés) Redis-alapú sorban álló jobként futnak, minden állapot PostgreSQL-ben van. Az infrastruktúrát OpenTofu hozza létre a Proxmox API-n keresztül, a konfigurációt cloud-init és Ansible végzi, a kívülről elérhető részeket Cloudflare Tunnel publikálja. A titkok OpenBaóban vannak, a felhasználók helyi fiókkal vagy Keycloakon (OIDC) keresztül lépnek be.

**Állapot:** aktív, 2026. Nyilvános, csak tervdokumentáció.

```mermaid
flowchart LR
    user([Üzemeltető böngészője])
    subgraph orchestrator[Orchestrator stack]
        web[Webes felület<br/>React + Vite]
        api[API<br/>Express + job workerek]
    end
    pg[(PostgreSQL)]
    redis[(Redis<br/>job sor)]
    bao[OpenBao<br/>titoktár]
    kc[Keycloak<br/>identitásszolgáltató]
    pve[Proxmox VE<br/>hypervisor API]
    vms[Szolgáltatás-VM-ek<br/>és konténerek]
    cf[Cloudflare<br/>DNS, Tunnel, Access]

    user --> cf --> web
    web -->|REST + WebSocket| api
    api --> pg
    api --> redis
    api -->|KV + Transit| bao
    api -->|OIDC| kc
    api -->|OpenTofu| pve
    pve --> vms
    api -->|SSH, telepítés után| vms
    api -->|DNS- és tunnelbeállítás| cf
    vms -->|agent a saját titkait olvassa| bao
```

## Technológiák

| Réteg | Technológia |
| --- | --- |
| Futtatókörnyezet | Node.js, TypeScript |
| Monorepo | pnpm workspaces, Turborepo |
| Frontend | React, Vite, Tailwind CSS, React Router, TanStack Query, react-i18next, xterm.js |
| Backend | Express, Prisma, Zod, BullMQ, ioredis, pino, ssh2, openid-client, argon2 |
| Adat | PostgreSQL, Redis |
| Titkok | OpenBao (KV v2 és Transit); alternatív háttértárként Infisical és Bitwarden Secrets Manager |
| Identitás | Helyi fiókok TOTP alapú MFA-val, Keycloak (OIDC) |
| Infrastruktúra | Proxmox VE, OpenTofu, cloud-init, Ansible |
| Bejövő forgalom | Cloudflare Tunnel és Access, Traefik |
| Konténerek | Podman / Docker Compose, nginx terheléselosztó a HA kiegészítéshez |
| Tesztelés | Vitest, Testing Library, Supertest, Playwright, utPLSQL (Oracle APEX modulok) |
| CI/CD | GitLab CI, Trivy, cosign, CycloneDX SBOM, SLSA provenance, Renovate |
| Kódminőség | ESLint, Prettier, madge, dependency-cruiser, knip, SonarQube (opcionális) |

## Mit mutat be

- **Vezérlősík (control plane) tervezése:** állapotmentes API sorba állított, megszakítható jobokkal, és deklaratív szolgáltatásdefiníciókból álló katalógus (a jelen írás idején 349 definíció).
- **Infrastruktúra kódként, webes felületről:** minden telepítés saját munkaterületen futtatja az OpenTofut, majd rövid élettartamú kulcsokkal, SSH-n fejezi be a konfigurálást.
- **A titokkezelés elsődleges szempont:** a titkokat a rendszer generálja, nem kézzel gépelik be. Szűkített hozzáférésű titoktárba kerülnek, a szolgáltatás-VM-ek egy agenten keresztül csak a saját titkaikat olvassák.
- **Több bérlő (multi-tenancy):** szervezethez kötött adatok és szerepkör-alapú hozzáférés, amelyet közös middleware és repository-réteg kényszerít ki.
- **Ellátásilánc-védelem:** rögzített függőség- és image-verziók, SBOM-generálás, image-szkennelés, aláírt image-ek és provenance-tanúsítványok.
- **Üzemeltetés:** írásban rögzített SLO-, RPO- és RTO-célok, időponthoz kötött visszaállítás (PITR) az adatbázishoz, incidenskezelési runbookok és architektúra-döntési napló (ADR).

## Dokumentáció

- [Architektúra](docs/architecture.hu.md): komponensek és kommunikációjuk
- [Provisioning](docs/provisioning.hu.md): hogyan jön létre egy szolgáltatáspéldány
- [Titkok](docs/secrets.hu.md): tárolási, hozzáférési és kulcscsere-modell
- [Ellátási lánc](docs/supply-chain.hu.md): a CI pipeline
- [Döntések](docs/decisions.hu.md): az ADR-ek összefoglalója (ADR-001–ADR-006)
- [Üzemeltetés](docs/operations.hu.md): SLO-k, mentés, HA és incidenskezelés
- [Tesztelés](docs/testing.hu.md): tesztstratégia és mért tesztszámok

## Forráskód és gyorsindítás bírálóknak

A kódrepositoryk privátak, mert a platformból termék lehet. Bírálók kérésre hozzáférést kaphatnak. Minden repositoryban van **Reviewer quick start** szakasz, amely laptopon, Proxmox, OpenBao, Keycloak és Cloudflare nélkül futtatható, és jelzi, mihez kell valódi infrastruktúra.

| Repository | Mi ez | Mit futtathat egy bíráló helyben |
| --- | --- | --- |
| homelab-orchestrator (privát) | API, webes felület, job workerek, szolgáltatáskatalógus | Az összes Vitest-csomag (kb. 1650 teszt), típusellenőrzés és lint; Docker demó stack csonkolt (stub) Proxmoxszal és OpenBaóval, előre létrehozott demó adminnal; migrációs egyezés ellenőrzése; a telepítési lánc próbafuttatása; OpenTofu validate; Playwright end-to-end tesztek a stubok ellen |
| homelab-core (privát) | Közös OpenTofu modulok, cloud-init és provisioner szkriptek | Python unit tesztek a provisionerekhez (kb. 330 teszt), OpenTofu fmt és validate, szkript-lint |
| homelab-docs (privát) | Felhasználói és üzemeltetési útmutató (VitePress, angol és magyar) | Az oldal buildje halotthivatkozás-ellenőrzéssel |
| homelab-architecture (ez a repository) | Tervdokumentáció | A publikációs kapu (lásd lent) |

Valódi infrastruktúra nélkül nem futtatható: szolgáltatások telepítése (Proxmox API, OpenTofu apply, SSH), éles titokkezelés OpenBaóban, Keycloak-bejelentkezés, Cloudflare DNS és tunnelek, valamint a saját üzemeltetésű GitLab runnereken futó konténerépítő, -aláíró és -szkennelő jobok. A GitHubon lévő példányok a GitLab-eredetiek tükrei; a GitHub Actions a fenti, infrastruktúrát nem igénylő ellenőrzéseket futtatja.

## Publikációs kapu

Döntés: környezetspecifikus adat nem kerülhet ebbe a nyilvános repositoryba. Indok: a terv megosztható, a környezet nem.

A `scripts/publish-gate.py` minden szöveges fájlban keres IP-címeket és CIDR-tartományokat, host–port párokat, domainneveket, UUID-ket, hosszú hexadecimális azonosítókat, e-mail-címeket, környezeti változó jellegű neveket és titoktár-útvonalakat. Ha megkapja a privát repositoryk útvonalát, futás közben tiltólistát is épít belőlük, amelyet soha nem ír lemezre. Minden publikálás előtt nulla találatot kell jeleznie.

Követelmény: Python 3 (a CI 3.12-t használ), külső csomag nem kell.

```bash
python3 scripts/publish-gate.py                      # csak az általános minták (ezt futtatja a CI)
python3 scripts/publish-gate.py ../homelab-core ...  # plusz a privát repositorykból épített tiltólista
```

A `.github/workflows/publish-gate.yml` az általános ellenőrzést futtatja minden `main` ágra történő pushnál, pull requestnél és kézi indításra.

## Felépítés

```
docs/                     tervdokumentumok (lásd Dokumentáció)
scripts/publish-gate.py   publikációs kapu
.github/workflows/        CI a publikációs kapuhoz
LICENSE                   minden jog fenntartva
```

## Licenc

Minden jog fenntartva ([LICENSE](LICENSE)). A dokumentáció és az ábrák megtekintésre és véleményezésre nyilvánosak; másolásukhoz vagy felhasználásukhoz a szerző írásos engedélye szükséges. A rendszer forráskódja privát. A 2026. december 11. előtt letöltött példányokra továbbra is a közzétételkori CC BY 4.0 licenc vonatkozik.

## Szerző

Bozsik Armand Viktor. MI-segítséggel (Claude Code) készült; az architektúrát én terveztem, és minden változtatást átnéztem.
