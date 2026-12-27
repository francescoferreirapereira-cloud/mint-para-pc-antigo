#!/usr/bin/python3 -I
"""Abre um programa do kit sem o Python traduzir o arquivo inteiro de novo a cada vez.

  ligeiro.py /pasta/programa.py [o que ele recebe]

O Python só guarda a tradução dos arquivos que outro arquivo chama. Este é pequeno e chama o de verdade: a tradução fica em
__pycache__, ao lado dele, e é refeita sozinha quando o programa muda. Sem poder gravar lá, abre do mesmo jeito, só que devagar.
"""
import contextlib
import os
import sys
from importlib.machinery import SourceFileLoader
from importlib.util import cache_from_source

comum = SourceFileLoader.get_code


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


SourceFileLoader.get_code = get_code
del sys.argv[0]
programa = sys.modules["__main__"].__dict__
programa["__file__"] = sys.argv[0]
exec(SourceFileLoader("__main__", sys.argv[0]).get_code("__main__"), programa)
