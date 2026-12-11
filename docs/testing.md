**English** · [Magyar](testing.hu.md)

# Testing

## Strategy

- **Unit and integration tests** use Vitest with globals enabled. Test files sit next to the code they test (`*.test.ts`, `*.test.tsx`).
- **API tests** use Supertest for HTTP-level route tests. An OpenAPI contract test checks the API against its OpenAPI description.
- **Web tests** use Testing Library with jsdom. axe-core is available for accessibility checks.
- **End-to-end tests** use Playwright. The web end-to-end suite runs against stubs for the hypervisor and the secret store.
- **Database migrations** are tested in CI by applying them to a throwaway database and comparing the result with the schema.
- **Oracle APEX modules** have utPLSQL suites. The test framework and the test packages live in their own schemas, so the application schema is never modified by the test harness. In CI this job is informational by default because the test database is not always running.
- **Characterization tests first.** Before refactoring code with missing coverage, tests that capture the current behaviour are written first. New behaviour needs a failing test before the fix.
- **Coverage ratchets.** Coverage thresholds are set in the Vitest configuration of the API and the web app. They may be raised, never lowered.

Current coverage thresholds:

| Workspace | Statements | Branches | Functions | Lines |
| --- | --- | --- | --- | --- |
| API | 77 % | 66 % | 73 % | 78 % |
| Web | 86 % | 79 % | 78 % | 87 % |

## Measured test counts

All counts were measured on the source tree, excluding `node_modules`. The suites a reviewer can run locally are listed in the README.

### Test files by type

| Type | Location | Files |
| --- | --- | --- |
| Vitest (`*.test.ts`) | API | 136 |
| Vitest (`*.test.ts`, `*.test.tsx`) | Web | 63 (57 `.tsx`, 6 `.ts`) |
| Vitest (`*.test.ts`) | shared package | 1 |
| Vitest (`*.test.ts`) | CLI package | 1 |
| **Vitest total** | | **201** |
| Playwright (`*.spec.ts`) | Web | 2 |
| Playwright (`*.spec.ts`) | APEX service | 1 |
| **Playwright total** | | **3** |
| utPLSQL suites (package spec and body) | APEX service | 3 suites (6 files) |

Commands used, run from the repository root:

```bash
# Vitest files per workspace
find . -type f \( -name '*.test.ts' -o -name '*.test.tsx' \) -not -path '*/node_modules/*' \
  | cut -d/ -f2-3 | sort | uniq -c

# .tsx share
find . -type f -name '*.test.tsx' -not -path '*/node_modules/*' | cut -d/ -f2-3 | sort | uniq -c

# Playwright files per workspace
find . -type f \( -name '*.spec.ts' -o -name '*.spec.tsx' \) -not -path '*/node_modules/*' \
  | cut -d/ -f2-3 | sort | uniq -c

# utPLSQL files
find . -type f -path '*/sql/ut/*' -not -path '*/node_modules/*' | wc -l
```

### API test files by layer

| Layer | Files |
| --- | --- |
| services | 62 |
| routes | 36 |
| jobs | 17 |
| middleware | 7 |
| lib | 4 |
| providers | 4 |
| utils | 4 |
| source root (health and OpenAPI contract) | 2 |
| **Total** | **136** |

Command:

```bash
find apps/api -type f -name '*.test.ts' -not -path '*/node_modules/*' \
  | cut -d/ -f3-4 | sed 's|/[^/]*\.test\.ts$|/(root)|' | sort | uniq -c
```

### Test case declarations

Lines that start an `it(` or `test(` call (including `.each(...)` forms) in Vitest files:

| Location | Declarations |
| --- | --- |
| API | 1239 |
| Web | 353 |
| packages | 22 |
| **Total** | **1614** |

Command (run once per location):

```bash
grep -rEho --exclude-dir=node_modules --include='*.test.ts' --include='*.test.tsx' \
  '^\s*(it|test)(\.each\([^)]*\))?\(' apps/api | wc -l
```

This is a text match, not a runtime count. Parameterised tests expand to more cases at run time, and declarations that do not start a line are not counted.
