#!/usr/bin/env bash
# Publica um branch ayanami/<id> do /tarefa do Telegram. Igual em todo repo (modelo: ayanami-harness,
# harness/modelos/projeto/ayanami-publica/); o que muda por repo fica no config.sh ao lado. Quem chama é o
# .github/workflows/tarefa-publica.yml, quando a CI do branch termina. Desenho: sdd/tarefa-publica-sozinha.md.
#
#   CI verde  → squash na main (autor = o do branch), push, os deploys do config.sh por workflow_dispatch quando o
#               commit muda o que eles cobrem (push feito com o GITHUB_TOKEN não dispara workflow), espera cada um e
#               os status externos do commit (a Vercel, por exemplo).
#   CI vermelha na 1ª tentativa → roda de novo só os jobs que falharam (teste instável), sem aviso; a run nova chama
#               este script de novo. Vermelha de novo, conflito, deploy ruim → só o aviso.
# O aviso é a tag anotada ayanami-fim/<id> ("ok: …" ou "falhou: …" na mensagem): o bot no node2 espera por ela com
# `git ls-remote` (pela deploy key), manda no Telegram e apaga. Com "ok", o branch é apagado aqui.
#
# Env (do workflow): RAMO, SHA_RAMO, CONCLUSAO, RUN_CI, RUN_ID, TENTATIVA, REPO, GH_TOKEN.
set -uo pipefail

# Só o formato do /tarefa (ayanami/<projeto>-AAAAMMDD-HHMMSS-xxxx): um branch ayanami/* feito à mão não é publicado.
if ! [[ "$RAMO" =~ ^ayanami/[a-z0-9-]+-[0-9]{8}-[0-9]{6}-[0-9a-f]{4}$ ]]; then
  echo "O $RAMO não é de um /tarefa: nada a fazer."
  exit 0
fi

DEPLOYS=()
NOTA=""
# shellcheck source=/dev/null
source "$(dirname "$0")/config.sh"

ID="${RAMO#ayanami/}"
TAG="ayanami-fim/$ID"
API="https://api.github.com/repos/$REPO"
SITE="https://github.com/$REPO"

# O autor do commit na main e das tags é o do branch (na Vercel, o autor precisa ser o dono do projeto).
git fetch --no-tags origin "$SHA_RAMO" 2>/dev/null || true
git config user.name "$(git log -1 --format=%an "$SHA_RAMO" 2>/dev/null || echo Ayanami)"
git config user.email "$(git log -1 --format=%ae "$SHA_RAMO" 2>/dev/null || echo ayanami@users.noreply.github.com)"

api() { curl -fsS -H "Authorization: Bearer $GH_TOKEN" -H "Accept: application/vnd.github+json" "$@"; }

# fim <ok|falhou> <texto> [commit]: a tag com o resultado. Sai 0 no ok e 1 na falha (a run fica vermelha).
fim() {
  local alvo="${3:-$SHA_RAMO}" texto="$2"
  [ "$1" = ok ] && [ -n "$NOTA" ] && texto="$texto $NOTA"
  git tag -f -a "$TAG" -m "$1: $texto" "$alvo"
  git push -f origin "refs/tags/$TAG" || echo "::error::não consegui empurrar a tag $TAG"
  echo "$1: $texto"
  if [ "$1" = ok ]; then
    git push origin --delete "$RAMO" || true
    exit 0
  fi
  echo "::error::$texto"
  exit 1
}

case "$CONCLUSAO" in
  success) ;;
  # Cancelada por um push mais novo (concurrency da CI): a run nova chama de novo.
  cancelled | skipped) echo "CI $CONCLUSAO: nada a fazer."; exit 0 ;;
  failure | timed_out)
    if [ "${TENTATIVA:-1}" = 1 ] && api -X POST "$API/actions/runs/$RUN_ID/rerun-failed-jobs"; then
      echo "CI vermelha na 1ª tentativa: os jobs que falharam rodam de novo."
      exit 0
    fi
    fim falhou "a CI do branch ficou vermelha (tentativa ${TENTATIVA:-1}). Nada foi para a main. $RUN_CI" ;;
  *) fim falhou "a CI do branch terminou como '$CONCLUSAO'. Nada foi para a main. $RUN_CI" ;;
esac

git fetch --no-tags origin main "$RAMO" || fim falhou "não consegui buscar a main e o $RAMO."
if [ "$(git rev-parse "origin/$RAMO")" != "$SHA_RAMO" ]; then
  echo "O $RAMO andou depois desta CI: a CI do commit novo decide."
  exit 0
