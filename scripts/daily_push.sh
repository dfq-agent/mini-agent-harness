#!/usr/bin/env bash
# 每天收工前跑一次：
#   bash scripts/daily_push.sh "feat: 完成 agent loop 和 3 个工具"
# 不带消息时用日期做默认消息，只建议用于文档/笔记类提交。
set -euo pipefail

cd "$(dirname "$0")/.."

MSG="${1:-chore: daily update $(date +%F)}"

# 0. 必须已经配置远程仓库
if ! git remote get-url origin >/dev/null 2>&1; then
  echo "错误：还没有配置 origin。先运行："
  echo "  git remote add origin https://github.com/<你的用户名>/<仓库名>.git"
  exit 1
fi

# 1. 没有改动就不提交
if git diff --quiet && git diff --cached --quiet && [ -z "$(git ls-files --others --exclude-standard)" ]; then
  echo "今天没有需要提交的改动。"
  exit 0
fi

# 只看不提交：DRY_RUN=1 bash scripts/daily_push.sh
if [ "${DRY_RUN:-0}" = "1" ]; then
  echo "[dry-run] 将要提交的改动："
  git status --short
  echo "[dry-run] 未执行 add/commit/push。"
  exit 0
fi

# 2. 暂存
git add -A

# 3. 提交前扫一遍疑似密钥（.env 已被 .gitignore 排除，这里防手滑）
#    只看新增行（^+），避免把扫描器自身/旧版本里的正则文本误判成密钥。
SECRET_PATTERN='(sk-[A-Za-z0-9_-]{20,}|ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|ANTHROPIC_(API_KEY|AUTH_TOKEN)[[:space:]]*=[[:space:]]*[^[:space:]]{8,}|ZHIPU_API_KEY[[:space:]]*=[[:space:]]*[^[:space:]]{8,}|password[[:space:]]*=[[:space:]]*[^[:space:]]{8,})'
if git diff --cached --unified=0 \
  | grep -E '^\+' \
  | grep -vE '^\+\+\+ ' \
  | grep -qE "$SECRET_PATTERN"; then
  echo "检测到疑似密钥，已中止提交。"
  echo "检查 git diff --cached，把密钥移到 .env 后再试。"
  exit 1
fi

# 4. 提交 + 推送
echo "将要提交："
git status --short | head -50
git commit -m "$MSG"
if ! git push -u origin HEAD; then
  echo "推送失败。如果是远程有新提交，先运行：git pull --rebase origin main"
  exit 1
fi

echo "已推送：$(git remote get-url origin)"
