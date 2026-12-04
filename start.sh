#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")"

fail() {
    printf '%s\n' "$*" >&2
    exit 1
}

usage() {
    cat <<'HELP'
Uso: bash start.sh [--local] [--backend-only] [--configure] [--build]
                   [--device ID] [--api-host HOST]
Arranca el backend con Docker y abre Flutter en el escritorio.
--local          Usa Python 3.12 en vez de Docker
--backend-only   Arranca solo el servidor
--configure      Elige proveedor y modelo y configura la clave
--build          Vuelve a construir la imagen con los cambios del repositorio
--device ID      Destino Flutter (usa "flutter devices" para ver los IDs)
--api-host HOST  Host que Flutter usa para llegar a la API
HELP
}

mode=docker
backend_only=false
configure=false
build=()
device=
api_host=
while [[ $# -gt 0 ]]; do
    case "$1" in
        --local) mode=local ;;
        --backend-only) backend_only=true ;;
        --configure) configure=true ;;
        --build) build=(--build) ;;
        --device|--api-host)
            [[ $# -ge 2 && -n "$2" && "$2" != --* ]] || fail "Falta el valor para $1."
            if [[ "$1" == --device ]]; then device=$2; else api_host=$2; fi
            shift ;;
        -h|--help) usage; exit 0 ;;
        *) fail "Opción desconocida: $1. Usa --help." ;;
    esac
    shift
done

system=$(uname -s)
if ! $backend_only; then
    command -v flutter >/dev/null || fail "Instala Flutter o usa --backend-only."
    if [[ -z "$device" ]]; then
        case "$system" in
            Linux) device=linux ;;
            Darwin) device=macos ;;
            *) fail "Usa el backend desde WSL y ejecuta Flutter en PowerShell." ;;
        esac
    fi
    if [[ "$device" == macos && ! -d src/lib/macos ]]; then
        fail "Genera el destino macOS con (cd src/lib && flutter create --platforms=macos .)."
    fi
fi

if [[ ! -e .env ]]; then
    (umask 077; cp .env.example .env)
fi

if [[ "$mode" == docker ]]; then
    command -v docker >/dev/null || fail "Instala Docker con Compose o usa --local."
    docker compose version >/dev/null
    # Compose interpreta comillas y las variables de entorno con su propia precedencia.
    settings=$(docker compose config --environment)
else
    command -v curl >/dev/null || fail "Instala curl para comprobar la API local."
    if [[ ! -x .venv312/bin/python ]]; then
        command -v python3.12 >/dev/null || fail "Instala Python 3.12 con soporte para venv."
        python3.12 -m venv .venv312
    fi
    python=.venv312/bin/python
    if [[ ! -f .venv312/averia-requirements ]] || ! cmp -s requirements.txt .venv312/averia-requirements; then
        if [[ "$system" == Linux ]]; then
            "$python" -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.9.1
        fi
        "$python" -m pip install -r requirements.txt
        "$python" -m pip check
        cp requirements.txt .venv312/averia-requirements
    fi
    settings=$("$python" -c '
import os
from dotenv import dotenv_values
for key, value in (dotenv_values(".env") | dict(os.environ)).items():
    if value is not None:
        print(f"{key}={value}")
')
fi

setting() {
    awk -v key="$1" 'index($0, key "=") == 1 { print substr($0, length(key) + 2); exit }' <<< "$settings"
}

save_settings() {
    local temporary
    temporary=$(mktemp .env.XXXXXX)
    if ! {
        awk -v key="$key_name" -v model="$model_name" '
            $0 !~ ("^[[:space:]]*(export[[:space:]]+)?(" key "|" model "|AVERIA_LLM_PROVIDER)[[:space:]]*=")
        ' .env
        printf 'AVERIA_LLM_PROVIDER=%s\n%s=%s\n%s=%s\n' "$provider" "$model_name" "$model" "$key_name" "$secret"
    } > "$temporary" || ! mv -f -- "$temporary" .env; then
        rm -f -- "$temporary"
        fail "No se pudo guardar la configuración en .env."
    fi
}

provider=$(setting AVERIA_LLM_PROVIDER)
provider=${provider:-groq}
case "$provider" in
    groq) configured_key=$(setting GROQ_API_KEY) ;;
    gemini) configured_key=$(setting GEMINI_API_KEY) ;;
    *) configured_key=; configure=true ;;
