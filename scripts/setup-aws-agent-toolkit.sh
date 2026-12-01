#!/usr/bin/env bash
# Agent Toolkit for AWS — setup for Codex + OpenCode (follows aws/agent-toolkit-for-aws setup.md).
# Run on YOUR machine (it opens a browser for `aws login`). Safe to re-run.
#   bash scripts/setup-aws-agent-toolkit.sh            # profile "nexora", Region eu-north-1
#   PROFILE=other REGION=eu-west-1 bash scripts/setup-aws-agent-toolkit.sh
set -euo pipefail

PROFILE="${PROFILE:-nexora}"
REGION="${REGION:-eu-north-1}"
TOOLKIT_REGION="us-east-1" # the toolkit commands always use us-east-1
ENDPOINT="https://aws-mcp.us-east-1.api.aws/mcp"
say() { printf '\n\033[1;36m==> %s\033[0m\n' "$*"; }

say "1/7 OS: $(uname -s) $(uname -m)"
case "$(uname -s)" in Linux | Darwin) ;; *) echo "Use WSL or follow setup.md manually on this OS." && exit 1 ;; esac
export PATH="$HOME/.local/bin:$PATH"

say "2/7 Prerequisites (curl, uv, AWS CLI)"
command -v curl >/dev/null || { echo "Install curl first."; exit 1; }
if ! command -v uv >/dev/null; then
  curl -LsSf https://astral.sh/uv/install.sh | sh
  export PATH="$HOME/.local/bin:$PATH"
fi
uv --version
if ! command -v aws >/dev/null; then
  curl -fsSL 'https://awscli.amazonaws.com/v2/install.sh' | bash
  export PATH="$HOME/.local/bin:$PATH"
fi
for rc in "$HOME/.bashrc" "$HOME/.zshrc"; do
  [ -f "$rc" ] && ! grep -q '.local/bin' "$rc" && echo 'export PATH="$HOME/.local/bin:$PATH"' >>"$rc"
done
aws --version

say "3/7 Sign in (browser) — profile '$PROFILE', Region $REGION"
aws configure set region "$REGION" --profile "$PROFILE"
if ! aws sts get-caller-identity --profile "$PROFILE" >/dev/null 2>&1; then
  echo "A browser window opens. No AWS account yet? Run: aws signup --region $REGION --profile $PROFILE"
  aws login --region "$REGION" --profile "$PROFILE"
fi

say "4/7 Verify credentials"
aws sts get-caller-identity --profile "$PROFILE"

say "5/7 Configure the AWS MCP server for your AI tools"
aws configure agent-toolkit --yes --region "$TOOLKIT_REGION" --profile "$PROFILE" || echo "(wizard reported an issue — continuing with manual config)"

# Codex: ~/.codex/config.toml
CODEX="$HOME/.codex/config.toml"
mkdir -p "$(dirname "$CODEX")"
touch "$CODEX"
if grep -q 'AWS_MCP_PROXY_PROFILES' "$CODEX"; then
  echo "Codex: aws-mcp already has AWS_MCP_PROXY_PROFILES"
else
  cp "$CODEX" "$CODEX.bak"
  if grep -q '^\[mcp_servers\.aws-mcp\]' "$CODEX"; then
    printf '\n[mcp_servers.aws-mcp.env]\nAWS_MCP_PROXY_PROFILES = "%s"\n' "$PROFILE" >>"$CODEX"
  else
    cat >>"$CODEX" <<EOF

[mcp_servers.aws-mcp]
command = "uvx"
args = ["mcp-proxy-for-aws@latest", "$ENDPOINT", "--metadata", "AWS_REGION=$REGION"]
startup_timeout_sec = 60

[mcp_servers.aws-mcp.env]
AWS_MCP_PROXY_PROFILES = "$PROFILE"
EOF
  fi
  if command -v python3 >/dev/null && python3 -c 'import tomllib' 2>/dev/null &&
    ! python3 -c "import tomllib,sys; tomllib.load(open(sys.argv[1],'rb'))" "$CODEX" 2>/dev/null; then
    mv "$CODEX.bak" "$CODEX"
    echo "Codex: couldn't merge automatically. Add under [mcp_servers.aws-mcp]:  env = { AWS_MCP_PROXY_PROFILES = \"$PROFILE\" }"
  else
    echo "Codex: configured $CODEX (backup: $CODEX.bak)"
  fi
fi

# OpenCode: ~/.config/opencode/opencode.json
OC="${XDG_CONFIG_HOME:-$HOME/.config}/opencode/opencode.json"
if command -v python3 >/dev/null; then
  PROFILE="$PROFILE" REGION="$REGION" ENDPOINT="$ENDPOINT" OC="$OC" python3 - <<'PY' || echo "OpenCode: add the aws-mcp entry manually (see docs/AWS_AGENT_TOOLKIT.md)"
import json, os, shutil
path, prof = os.environ["OC"], os.environ["PROFILE"]
os.makedirs(os.path.dirname(path), exist_ok=True)
cfg = {"$schema": "https://opencode.ai/config.json"}
if os.path.exists(path):
    shutil.copy(path, path + ".bak")
    cfg = json.load(open(path))  # fails on JSONC comments -> manual fallback
mcp = cfg.setdefault("mcp", {})
names = [k for k, v in mcp.items() if "aws-mcp" in k or "aws-mcp" in json.dumps(v)]
if not names:
    mcp["aws-mcp"] = {"type": "local", "enabled": True,
                      "command": ["uvx", "mcp-proxy-for-aws@latest", os.environ["ENDPOINT"], "--metadata", f"AWS_REGION={os.environ['REGION']}"]}
    names = ["aws-mcp"]
for n in names:
    mcp[n].setdefault("environment", {})["AWS_MCP_PROXY_PROFILES"] = prof
json.dump(cfg, open(path, "w"), indent=2)
print(f"OpenCode: configured {path} ({', '.join(names)})")
PY
fi
echo "Note: to use more profiles later, set AWS_MCP_PROXY_PROFILES to a comma-separated list, e.g. \"$PROFILE,other\"."

say "6/7 Verify toolkit access"
aws agent-toolkit list-available-skills --region "$TOOLKIT_REGION" --profile "$PROFILE" | head -40

say "7/7 Agent rules"
echo "Nexora's AGENTS.md already contains the AWS Agent Toolkit rules (new AWS experience) — Codex and OpenCode read it."

cat <<EOF

Setup is complete! Close this session and start a new one in Codex or OpenCode.
Credentials from 'aws login' last 12 hours and renew automatically for up to 90 days;
after that, run:  aws login --region $REGION --profile $PROFILE
Try: "Please make a single page webapp game and deploy it to AWS."
EOF
