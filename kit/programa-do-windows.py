#!/usr/bin/python3 -I
"""Dois cliques num programa do Windows (.exe, .msi). O Mint tentava abrir como arquivo compactado e dava erro; aqui explica e mostra
o caminho certo. Se um dia ela instalar o Wine, abre com ele."""
import os
import shutil
import subprocess
import sys

arquivo = sys.argv[1] if len(sys.argv) > 1 else ""
if shutil.which("wine"):
    os.execvp("wine", ["wine", "start", "/unix", arquivo])
import gi  # noqa: E402

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk  # noqa: E402

janela = Gtk.MessageDialog(title="Programa do Windows", message_type=Gtk.MessageType.INFO, text="Este programa é do Windows")
janela.format_secondary_text("“%s” não funciona neste notebook.\n\nProcure um parecido em Programas, ou veja se o site dele abre direto no Firefox."
                             % os.path.basename(arquivo))
janela.add_buttons("Abrir Programas", 1, "Entendi", Gtk.ResponseType.CLOSE)
janela.set_default_response(Gtk.ResponseType.CLOSE)
if janela.run() == 1:
    subprocess.Popen(["mintinstall"], start_new_session=True)