esac
if [[ -z "$configured_key" && -t 0 ]]; then configure=true; fi
if $configure; then
    [[ -t 0 ]] || fail "Configura AVERIA_LLM_PROVIDER y la clave en .env."
    read -r -p "Proveedor (groq o gemini) [$provider]: " chosen
    provider=${chosen:-$provider}
fi
case "$provider" in
    groq) key_name=GROQ_API_KEY; model_name=AVERIA_GROQ_MODEL; fallback=openai/gpt-oss-20b ;;
    gemini) key_name=GEMINI_API_KEY; model_name=AVERIA_GEMINI_MODEL; fallback=gemini-3.1-flash-lite ;;
    *) fail "Proveedor desconocido: $provider." ;;
esac
secret=$(setting "$key_name")
model=$(setting "$model_name")
model=${model:-$fallback}
if $configure || [[ -z "$secret" ]]; then
    [[ -t 0 ]] || fail "Falta $key_name. Añade la clave a .env o ejecuta --configure en un terminal."
    read -r -p "Modelo [$model]: " chosen
    model=${chosen:-$model}
    read -rs -p "Clave $key_name (Intro para conservar la actual): " chosen
    printf '\n'
    secret=${chosen:-$secret}
    [[ "$secret" =~ ^[A-Za-z0-9._-]+$ ]] || fail "Introduce una clave de API válida."
    [[ "$model" =~ ^[A-Za-z0-9._:/-]+$ ]] || fail "Introduce un identificador de modelo válido."
    save_settings
fi
export AVERIA_LLM_PROVIDER="$provider"
export "$model_name=$model" "$key_name=$secret"
port=$(setting AVERIA_PORT)
port=${port:-8002}
[[ "$port" =~ ^[0-9]{1,5}$ ]] && (( 10#$port >= 1 && 10#$port <= 65535 )) ||
    fail "AVERIA_PORT debe ser un puerto del 1 al 65535."

if [[ "$mode" == docker ]]; then
    docker compose up ${build[@]+"${build[@]}"} --wait --wait-timeout 1800 api
else
    if curl --silent --fail --max-time 2 "http://127.0.0.1:$port/health" >/dev/null; then
        fail "Ya hay una API en el puerto $port. Detén esa instancia o elige otro AVERIA_PORT."
    fi
    export AVERIA_WARM_EMBEDDINGS="${AVERIA_WARM_EMBEDDINGS:-$(setting AVERIA_WARM_EMBEDDINGS)}"
    export AVERIA_WARM_EMBEDDINGS="${AVERIA_WARM_EMBEDDINGS:-1}"
    export OMP_NUM_THREADS="${OMP_NUM_THREADS:-2}"
    "$python" -m src.main index --if-needed
    if $backend_only; then
        exec "$python" -m uvicorn src.api:app --host 127.0.0.1 --port "$port" --workers 1
    fi
    "$python" -m uvicorn src.api:app --host 127.0.0.1 --port "$port" --workers 1 &
    api_pid=$!
    trap 'kill "$api_pid" 2>/dev/null || true; wait "$api_pid" 2>/dev/null || true' EXIT
    trap 'exit 130' INT
    trap 'exit 143' TERM
    deadline=$((SECONDS + 1800))
    until curl --silent --fail --max-time 2 "http://127.0.0.1:$port/health" >/dev/null; do
        kill -0 "$api_pid" 2>/dev/null || fail "La API local se detuvo durante el arranque."
        (( SECONDS < deadline )) || fail "La API local no respondió dentro del plazo."
        sleep 1
    done
fi

printf 'API lista en http://127.0.0.1:%s/health\n' "$port"
if ! $backend_only; then
    if [[ -z "$api_host" ]]; then
        api_host=127.0.0.1
        if [[ "$device" == emulator-* ]]; then api_host=10.0.2.2; fi
    fi
    cd src/lib
    flutter pub get
    flutter run -d "$device" "--dart-define=AVERIA_API_URL=http://$api_host:$port"
fi
