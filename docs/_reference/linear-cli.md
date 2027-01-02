# Linear — CLI y reglas de uso

Factory de referencia citada desde [docs/entrega/01_plan/CONTEXT.md](../entrega/01_plan/CONTEXT.md). El proyecto está identificado en `.linear.yaml` (equipo VAL).

**Obligatorio: usa siempre el CLI `linear` (instalado en el sistema), nunca una tool MCP genérica de "issues"/"tracker".** El equipo VAL tiene varios proyectos (LaHidrocalida es uno); una tool MCP sin `--project` explícito mezcla issues de todos los proyectos del equipo y produce listados incorrectos. Si una tool MCP de Linear aparece disponible, ignórala en este repositorio y usa el CLI.

**Comandos base:**
- Listar (y buscar duplicados antes de crear): `linear issues list --project <UUID> --limit 250 --output json` (el UUID sale de `.linear.yaml`).
- Ver detalle: `linear issues get <ID> --output json`.
- Crear/actualizar estado: `linear issues create` / `linear issues update <ID> --state <estado>`.

Linear es la fuente de verdad del estado de los tickets. Si una consulta es parcial o falla, indícalo sin inventar resultados. No guardes credenciales en el repositorio.
