#!/usr/bin/python3 -I
"""Print no jeito do Windows: na mesma hora copia, guarda em Imagens e avisa, sem abrir janela nenhuma. É o que as teclas chamam.

  tirar-print.py -f | -w | -r     tela inteira | janela da frente | só um pedaço, escolhido com o mouse

O xfce4-screenshooter também sabe copiar, mas copia em uns dez formatos e só devolve 10 segundos depois. Aqui ele só tira.
Clicar no aviso abre o print. Quando o aviso some, este programa sai da memória.
"""
import contextlib
import os
import shutil
import subprocess
import sys
import time

if len(sys.argv) != 2 or sys.argv[1] not in ("-f", "-w", "-r"):
    sys.exit(__doc__)
# tira antes de tudo: o que vem abaixo pode levar segundos para carregar do HD, e a tela mudaria. Na memória: com o HD cheio ainda dá para colar
TIRADO = "%s/kit-print-%d.png" % (os.environ.get("XDG_RUNTIME_DIR", "/tmp"), os.getpid())
tirando = subprocess.Popen(["xfce4-screenshooter", sys.argv[1], "-s", TIRADO], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
import gi  # noqa: E402

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk  # noqa: E402

PASTA = (GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_PICTURES) or os.path.expanduser("~")) + "/Prints"
AVISOS = ("org.freedesktop.Notifications", "/org/freedesktop/Notifications", "org.freedesktop.Notifications")


def guardar():
    """Onde ficou em Imagens, ou nada se não coube."""
    nome, numero = PASTA + time.strftime("/Print de %d-%m-%Y às %Hh%Mm%S"), 1
    arquivo = nome + ".png"
    while os.path.exists(arquivo):  # dois no mesmo segundo
        numero += 1
        arquivo = "%s (%d).png" % (nome, numero)
    try:
        os.makedirs(PASTA, exist_ok=True)
        shutil.copyfile(TIRADO, arquivo)
        return arquivo
    except OSError:
        with contextlib.suppress(OSError):
            os.remove(arquivo)  # ficou pela metade
        return ""


def principal():
    tirando.wait()
    if not os.path.exists(TIRADO):
        return  # desistiu no meio
    copia = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
    copia.set_image(GdkPixbuf.Pixbuf.new_from_file(TIRADO))
    copia.set_can_store([Gtk.TargetEntry.new("image/png", 0, 0)])
    arquivo = guardar()
    os.remove(TIRADO)
    fila, laco = Gio.bus_get_sync(Gio.BusType.SESSION, None), GLib.MainLoop()
    onde = "Ele também ficou guardado em Imagens, na pasta Prints." if arquivo else "Só não deu para guardar em Imagens: o HD está cheio."
    texto = GLib.Variant("(susssasa{sv}i)", ("Print", 0, arquivo or "dialog-warning", "Print copiado", "É só colar com Ctrl + V. " + onde,
                                             ["default", "Abrir"] if arquivo else [], {"transient": GLib.Variant("b", True)}, 6000))
    numero = fila.call_sync(*AVISOS, "Notify", texto, None, 0, 5000, None).unpack()[0]

    def clicou(_, quem, onde, nome, sinal, dados):
        if dados.unpack()[0] == numero:
            if sinal == "ActionInvoked":
                Gio.AppInfo.launch_default_for_uri(GLib.filename_to_uri(arquivo), None)
            laco.quit()

    fila.signal_subscribe(None, AVISOS[2], None, AVISOS[1], None, 0, clicou)
    GLib.timeout_add_seconds(10, laco.quit)
    laco.run()
    copia.store()  # quem guarda a cópia daqui para a frente é o Xfce


if __name__ == "__main__":
    principal()
