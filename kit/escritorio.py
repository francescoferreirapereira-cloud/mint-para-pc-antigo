#!/usr/bin/python3 -I
"""LibreOffice pronto para usar: sem tela de boas-vindas nem dica do dia, já salvando no formato do Word, Excel e PowerPoint,
e com os desenhos dos botões que combinam com as janelas claras ou escuras.

  escritorio.py             acrescenta só o que a pessoa ainda não escolheu
  escritorio.py --desfazer  tira o que foi posto aqui

Ele regrava o arquivo de ajustes inteiro quando fecha. Por isso, com ele aberto nada muda e a resposta é 1: o montar-visual.sh
deixa para a próxima vez que ela entrar.
"""
import contextlib
import glob
import json
import os
import sys
import xml.etree.ElementTree as ET

ARQUIVO = os.path.expanduser("~/.config/libreoffice/4/user/registrymodifications.xcu")
NOVO = """<?xml version="1.0" encoding="UTF-8"?>
<oor:items xmlns:oor="http://openoffice.org/2001/registry" xmlns:xs="http://www.w3.org/2001/XMLSchema" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
</oor:items>
"""
FIM, MARCA = "</oor:items>", "{http://openoffice.org/2001/registry}"
FABRICA = "/org.openoffice.Setup/Office/Factories/org.openoffice.Setup:Factory['com.sun.star.%s']"
QUER = [("/org.openoffice.Office." + lugar, nome, valor) for lugar, nome, valor in (
    ("Common/Misc", "FirstRun", "false"), ("Common/Misc", "ShowTipOfTheDay", "false"),
    ("UI.Infobar/Enabled", "WhatsNew", "false"), ("UI.Infobar/Enabled", "GetInvolved", "false"), ("UI.Infobar/Enabled", "Donate", "false"),
    ("Common/Save/Document", "WarnAlienFormat", "false"),  # não pergunta "manter o formato?" toda vez
    ("Recovery/AutoSave", "TimeIntervall", "5"),  # sem bateria: se a luz acabar, perde no máximo 5 minutos (era 10)
)] + [("/org.openoffice.Setup/Product", "WhatsNew", "false"), ("/org.openoffice.Setup/Product", "WhatsNewDialog", "false")] + [
    (FABRICA % tipo, "ooSetupFactoryDefaultFilter", formato) for tipo, formato in (
        ("text.TextDocument", "MS Word 2007 XML"), ("sheet.SpreadsheetDocument", "Calc MS Excel 2007 XML"),
        ("presentation.PresentationDocument", "Impress MS PowerPoint 2007 XML"))]

# ele não percebe que o tema do Xfce é escuro e põe letras e desenhos pretos em cima do azul-escuro: quase não se veem
DESENHOS = ("/org.openoffice.Office.Common/Misc", "SymbolStyle")
ESCURO, CLARO = "colibre_dark", "colibre"


def desenhos():
    try:
        with open(os.path.expanduser("~/.config/kit-visual.json"), encoding="utf-8") as arq:
            claro = bool(json.load(arq).get("claro"))
    except (OSError, ValueError, AttributeError):
        claro = False
    return CLARO if claro else ESCURO


def aberto():
    for caminho in glob.glob("/proc/[0-9]*/comm"):
        with contextlib.suppress(OSError), open(caminho) as arq:  # um programa pode acabar no meio
            if arq.read().strip() in ("soffice.bin", "oosplash") and os.stat(caminho).st_uid == os.getuid():
                return True
    return False


def linha(lugar, nome, valor):
    """Do jeito que o próprio LibreOffice escreve: assim dá para achar de novo depois que ele regravar."""
    return '<item oor:path="%s"><prop oor:name="%s" oor:op="fuse"><value>%s</value></prop></item>' % (lugar, nome, valor)


def principal():
    if not os.path.isdir("/usr/lib/libreoffice"):
        return 0
    if aberto():
        return 1
    try:
        with open(ARQUIVO, encoding="utf-8") as arq:
            texto = arq.read()
    except FileNotFoundError:
        texto = NOVO
    antes, desfazer, qual = texto, "--desfazer" in sys.argv, desenhos()
    # os desenhos do kit saem quando as janelas mudam de claras para escuras; se a pessoa escolheu outros, ficam os dela
    for pedido in (QUER if desfazer else []) + [DESENHOS + (tipo,) for tipo in (CLARO, ESCURO) if desfazer or tipo != qual]:
        texto = texto.replace(linha(*pedido) + "\n", "").replace(linha(*pedido), "")
    if not desfazer:
        try:
            itens = ET.fromstring(texto.encode())
        except ET.ParseError:  # estragado: o LibreOffice começa outro sozinho
            return 0
        dela = {(item.get(MARCA + "path"), prop.get(MARCA + "name")) for item in itens for prop in item.iter("prop")}
        faltam = "".join(linha(*pedido) + "\n" for pedido in QUER + [DESENHOS + (qual,)] if pedido[:2] not in dela)
        meio = texto.rindex(FIM)
        texto = texto[:meio] + faltam + texto[meio:]
    if texto != antes and (antes != NOVO or not desfazer):
        os.makedirs(os.path.dirname(ARQUIVO), exist_ok=True)
        with open(ARQUIVO + ".kit", "w", encoding="utf-8") as arq:
            arq.write(texto)
            arq.flush()
            os.fsync(arq.fileno())
        os.replace(ARQUIVO + ".kit", ARQUIVO)
    return 0


if __name__ == "__main__":
    sys.exit(principal())
