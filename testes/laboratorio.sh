#!/bin/bash
# Monta um Ubuntu 26.04 com Xfce numa pasta (chroot), igual à base do Linux Mint 27, para testar o kit sem o notebook.
#   sudo testes/laboratorio.sh          LAB=/outra/pasta muda o lugar
# Precisa de debootstrap, unzip, imagemagick, openssl e openssh-client. Na primeira vez baixa uns 600 MB.
set -eu
LAB="${LAB:-/var/tmp/kit-lab}"; R="$LAB/r"
[ "$(id -u)" = 0 ] || { echo "Rode como administrador."; exit 1; }
for p in debootstrap unzip convert openssl ssh-keygen; do command -v $p >/dev/null || { echo "Falta: $p"; exit 1; }; done
mkdir -p "$LAB"
if [ ! -e "$R/pronto" ]; then
  [ -e /usr/share/debootstrap/scripts/resolute ] || ln -s gutsy /usr/share/debootstrap/scripts/resolute
  debootstrap --variant=minbase resolute "$R" http://archive.ubuntu.com/ubuntu
  printf 'deb http://archive.ubuntu.com/ubuntu resolute main universe\ndeb http://archive.ubuntu.com/ubuntu resolute-updates main universe\n' > "$R/etc/apt/sources.list"
  cp /etc/resolv.conf "$R/etc/resolv.conf"
  for d in proc sys dev; do mountpoint -q "$R/$d" || mount --bind /$d "$R/$d"; done
  chroot "$R" bash -c 'export DEBIAN_FRONTEND=noninteractive; printf "#!/bin/sh\nexit 101\n" > /usr/sbin/policy-rc.d; chmod +x /usr/sbin/policy-rc.d; apt-get update &&
    apt-get install -y --no-install-recommends locales dbus-x11 xvfb xdotool imagemagick wmctrl x11-utils x11-xserver-utils x11-apps \
    xfce4-session xfce4-panel xfwm4 xfdesktop4 xfce4-settings xfconf thunar mousepad xfce4-terminal xfce4-docklike-plugin \
    xfce4-whiskermenu-plugin xfce4-pulseaudio-plugin xfce4-power-manager xfce4-power-manager-plugins xfce4-screenshooter \
    xfce4-taskmanager xfce4-notifyd xsct pulseaudio-utils python3-gi gir1.2-gtk-3.0 gir1.2-gtk-4.0 librsvg2-common yaru-theme-icon \
    adwaita-icon-theme fonts-ubuntu xdg-user-dirs xdg-utils openssh-client pkexec polkitd sudo procps lightdm lightdm-gtk-greeter light-locker network-manager libglib2.0-bin libasound2t64'
  sed -i 's/^# *pt_BR.UTF-8/pt_BR.UTF-8/' "$R/etc/locale.gen"; chroot "$R" locale-gen >/dev/null
  chroot "$R" useradd -m -u 1097 -s /bin/bash -c Maria maria
  touch "$R/pronto"
fi
# um laboratório antigo não tinha o GTK 4, e escondeu um programa que pegava o Gdk errado
[ -e "$R/usr/lib/x86_64-linux-gnu/girepository-1.0/Gtk-4.0.typelib" ] || { echo "Falta um pacote: sudo chroot $R apt-get install gir1.2-gtk-4.0"; exit 1; }
# os temas do Mint não existem no Ubuntu: põe uns de mentira, só para conferir se as cores são trocadas
for t in Blue Purple; do [ -d "$R/usr/share/themes/Mint-Y-Dark-$t" ] || { mkdir -p "$R/usr/share/themes/Mint-Y-Dark-$t/gtk-3.0"
  printf '.background { background-color: #2e2e33; color: #dadada; }\n' > "$R/usr/share/themes/Mint-Y-Dark-$t/gtk-3.0/gtk.css"; }; done
for t in Sand Red; do [ -d "$R/usr/share/icons/Mint-Y-$t" ] || { mkdir -p "$R/usr/share/icons/Mint-Y-$t"
  printf '[Icon Theme]\nName=Mint-Y-%s\nInherits=Adwaita,hicolor\nDirectories=\n' "$t" > "$R/usr/share/icons/Mint-Y-$t/index.theme"; }; done
for d in proc sys dev; do mountpoint -q "$R/$d" || mount --bind /$d "$R/$d"; done
mkdir -p "$R/run/user/1097" "$R/out"; chown 1097:1097 "$R/run/user/1097" "$R/out"; chmod 700 "$R/run/user/1097"
cat > "$R/out/sessao.sh" <<'Y'
#!/bin/bash
export HOME=/home/maria XDG_RUNTIME_DIR=/run/user/1097 LANG=pt_BR.UTF-8 DISPLAY=:95 XDG_CURRENT_DESKTOP=XFCE GTK_A11Y=none NO_AT_BRIDGE=1 GDK_BACKEND=x11 XDG_SESSION_TYPE=x11 XDG_CONFIG_DIRS=/etc/xdg
cd "$HOME"; Xvfb :95 -screen 0 1366x768x24 +extension Composite +extension RANDR >/dev/null 2>&1 &
sleep 1.5; exec dbus-run-session -- bash -c 'echo "$DBUS_SESSION_BUS_ADDRESS" > /out/bus; exec xfce4-session >/out/sessao.log 2>&1'
Y
cat > "$LAB/x.sh" <<Y
#!/bin/bash
# roda um comando dentro da sessão de mentira:  x.sh 'comando'
sm="\$(tr '\\0' '\\n' < /proc/\$(pgrep -u 1097 -x xfsettingsd | tail -1)/environ 2>/dev/null | sed -n 's/^SESSION_MANAGER=//p')"
chroot --userspec=1097:1097 "$R" env HOME=/home/maria XDG_RUNTIME_DIR=/run/user/1097 LANG=pt_BR.UTF-8 DISPLAY=:95 XDG_CURRENT_DESKTOP=XFCE NO_AT_BRIDGE=1 XDG_SESSION_TYPE=x11 SESSION_MANAGER="\$sm" KIT_ENDERECO="\${KIT_ENDERECO:-http://127.0.0.1:8099/}" DBUS_SESSION_BUS_ADDRESS="\$(cat "$R/out/bus")" bash -c "cd ~; \$1"
Y
cat > "$LAB/entrar.sh" <<Y
#!/bin/bash
# corta a luz (se estiver ligado) e entra de novo na sessão de mentira
pkill -9 -u 1097; sleep 1; mkdir -p "$LAB/velhos"
for f in "$R/tmp/.X95-lock" "$R/tmp/.X11-unix/X95"; do [ -e "\$f" ] && mv "\$f" "$LAB/velhos/\$(date +%s%N)"; done
chroot --userspec=1097:1097 "$R" setsid -f bash /out/sessao.sh >/dev/null 2>&1 </dev/null; sleep 9
Y
chmod +x "$LAB/x.sh" "$LAB/entrar.sh"
echo "Pronto. Comandos na sessão: $LAB/x.sh 'comando'. Agora rode testes/conferir.sh"
