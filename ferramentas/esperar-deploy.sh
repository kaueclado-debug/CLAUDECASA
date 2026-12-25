#!/bin/sh
# Espera o deploy da Vercel de um commit e mostra o link, assim que fica pronto.
#   sh ferramentas/esperar-deploy.sh            commit atual
#   sh ferramentas/esperar-deploy.sh abc1234    outro commit
# Saída: 0 pronto, 1 falhou, 2 passou do limite. Precisa do gh conectado ao GitHub.
# PROJETO escolhe o projeto da Vercel (padrão claudecasa); LIMITE são os segundos (padrão 180).
sha=$(git rev-parse "${1:-HEAD}") || exit 1
projeto=${PROJETO:-claudecasa}; limite=${LIMITE:-180}
repo=$(git remote get-url origin | sed -E 's#(\.git)?/?$##; s#.*[:/]([^/]+/[^/]+)$#\1#')
inicio=$(date +%s)
while :; do
  # o contexto é "Vercel – projeto" ou só "Vercel" quando o repositório tem um projeto
  estado=$(gh api "repos/$repo/commits/$sha/statuses" \
    --jq "[.[] | select(.context == \"Vercel\" or (.context | endswith(\" $projeto\")))][0].state // \"\"" 2>/dev/null)
  passou=$(($(date +%s) - inicio))
  case $estado in
    success)
      url=$(gh api "repos/$repo/deployments?sha=$sha" --jq ".[] | select(.environment == \"Preview\" or .environment == \"Production\" or (.environment | endswith(\" $projeto\"))) | .id" 2>/dev/null | head -1 |
        while read -r id; do gh api "repos/$repo/deployments/$id/statuses" --jq '.[0].environment_url // ""'; done)
      echo "pronto em ${passou}s ${url}"; exit 0 ;;
    failure|error) echo "deploy de $projeto falhou"; exit 1 ;;
  esac
  [ "$passou" -ge "$limite" ] && { echo "sem resposta em ${limite}s"; exit 2; }
  sleep 1
done
