#!/bin/bash
# Roda um teste num computador de mentira só dele, por cima do laboratório: outra rede, outros processos, e nada muda no de baixo.
# Assim dá para rodar vários ao mesmo tempo.   sudo testes/separado.sh NOME testes/conferir.sh > conferir.txt &
LAB="${LAB:-/var/tmp/kit-lab}"; N="$1"; shift; D="${LAB%/*}/kit-separado/$N"; mkdir -p "${D%/*}"
[ -e "$D" ] && mv "$D" "$D-velho-$(date +%s)"
mkdir -p "$D/u" "$D/w"
exec unshare --mount --pid --net --ipc --fork --kill-child --propagation private --mount-proc bash -c '
D="$1"; L="$2"; shift 2
python3 -c "import socket, fcntl, struct; fcntl.ioctl(socket.socket(), 0x8914, struct.pack(\"16sH14x\", b\"lo\", 0x41))" # liga o 127.0.0.1
mount -t overlay overlay -o "lowerdir=$L,upperdir=$D/u,workdir=$D/w" "$L" || exit 9
mount -t proc proc "$L/r/proc"; mount --rbind /sys "$L/r/sys"; mount --rbind /dev "$L/r/dev"
"$@"' separado "$D" "$LAB" "$@"
