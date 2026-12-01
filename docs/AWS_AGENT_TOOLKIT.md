# Agent Toolkit for AWS: Codex and OpenCode

This setup follows the official [setup instructions](https://raw.githubusercontent.com/aws/agent-toolkit-for-aws/refs/heads/main/setup-instructions/setup.md). It uses profile **`nexora`**, Region **`eu-north-1`** and the **new AWS experience**, where AWS calls your account a "project". Run it on your own machine, because `aws login` opens a browser.

## One command

```bash
bash scripts/setup-aws-agent-toolkit.sh
# other values: PROFILE=work REGION=eu-west-1 bash scripts/setup-aws-agent-toolkit.sh
```

The script runs each step from `setup.md`. You can run it again safely.

1. Checks your OS and installs **uv** and the **AWS CLI v2** if they're missing. It adds `~/.local/bin` to your PATH.
2. Runs `aws configure set region eu-north-1 --profile nexora`, then `aws login --region eu-north-1 --profile nexora` (browser sign-in). If you have no AWS account yet, run `aws signup --region eu-north-1 --profile nexora` first.
3. Runs `aws sts get-caller-identity --profile nexora`.
4. Runs `aws configure agent-toolkit --yes --region us-east-1 --profile nexora`. The toolkit always uses us-east-1, even though your project is in eu-north-1.
5. Makes sure both tools have an `aws-mcp` server with `AWS_MCP_PROXY_PROFILES=nexora`. Your existing config is backed up to `*.bak` first.
6. Runs `aws agent-toolkit list-available-skills --region us-east-1 --profile nexora`.

The AWS starter rules for the new AWS experience are already in this repo's [`AGENTS.md`](../AGENTS.md), between the `BEGIN`/`END AWS Agent Toolkit rules` markers. Codex and OpenCode both read that file.

**Credentials** from `aws login` last 12 hours and renew automatically for up to 90 days. After that, run `aws login --region eu-north-1 --profile nexora` again.

## Manual config (if the script can't merge your files)

**Codex**, in `~/.codex/config.toml`:

```toml
[mcp_servers.aws-mcp]
command = "uvx"
args = ["mcp-proxy-for-aws@latest", "https://aws-mcp.us-east-1.api.aws/mcp", "--metadata", "AWS_REGION=eu-north-1"]
startup_timeout_sec = 60

[mcp_servers.aws-mcp.env]
AWS_MCP_PROXY_PROFILES = "nexora"
```

`codex mcp list` may show "Auth: Unsupported" for this server. That's expected: the proxy signs requests with your AWS profile.

**OpenCode**, in `~/.config/opencode/opencode.json`:

```json
{
  "$schema": "https://opencode.ai/config.json",
  "mcp": {
    "aws-mcp": {
      "type": "local",
      "enabled": true,
      "command": ["uvx", "mcp-proxy-for-aws@latest", "https://aws-mcp.us-east-1.api.aws/mcp", "--metadata", "AWS_REGION=eu-north-1"],
      "environment": { "AWS_MCP_PROXY_PROFILES": "nexora" }
    }
  }
}
```

To use more profiles later, set `AWS_MCP_PROXY_PROFILES` to a comma-separated list, for example `"nexora,other"`.

## Inside Nexora

**Settings → Connectors → App catalog → AWS** adds the same AWS MCP server as a Nexora agent tool. It needs `uv` and the AWS profile on the machine that runs the Nexora backend.

Once setup is done, start a new Codex or OpenCode session and try: *"Please make a single page webapp game and deploy it to AWS."*