fi

titulo="$(git log --reverse --format=%s "origin/main..origin/$RAMO" | head -1)"
msg="$(mktemp)"
{
  printf '%s\n\n' "${titulo:-Tarefa $ID}"
  git log --reverse --format='- %s' "origin/main..origin/$RAMO"
  printf '\nBranch %s (/tarefa do Telegram), CI verde: %s\n' "$RAMO" "$RUN_CI"
} > "$msg"

# Squash na main; se a main andar entre o fetch e o push, tenta de novo (3 vezes).
novo=""
for tentativa in 1 2 3; do
  git fetch --no-tags origin main
  git checkout -q -B main origin/main
  if ! git merge --squash "origin/$RAMO"; then
    git merge --abort 2>/dev/null || git reset -q --hard origin/main
    fim falhou "conflito com a main: o branch $RAMO ficou no GitHub para resolver à mão. $SITE/compare/main...$RAMO"
  fi
  if git diff --cached --quiet; then
    fim ok "nada novo: as mudanças do branch já estavam na main." "$(git rev-parse origin/main)"
  fi
  git commit -q -F "$msg"
  if git push origin HEAD:main; then novo="$(git rev-parse HEAD)"; break; fi
  echo "::warning::a main andou (tentativa $tentativa)."
done
[ -n "$novo" ] || fim falhou "a main recusou o push 3 vezes. O branch $RAMO ficou no GitHub."
mudou="$(git diff --name-only "$novo^" "$novo")"
echo "Na main: $novo"

partes=()
# Os deploys do config.sh ("<workflow>|<regex dos caminhos>"): workflow_dispatch e a run com o head_sha novo.
for d in "${DEPLOYS[@]}"; do
  wf="${d%%|*}"
  grep -qE "${d#*|}" <<<"$mudou" || continue
  api -X POST "$API/actions/workflows/$wf/dispatches" -d '{"ref":"main"}' \
    || fim falhou "mesclado ($novo), mas o $wf não disparou." "$novo"
  run=""
  for _ in $(seq 1 30); do
    sleep 10
    run="$(api "$API/actions/workflows/$wf/runs?event=workflow_dispatch&branch=main&per_page=10" \
      | jq -r --arg s "$novo" '[.workflow_runs[] | select(.head_sha == $s)][0].id // empty')"
    [ -n "$run" ] && break
  done
  [ -n "$run" ] || fim falhou "mesclado ($novo), mas a run do $wf não apareceu." "$novo"
  conclusao=""
  for _ in $(seq 1 240); do  # até 40 min
    r="$(api "$API/actions/runs/$run")"
    if [ "$(jq -r .status <<<"$r")" = completed ]; then conclusao="$(jq -r .conclusion <<<"$r")"; break; fi
    sleep 10
  done
  [ "$conclusao" = success ] \
    || fim falhou "mesclado ($novo), mas o $wf terminou como '${conclusao:-sem fim em 40 min}'. $SITE/actions/runs/$run" "$novo"
  partes+=("$wf ok")
done

# Status externos do commit novo (a Vercel publica a main pelo app do GitHub dela): espera 90 s para aparecerem e,
# se aparecerem, até saírem do pendente (20 min).
estado=""
for k in $(seq 1 129); do
  s="$(api "$API/commits/$novo/status")"
  if [ "$(jq -r .total_count <<<"$s")" -gt 0 ]; then
    estado="$(jq -r .state <<<"$s")"
    [ "$estado" != pending ] && break
  elif [ "$k" -ge 9 ]; then
    break
  fi
  sleep 10
done
case "$estado" in
  "") ;;
  success) partes+=("$(jq -r '[.statuses[].context] | unique | join(", ")' <<<"$s") ok") ;;
  *) fim falhou "mesclado ($novo), mas o status externo ficou '$estado': $(jq -r '[.statuses[] | "\(.context) \(.state)"] | join(", ")' <<<"$s")." "$novo" ;;
esac

resumo="sem deploy (nada do que o commit mudou tem deploy por workflow)"
[ "${#partes[@]}" -gt 0 ] && resumo="$(printf '%s, ' "${partes[@]}")" && resumo="${resumo%, }"
fim ok "na main em ${novo:0:7} ($SITE/commit/$novo): ${resumo}." "$novo"
