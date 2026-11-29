#!/usr/bin/env bash
# Установка ботов DeleteKing и NazarSafe на чистый Ubuntu-сервер.
# Запуск (от root):
#   bash <(curl -fsSL https://raw.githubusercontent.com/WHILE828282/BotAuto/main/deploy/install.sh)
# Повторный запуск безопасен: обновит код, токены не спросит заново.
set -euo pipefail

if [ "$(id -u)" -ne 0 ]; then
  echo "Запустите от root (или через sudo)." >&2
  exit 1
fi

say() { printf '\n\033[1m%s\033[0m\n' "$*"; }

say "1/4 Ставлю Python и git…"
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq python3 python3-venv python3-pip git >/dev/null
python3 --version

# Отдельный системный пользователь — боты не работают от root
id bots >/dev/null 2>&1 || useradd --system --home /opt --shell /usr/sbin/nologin bots

install_bot() {
  local name="$1" repo="$2" dir="/opt/$1"

  say "Бот $name"
  if [ -d "$dir/.git" ]; then
    git -c safe.directory="$dir" -C "$dir" pull -q --ff-only
  else
    git clone -q "$repo" "$dir"
  fi

  python3 -m venv "$dir/.venv"
  "$dir/.venv/bin/pip" install -q --upgrade pip
  "$dir/.venv/bin/pip" install -q -r "$dir/requirements.txt"

  if [ ! -f "$dir/.env" ]; then
    local token="" admins=""
    while [ -z "$token" ]; do
      read -r -p "  Токен $name от @BotFather: " token </dev/tty
    done
    read -r -p "  Telegram ID админов $name через запятую (Enter — пропустить): " admins </dev/tty
    umask 077
    printf 'BOT_TOKEN=%s\nADMIN_IDS=%s\n' "$token" "$admins" >"$dir/.env"
    umask 022
  fi

  mkdir -p "$dir/data"
  chown -R bots:bots "$dir"
  chmod 600 "$dir/.env"

  cat >"/etc/systemd/system/$name.service" <<EOF
[Unit]
Description=Telegram bot $name
After=network-online.target
Wants=network-online.target

[Service]
User=bots
WorkingDirectory=$dir
ExecStart=$dir/.venv/bin/python -m bot
Restart=always
RestartSec=5
Environment=PYTHONUNBUFFERED=1

[Install]
WantedBy=multi-user.target
EOF

  systemctl daemon-reload
  systemctl enable -q "$name"
  systemctl restart "$name"
}

say "2/4 Устанавливаю DeleteKing…"
install_bot deleteking https://github.com/WHILE828282/BotAuto
say "3/4 Устанавливаю NazarSafe…"
install_bot nazarsafe https://github.com/WHILE828282/NazarSafe

# Команда обновления: bots-update
cat >/usr/local/bin/bots-update <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
for name in deleteking nazarsafe; do
  dir=/opt/$name
  [ -d "$dir/.git" ] || continue
  echo "== $name"
  sudo -u bots git -C "$dir" pull -q --ff-only
  sudo -u bots "$dir/.venv/bin/pip" install -q --no-cache-dir -r "$dir/requirements.txt"
  systemctl restart "$name"
done
systemctl --no-pager --lines=0 status deleteking nazarsafe | grep -E "●|Active"
EOF
chmod +x /usr/local/bin/bots-update

say "4/4 Проверяю…"
sleep 5
for name in deleteking nazarsafe; do
  if systemctl is-active -q "$name"; then
    echo "  ✅ $name работает"
  else
    echo "  ❌ $name не запустился — последние строки лога:"
    journalctl -u "$name" -n 15 --no-pager
  fi
done

cat <<'EOF'

Готово. Полезные команды:
  bots-update                        — обновить оба бота с GitHub и перезапустить
  journalctl -u deleteking -f        — лог DeleteKing (выход: Ctrl+C)
  journalctl -u nazarsafe -f         — лог NazarSafe
  systemctl restart deleteking       — перезапустить
  nano /opt/deleteking/.env          — настройки (после правки — restart)
EOF
