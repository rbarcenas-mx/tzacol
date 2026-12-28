<div align="center">
  <img src="assets/tzacol-banner.svg" alt="Tzacol: hilos sueltos que se tejen en una tela roja con el nombre" width="100%">
  <br><br>
  <p><strong>Declara tu stack y tus agentes. Obtén un entorno dockerizado.</strong></p>
  <p><a href="README.md">English</a> · Español</p>
</div>

<br>

# Tzacol

**Tzacol** es el Constructor en el *Popol Vuh*, el libro maya k'iche' de la creación. El nombre, que hoy se escribe *Tz'aqol*, designa a quien construye juntando piezas: un muro de piedras, una comida de ingredientes, una tela de hilos.

En la historia, los creadores primero conversan y se ponen de acuerdo en lo que quieren. Después lo nombran y toma forma. Su primera gente no sale bien. La de barro se deshace. La de madera no recuerda quién la hizo. La de maíz sí, y es la que se queda.

Este proyecto sigue el mismo camino. Tú dices qué necesitas: lenguajes, bases de datos, modelos de IA y cómo trabajan juntos tus agentes. Tzacol une las piezas en un entorno de desarrollo que corre en Docker sobre Windows, Mac y Linux. Un revisor independiente, y pruebas que el implementador nunca ve, te dicen si lo que se construyó es barro, madera o maíz.

> **Estado: desarrollo inicial.** Ya se puede probar la primera etapa: Python, Node, PostgreSQL y Redis, con un agente a la vez. Los modos de equipo y el QA independiente no están listos; el [plan](#plan) muestra lo que falta.

## Pruébalo

Necesitas Docker. Clona Tzacol una vez y córrelo dentro de tu proyecto:

```bash
git clone https://github.com/rbarcenas-mx/tzacol ~/tzacol
cd my-app
export TZACOL_LANG=es
~/tzacol/tzacol.sh init    # unas preguntas; escribe tzacol.json
~/tzacol/tzacol.sh up      # construye y enciende el entorno
~/tzacol/tzacol.sh shell
```

En Windows, en PowerShell: `powershell -ExecutionPolicy Bypass -File $HOME\tzacol\tzacol.ps1 init`.

## Qué declaras

Un asistente corto pregunta por tu proyecto y escribe un solo archivo, `tzacol.json`, que vive en tu repositorio. Por ejemplo:

```json
{
  "name": "my-app",
  "project": "product",
  "languages": { "python": "3.14", "node": "24" },
  "databases": { "postgresql": "18", "redis": "8" },
  "ports": { "web": 5173 },
  "method": "idd",
  "tdd": "guided",
  "architecture": { "structure": "simple", "domain": "none" },
  "team": {
    "mode": "team-review",
    "coordinator": "claude",
    "implementer": "claude",
    "qa": { "engine": "claude", "tests": "protected" },
    "adversary": "codex"
  }
}
```

| Eliges | Opciones |
|---|---|
| Metodología | Guiada por especificación (`sdd`), por intención (`idd`) o ninguna (`none`) |
| Equipo | Un modelo (`solo`), un coordinador con subagentes (`team`), o lo mismo más un revisor de otro proveedor (`team-review`) |
| Pruebas de aceptación | En el repositorio pero vedadas al implementador (`protected`), o en un repositorio y contenedor aparte (`isolated`) |
| TDD | `strict`, `guided` u `off` |
| Arquitectura | Simple, por capas, hexagonal o Clean, con o sin DDD |

Las llaves de API nunca van en el archivo. Cada persona inicia sesión con sus propias cuentas dentro del contenedor. Tu llave SSH se queda en tu computadora: Git la usa a través de tu editor, solo mientras está conectado ([cómo prepararla](docs/ssh.md), en inglés).

## Estructura del proyecto

Agregar un lenguaje, una base de datos o un agente es agregar una carpeta a `catalog/`. El generador no cambia. Esta es la estructura planeada; las carpetas aparecen conforme se construye cada etapa.

```
tzacol/
├── tzacol.sh  tzacol.ps1    # lanzadores: Mac, Linux y WSL / Windows
├── generator/               # la imagen donde corre el generador
├── src/tzacol/              # asistente, manifiesto, catálogo y generación
├── schema/                  # validación y autocompletado de tzacol.json
├── catalog/                 # las piezas: una carpeta por cada una
│   ├── languages/           #   python, node, java, go, dotnet
│   ├── databases/           #   postgresql, redis, mysql, mongodb...
│   ├── tools/               #   gh, gitleaks, trivy, playwright...
│   ├── agents/              #   claude, codex
│   ├── methods/             #   sdd, idd, none
│   └── architectures/       #   layered, hexagonal, clean, ddd
├── template/                # lo que recibe cada proyecto
├── examples/                # manifiestos listos para usar
├── tests/                   # unitarias, archivos esperados, contenedores reales
└── docs/                    # diseño y guías
```

Las decisiones y sus razones están en [docs/design.md](docs/design.md). Cada tema tiene su propia página, en inglés:

| Página | Qué responde |
|---|---|
| [methods.md](docs/methods.md) | Guiado por especificación, por intención o sin método: cuál te conviene |
| [team.md](docs/team.md) | Quién hace qué, el adversario y el QA independiente |
| [harness.md](docs/harness.md) | Qué hace cumplir cada capa alrededor de los agentes y qué es solo una regla |
| [sandbox.md](docs/sandbox.md) | Qué puede tocar un comando del agente |
| [hooks.md](docs/hooks.md) | Qué se revisa antes de cada comando |
| [checks.md](docs/checks.md) | Qué se revisa de las pruebas y la arquitectura, aquí y en cada pull request |
| [bridge.md](docs/bridge.md) | Cómo se comunican el agente de adentro y el de tu computadora, y las carpetas del contenedor |
| [databases.md](docs/databases.md) | Qué bases de datos hay, cómo llegar a ellas y cómo respaldar y restaurar los datos |
| [ports.md](docs/ports.md) | Cómo abrir lo que corre en el contenedor, en tu equipo y en tu red |
| [ssh.md](docs/ssh.md) | Cómo usar tu llave SSH sin copiarla |

## Plan

- [ ] **Base:** manifiesto, asistente, lanzadores para Windows, Mac y Linux, Python, Node, PostgreSQL y Redis, y una carpeta puente para que el agente del contenedor y el de tu computadora intercambien trabajo
- [ ] **Agentes:** los tres modos de equipo con Claude y Codex, QA independiente y revisión adversarial
- [ ] **Catálogo:** Java, Go, .NET, MySQL, MariaDB y MongoDB
- [ ] **Trabajo en equipo:** varios repositorios en un entorno, copias desechables para pruebas, respaldos y una CI que corre solo lo que toca cada cambio

## Licencia

[Apache 2.0](LICENSE)
