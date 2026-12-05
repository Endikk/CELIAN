# R1, format d'un plugin Claude Code

Recherche du 2026-12-05 (agent de documentation de Claude Code), recopiée par
le DSI. Toutes les pages lues le 2026-12-05. Les pages skills et sous-agents ont
été lues par un résumé automatique : relire leurs listes de champs avant de les
figer.

## 1. Structure

Source : <https://code.claude.com/docs/en/plugins-reference.md>.

- Manifeste `.claude-plugin/plugin.json`, facultatif ; seul `name` est
  obligatoire (kebab-case). Champs courants : `version`, `description`,
  `author` (`name` obligatoire), `license`, `keywords`, `engines`,
  `dependencies`, `userConfig`, `defaultEnabled`.
- Dossiers par défaut, à la racine du plugin : `skills/<nom>/SKILL.md`,
  `commands/` (la page recommande `skills/`), `agents/` (récursif),
  `hooks/hooks.json`, `.mcp.json`, `.lsp.json`, `bin/` (ajouté au `PATH` de
  l'outil Bash), `monitors/monitors.json`.
- Variables : `${CLAUDE_PLUGIN_ROOT}`, `${CLAUDE_PLUGIN_DATA}`,
  `${CLAUDE_PROJECT_DIR}`.

## 2. Skills

Source : <https://code.claude.com/docs/en/skills.md>.

- `skills/<nom>/SKILL.md` ; frontmatter facultatif, `description` recommandée ;
  champs utiles : `name`, `when_to_use`, `argument-hint`, `arguments`,
  `disable-model-invocation`, `user-invocable`, `allowed-tools`, `model`,
  `context: fork`, `agent`, `hooks`, `paths`, `shell`.
- Déclenchement par `description` et `when_to_use` ; corps chargé à
  l'invocation.
- Shell dans le corps : `` !`commande` `` ou bloc ```` ```! ```` ; un échec
  interrompt l'invocation.
- Arguments : `$ARGUMENTS`, `$0`, `$1`, `$nom`.
- `${CLAUDE_SKILL_DIR}` ; `${CLAUDE_PLUGIN_ROOT}` dans les skills de plugin.
- Invocation : `/<plugin>:<skill>`, par exemple `/celian:start`.

## 3. Sous-agents

Source : <https://code.claude.com/docs/en/sub-agents.md>.

- Markdown dans `agents/` ; frontmatter `name` et `description` requis ;
  facultatifs : `tools`, `disallowedTools`, `model`, `maxTurns`, `skills`,
  `memory`, `effort`, `isolation`, `color`.
- Sans `tools`, héritage de tous les outils des sous-agents ; `AskUserQuestion`
  est toujours retiré aux sous-agents.
- `model` : alias, identifiant complet ou `inherit`.
- Dans un plugin, `hooks`, `mcpServers`, `permissionMode` et `initialPrompt`
  d'un agent sont ignorés.

## 4. Distribution

Sources : <https://code.claude.com/docs/en/plugins/create-marketplace.md>,
<https://code.claude.com/docs/en/plugins/install.md>,
<https://code.claude.com/docs/en/plugins/marketplace-reference.md>.

- `.claude-plugin/marketplace.json` à la racine du dépôt : `name`, `owner`,
  `plugins` (`name`, `source`).
- `/plugin marketplace add owner/repo` (ou `owner/repo#ref`) ;
  `/plugin install nom@marketplace` ; `claude plugin update nom@marketplace`.
- Mise à jour automatique désactivée par défaut pour les places de marché
  tierces.
- Figer : `ref` de place de marché par SHA complet (Claude Code 2.1.324 au
  moins) ; `sha` de 40 caractères dans l'entrée d'un plugin à source distante,
  prioritaire sur `ref`. Le `ref` fige le catalogue, pas un plugin sans `sha`.

## 5. Versions de Claude Code

Pas de version minimale unique pour les plugins. Seuils lus : `plugin eval`
2.1.269 ; SHA de `ref` 2.1.324 ; champ `engines` 2.1.323 (rejeté de 2.0.15 à
2.1.75) ; `network` 2.1.328. Exiger une version : `engines: { "claude-code":
">=x" }`. `claude plugin validate --strict` vérifie le manifeste.

## 6. Sécurité

Source : <https://code.claude.com/docs/en/plugins/security.md>.

- Avertissement à l'installation : « Plugins can run code on your computer,
  with access to your files and shell. »
- Hooks, monitors, MCP et LSP tournent hors du bac à sable, et les hooks
  s'exécutent d'office une fois le plugin activé.
- Bonnes pratiques : vérifier la source de la place de marché, lire
  `hooks/hooks.json`, `.mcp.json` et `bin/`, `claude plugin details`.

## 7. Tester un plugin

Source : <https://code.claude.com/docs/en/plugin-evals.md>.

- `claude plugin eval init`, puis `claude plugin eval .`.
- Cas : `evals/<cas>/prompt.md` (frontmatter `name`, `tags`, `runs` 3,
  `max_turns` 10, `timeout_seconds` 300, `allowed_tools`, `model`, `env`
  `EVAL_*`), `case.yaml` facultatif (`schema_version: "1.1"`).
- Graders `evals/<cas>/graders/<nom>.md` : `regex`, `tool_used`, `tool_order`,
  `file_exists`, `llm`, `baseline`.
- CI : `claude plugin eval . --trust-plugin --json results.json --threshold 0.8
  --model <id> --judge-model <id> --no-publish --max-cost-usd 20` ; codes 0, 1,
  2, 130, 143.
- Disponibilité générale non confirmée par la page (messages « early access »
  décrits dans le dépannage).

## 8. Données dans un plugin

- Un plugin peut livrer des fichiers de données sans déclaration.
- Chemin à écrire dans le Markdown : `${CLAUDE_PLUGIN_ROOT}/data/...` ou
  `${CLAUDE_SKILL_DIR}/...` ; ces variables ne sont pas dans l'environnement
  des commandes Bash.
- `bin/` du plugin est ajouté au `PATH` de l'outil Bash tant que le plugin est
  activé.

## À relire avant la spec et le plan

- `engines` minimal pour le SHA de place de marché (2.1.324 au moins).
- `plugin eval` à partir de 2.1.269, disponibilité à confirmer.
- Champs exacts des skills et des sous-agents, sur leurs pages.
