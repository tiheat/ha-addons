#!/bin/bash
# Maps the add-on options to Open WebUI's environment and starts it.
#
# OAuth settings are read from the environment on every start. The LiteLLM
# connection and the ComfyUI image settings only seed Open WebUI's database
# on the first start; after that they are edited in Admin Settings.
set -euo pipefail

OPTIONS=/data/options.json

option() {
  python3 -c 'import json,sys; v=json.load(open(sys.argv[1])).get(sys.argv[2]); print("" if v is None else v)' "$OPTIONS" "$1"
}

PUBLIC_URL=$(option public_url)
PUBLIC_URL=${PUBLIC_URL%/}
if [ -n "$PUBLIC_URL" ]; then
  export WEBUI_URL="$PUBLIC_URL"
  # Only the published address may call the API from a browser (default: any).
  export CORS_ALLOW_ORIGIN="$PUBLIC_URL"
fi

# --- Login (OpenID Connect) ---------------------------------------------------
OIDC_ISSUER=$(option oidc_issuer)
OIDC_CLIENT_ID=$(option oidc_client_id)
if [ -n "$OIDC_CLIENT_ID" ]; then
  if [ -z "$PUBLIC_URL" ] || [ -z "$OIDC_ISSUER" ] || [ -z "$(option oidc_client_secret)" ]; then
    echo "[open-webui] OIDC needs public_url, oidc_issuer and oidc_client_secret" >&2
    exit 1
  fi
  export OPENID_PROVIDER_URL="${OIDC_ISSUER%/}/.well-known/openid-configuration"
  export OPENID_REDIRECT_URI="$PUBLIC_URL/oauth/oidc/callback"
  export OAUTH_CLIENT_ID="$OIDC_CLIENT_ID"
  export OAUTH_CLIENT_SECRET="$(option oidc_client_secret)"
  export OAUTH_PROVIDER_NAME="$(option oidc_provider_name)"
  export OAUTH_SCOPES="openid email profile groups"
  export OAUTH_CODE_CHALLENGE_METHOD=S256
  export OAUTH_TOKEN_ENDPOINT_AUTH_METHOD=client_secret_basic
  export ENABLE_OAUTH_SIGNUP=true
  export OAUTH_MERGE_ACCOUNTS_BY_EMAIL=true
  export OAUTH_AUTO_REDIRECT=true
  # Roles follow the provider's groups claim: admin_groups become admins,
  # allowed_groups may sign in as users, everyone else is refused.
  export ENABLE_OAUTH_ROLE_MANAGEMENT=true
  export OAUTH_ROLES_CLAIM=groups
  ADMIN_GROUPS=$(option admin_groups)
  ALLOWED_GROUPS=$(option allowed_groups)
  export OAUTH_ADMIN_ROLES="$ADMIN_GROUPS"
  export OAUTH_ALLOWED_ROLES="${ALLOWED_GROUPS:+$ALLOWED_GROUPS,}$ADMIN_GROUPS"
  export OAUTH_ROLES_SEPARATOR=,
  # Only the provider signs people in: no local sign-up, password or form.
  export ENABLE_SIGNUP=false
  export ENABLE_LOGIN_FORM=false
  export ENABLE_PASSWORD_AUTH=false
  export DEFAULT_USER_ROLE=user
  echo "[open-webui] login via OIDC: $OIDC_ISSUER (client $OIDC_CLIENT_ID), admins: $OAUTH_ADMIN_ROLES"
fi

# --- First-start defaults -----------------------------------------------------
LITELLM_URL=$(option litellm_url)
if [ -n "$LITELLM_URL" ]; then
  export OPENAI_API_BASE_URL="${LITELLM_URL%/}"
  export OPENAI_API_KEY="$(option litellm_api_key)"
  TASK_MODEL=$(option task_model)
  if [ -n "$TASK_MODEL" ]; then
    export TASK_MODEL_EXTERNAL="$TASK_MODEL"
  fi
fi

COMFYUI_URL=$(option comfyui_url)
if [ -n "$COMFYUI_URL" ]; then
  export ENABLE_IMAGE_GENERATION=true
  export IMAGE_GENERATION_ENGINE=comfyui
  export COMFYUI_BASE_URL="${COMFYUI_URL%/}"
  export IMAGE_GENERATION_MODEL="$(option comfyui_checkpoint)"
  # Open WebUI has no default node mapping: without it the prompt, model and
  # size never reach the workflow. SD 1.5 text-to-image, mapped node by node.
  export COMFYUI_WORKFLOW="$(cat /comfyui-workflow.json)"
  export COMFYUI_WORKFLOW_NODES="$(cat /comfyui-nodes.json)"
  export IMAGE_SIZE=512x512
  export IMAGE_STEPS=25
  export ENABLE_IMAGE_PROMPT_GENERATION=true
fi

cd /app/backend
exec bash start.sh
