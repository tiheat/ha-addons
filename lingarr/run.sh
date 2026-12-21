#!/bin/sh
# Maps the add-on options to Lingarr's environment variables and hands over to
# the upstream entrypoint. Empty options are left unset, so the matching
# settings stay editable in Lingarr's own UI.
set -e

OPTIONS=/data/options.json

option() {
  jq -r --arg k "$1" '.[$k] // empty' "$OPTIONS"
}

# Lingarr's language arrays need a display name next to the code.
language_json() {
  case "$1" in
    en) name="English" ;;
    pt-BR) name="Portuguese (Brazil)" ;;
    pt) name="Portuguese" ;;
    es) name="Spanish" ;;
    ja) name="Japanese" ;;
    *) name="$1" ;;
  esac
  jq -cn --arg n "$name" --arg c "$1" '[{name: $n, code: $c}]'
}

export_if_set() {
  value=$(option "$2")
  if [ -n "$value" ]; then
    export "$1=$value"
  fi
}

mkdir -p /data/keys /data/ffmpeg

export MAX_CONCURRENT_JOBS="$(option concurrent_jobs)"
MAX_CONCURRENT_JOBS="${MAX_CONCURRENT_JOBS:-2}"
echo "[lingarr] concurrent jobs: $MAX_CONCURRENT_JOBS"

export_if_set SONARR_URL sonarr_url
export_if_set SONARR_API_KEY sonarr_api_key
export_if_set RADARR_URL radarr_url
export_if_set RADARR_API_KEY radarr_api_key

SOURCE_LANGUAGES=$(language_json "$(option source_language)")
TARGET_LANGUAGES=$(language_json "$(option target_language)")
export SOURCE_LANGUAGES TARGET_LANGUAGES

ENDPOINT=$(option ollama_endpoint)
if [ -n "$ENDPOINT" ]; then
  export LOCAL_AI_ENDPOINT="$ENDPOINT"
  export_if_set LOCAL_AI_MODEL ollama_model
  export_if_set LOCAL_AI_API_KEY ollama_api_key
  if [ "$(option batch_translation)" = "true" ]; then
    export USE_BATCH_TRANSLATION=true
  else
    export USE_BATCH_TRANSLATION=false
  fi
  # SERVICE_TYPE e um JSON literal para o Lingarr, nao argumentos de shell.
  # shellcheck disable=SC2089,SC2090
  if [ "$(option fallback_google)" = "true" ]; then
    export SERVICE_TYPE='["localai","google"]'
  else
    export SERVICE_TYPE='["localai"]'
  fi
  echo "[lingarr] translation services: $SERVICE_TYPE (model: ${LOCAL_AI_MODEL:-unset}, batch: $USE_BATCH_TRANSLATION)"
fi

cd /app
exec dotnet Lingarr.Server.dll
