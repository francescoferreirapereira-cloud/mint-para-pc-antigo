#!/usr/bin/python3 -I
"""Abre um programa do kit sem o Python traduzir o arquivo inteiro de novo a cada vez.

  ligeiro.py /pasta/programa.py [o que ele recebe]
  ligeiro.py --nao-abriu        o aviso de que um programa não abriu

O Python só guarda a tradução dos arquivos que outro arquivo chama. Este é pequeno e chama o de verdade: a tradução fica em
__pycache__, ao lado dele, e é refeita sozinha quando o programa muda. Sem poder gravar lá, abre do mesmo jeito, só que devagar.

Um programa que não abre não some calado: aparece um aviso, e o defeito fica em erros.txt, que vai no relatório da página Atualizações.
"""
import contextlib
import os
import sys
from importlib.machinery import SourceFileLoader
from importlib.util import cache_from_source

ERROS = os.path.dirname(os.path.abspath(__file__)) + "/erros.txt"
ABRIR = {"<module>", "do_startup", "do_activate", "do_command_line"}  # onde os programas do kit fazem a janela
comum, anotados = SourceFileLoader.get_code, set()


def get_code(guia, nome):
    """Se a luz caiu bem na hora de guardar, a tradução fica estragada e o programa não abriria nunca mais: joga fora e refaz.
    Vale também para os arquivos que o programa chama."""
    try:
        return comum(guia, nome)
    except (EOFError, ValueError, TypeError):
        caminho = guia.get_filename(nome)
        with contextlib.suppress(OSError):
            os.remove(cache_from_source(caminho))
        return guia.source_to_code(guia.get_data(caminho), caminho)


def deu_erro(tipo, erro, rastro):
    """O Python e o GTK chamam aqui em todo erro que ninguém tratou. O aviso só aparece se foi na hora de abrir."""
    sys.__excepthook__(tipo, erro, rastro)
    import re
    import subprocess
    import time
    import traceback
    passos = traceback.extract_tb(rastro)
    onde = " > ".join("%s:%d" % (os.path.basename(passo.filename), passo.lineno) for passo in passos[-5:])
    if onde not in anotados:  # um erro que se repete não fica gravando no HD
        anotados.add(onde)
        # vai no relatório: sai o que vem entre aspas, que pode ser algo que a pessoa escreveu ou o nome de um arquivo
        texto = re.sub(r"'[^']*'|\"[^\"]*\"|“[^”]*”|/(home|media)/.*", "…", " ".join(str(erro).split()))[:160]
        velhos = []
        with contextlib.suppress(OSError), open(ERROS, encoding="utf-8") as arq:
            velhos = arq.read().splitlines()[-29:]
        with contextlib.suppress(OSError), open(ERROS, "w", encoding="utf-8") as arq:
            arq.write("\n".join([*velhos, "%s  %s  %s: %s" % (time.strftime("%d/%m/%Y %H:%M"), onde, tipo.__name__, texto), ""]))
    if ABRIR & {passo.name for passo in passos}:
        subprocess.Popen([sys.executable, "-I", __file__, "--nao-abriu"], start_new_session=True)
        gtk = sys.modules.get("gi.repository.Gtk")
        if not (gtk and any(janela.get_mapped() for janela in gtk.Window.list_toplevels())):
            os._exit(1)  # sem janela na tela ele ficaria na memória à toa, e a próxima vez cairia nele, já quebrado


def nao_abriu():
    """Num processo só dele, para aparecer mesmo que o programa tenha caído antes de tudo. Um de cada vez."""
    import fcntl

    import gi
    gi.require_version("Gtk", "3.0")
    from gi.repository import Gtk
    with contextlib.suppress(OSError), open(os.environ.get("XDG_RUNTIME_DIR", "/tmp") + "/kit-nao-abriu", "w") as trava:
        fcntl.flock(trava, fcntl.LOCK_EX | fcntl.LOCK_NB)
        janela = Gtk.MessageDialog(title="Não abriu", message_type=Gtk.MessageType.WARNING, text="Este programa não abriu")
        janela.format_secondary_text("Tente de novo. Se acontecer outra vez, abra Atualizações e clique em Fazer relatório para ajuda. "
                                     "O defeito já vai anotado nele.")
        janela.add_button("Entendi", Gtk.ResponseType.CLOSE)
        janela.run()


if __name__ == "__main__":
    if sys.argv[1:] == ["--nao-abriu"]:
        sys.exit(nao_abriu())
    SourceFileLoader.get_code, sys.excepthook = get_code, deu_erro
    del sys.argv[0]
    programa = sys.modules["__main__"] = type(sys)("__main__")  # um lugar só dele, sem misturar com os nomes daqui
    programa.__file__ = sys.argv[0]
    exec(SourceFileLoader("__main__", sys.argv[0]).get_code("__main__"), programa.__dict__)
