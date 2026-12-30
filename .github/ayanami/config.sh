# O que o publicar.sh precisa saber deste repo (modelo: ayanami-harness, harness/modelos/projeto/ayanami-publica/).
# DEPLOYS: "<arquivo do workflow>|<regex dos caminhos do on.push.paths dele>", um por item. O workflow precisa ter
# `workflow_dispatch`: o push na main feito com o GITHUB_TOKEN não dispara workflow, então o publicar.sh dispara.
DEPLOYS=(
  "ayanami.yml|^(ayanami/|magi/elo/|magi/news/|deploy/ayanami/|pyproject\.toml$|uv\.lock$|\.github/workflows/ayanami\.yml$)"
  "android.yml|^(android/|\.github/workflows/android\.yml$)"
)
# NOTA: uma frase que vai no fim do aviso (ex.: o que ainda é manual).
NOTA=""
