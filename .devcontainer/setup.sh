#!/usr/bin/env bash
set -euo pipefail

readonly CODEX_VERSION="0.163.0"
readonly CODEX_BINARY_SHA256="61b0194f3bb6534439c8d26a3ed57d0805f84b884588b761795323eeb92fcf70"
readonly OPENCODE_VERSION="1.19.3"
readonly OPENCODE_BINARY_SHA256="179ca421d61eefeadfa0c50e084a6e79c1623734732f0f4593f81ccfd3ab7ee9"
readonly CLAUDE_VERSION="2.1.303"
readonly CLAUDE_BINARY_SHA256="375988f457756524234695cf2d8f64ace99c5f68682e47ea24862a843c191450"
readonly HEADROOM_RECORD_SHA256="f924558152b73d544efb800d9884db709e4856d4a989b47023864c9a2325aa02"
readonly ROOT_TOOLING_LOCK_SHA256="927ff726ef6b10c9745723dc6d78a3b4e62965566d33579aa90f2d6c92b26f6c"
readonly ROOT_TOOLING_LOCK_VERSION="2026-10-18"
readonly NODE_VERSION="24.22.0"
readonly NODE_BINARY_SHA256="67ca5783febb8bf85736c79fcdd92c8d6d465a0eb2a082672bcdfa76a506751c"
readonly PYTHON_VERSION="3.12.13"
readonly PYTHON_BINARY_SHA256="4dbf3143240288fb2170257ffaa7bd030cdda5d2703d1f5f30b627042267e2e3"
readonly CA_CERTIFICATES_VERSION="20260601~26.04.1"
readonly CURL_VERSION="8.18.0-1ubuntu2.8"
readonly DOCKER_COMPOSE_PLUGIN_VERSION="5.6.0-1~ubuntu.26.04~resolute"
readonly GH_VERSION="2.102.0"
readonly GIT_VERSION="1:2.53.0-1ubuntu1"
readonly JQ_VERSION="1.8.1-4ubuntu2"

echo "[1/9] Mise à jour des outils système..."
sudo apt-get update
sudo apt-get install -y --no-install-recommends \
    "ca-certificates=${CA_CERTIFICATES_VERSION}" \
    "curl=${CURL_VERSION}" \
    "docker-compose-plugin=${DOCKER_COMPOSE_PLUGIN_VERSION}" \
    "git=${GIT_VERSION}" \
    "jq=${JQ_VERSION}"

test "$(dpkg-query -W -f='${Version}' ca-certificates)" = "${CA_CERTIFICATES_VERSION}"
test "$(dpkg-query -W -f='${Version}' curl)" = "${CURL_VERSION}"
test "$(dpkg-query -W -f='${Version}' docker-compose-plugin)" = "${DOCKER_COMPOSE_PLUGIN_VERSION}"
test "$(docker compose version --short)" = "5.6.0"
test "$(dpkg-query -W -f='${Version}' git)" = "${GIT_VERSION}"
test "$(dpkg-query -W -f='${Version}' jq)" = "${JQ_VERSION}"
test "$(dpkg-query -W -f='${Version}' gh)" = "${GH_VERSION}"
test "$(gh --version | head -n 1 | awk '{print $3}')" = "${GH_VERSION}"
test "$(node --version)" = "v${NODE_VERSION}"
test "$(sha256sum "$(command -v node)" | awk '{print $1}')" = "${NODE_BINARY_SHA256}"
test "$(python3 --version)" = "Python ${PYTHON_VERSION}"
test "$(sha256sum "$(command -v python3)" | awk '{print $1}')" = "${PYTHON_BINARY_SHA256}"

echo "[2/9] Préparation des dossiers persistants..."
mkdir -p \
    "${HOME}/.claude" \
    "${HOME}/.codex" \
    "${HOME}/.venvs"

sudo chown -R "$(id -u):$(id -g)" \
    "${HOME}/.claude" \
    "${HOME}/.codex" \
    "${HOME}/.venvs"

echo "[3/9] Configuration Git safe.directory pour les repos du workspace..."
git config --global --add safe.directory /workspace || true

find /workspace -mindepth 1 -maxdepth 2 -type d -name ".git" \
    -exec dirname {} \; \
    | sort -u \
    | while read -r repo_path; do
        git config --global --add safe.directory "${repo_path}" || true
      done

echo "[4/9] Configuration de l'environnement Python PARTAGÉ..."
cd /workspace

python3 -m venv .shared-venv

test "$(sha256sum /workspace/.github/workflows/root-tooling.requirements.lock | awk '{print $1}')" = "${ROOT_TOOLING_LOCK_SHA256}"
./.shared-venv/bin/pip install \
    --only-binary=:all: \
    --require-hashes \
    --no-deps \
    -r /workspace/.github/workflows/root-tooling.requirements.lock

echo "[5/9] Installation vérifiée de Codex CLI sans sudo..."
npm config delete prefix
codex_path="$(command -v codex || true)"
if [ -z "${codex_path}" ]; then
    npm install -g "@openai/codex@${CODEX_VERSION}"
    codex_path="$(command -v codex)"
fi
test "$(sha256sum "${codex_path}" | awk '{print $1}')" = "${CODEX_BINARY_SHA256}"
test "$(codex --version)" = "codex-cli ${CODEX_VERSION}"

echo "[6/9] Installation vérifiée de Claude Code sans sudo..."
claude_path="$(command -v claude || true)"
if [ -z "${claude_path}" ]; then
    npm install -g "@anthropic-ai/claude-code@${CLAUDE_VERSION}"
    claude_path="$(command -v claude)"
fi
test "$(sha256sum "${claude_path}" | awk '{print $1}')" = "${CLAUDE_BINARY_SHA256}"
test "$(claude --version)" = "${CLAUDE_VERSION} (Claude Code)"

echo "[7/9] Installation vérifiée d'OpenCode sans sudo..."
opencode_path="$(command -v opencode || true)"
if [ -z "${opencode_path}" ]; then
    npm install -g "opencode-ai@${OPENCODE_VERSION}"
    opencode_path="$(command -v opencode)"
fi
test "$(sha256sum "${opencode_path}" | awk '{print $1}')" = "${OPENCODE_BINARY_SHA256}"
test "$(opencode --version)" = "${OPENCODE_VERSION}"

echo "[8/9] Installation verrouillée de Headroom MCP CLI dans un venv isolé..."
python3 -m venv "${HOME}/.venvs/headroom"
"${HOME}/.venvs/headroom/bin/pip" install \
    --only-binary=:all: \
    --require-hashes \
    --no-deps \
    -r /workspace/.devcontainer/headroom.requirements.lock
headroom_record="$(find "${HOME}/.venvs/headroom/lib" -path '*/headroom_ai-0.32.1.dist-info/RECORD' -type f -print -quit)"
test -n "${headroom_record}"
test "$(sha256sum "${headroom_record}" | awk '{print $1}')" = "${HEADROOM_RECORD_SHA256}"

if ! grep -q '.venvs/headroom/bin' "${HOME}/.bashrc"; then
    echo 'export PATH="${HOME}/.venvs/headroom/bin:${PATH}"' >> "${HOME}/.bashrc"
fi

echo "[9/9] Vérification..."
export PATH="${HOME}/.venvs/headroom/bin:${PATH}"

python3 --version
node --version
npm --version
codex --version || true
opencode --version
gh --version
claude --version
headroom --help >/dev/null
headroom mcp serve --help || true

echo "✨ Configuration terminée avec succès !"
